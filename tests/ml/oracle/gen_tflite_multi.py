#!/usr/bin/env python3
"""Dependency-free multi-I/O TFLite fixtures for stdlib/tflite.fd (AI35).

The repository's main TFLite oracle requires NumPy and flatbuffers. This
small writer covers only the schema fields needed by two ADD graphs and uses
just struct/pathlib. Expected values are hand-computed in test_tflite_multi.fd;
these are reader/interpreter fixtures, not a TensorFlow interpreter oracle.

Generated models, each with two [1, 4] inputs and two ordered outputs:
  multi_f32.tflite  f32:  a+b, (a+b)+b
  multi_i8.tflite   int8: a+b, (a+b)+b; every tensor has scale 1/4, zp 0

Run from any directory: python tests/ml/oracle/gen_tflite_multi.py
"""

import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "tests" / "ml" / "tflite"
FLOAT32 = 0
INT8 = 9
ADD = 0
ADD_OPTIONS = 11


class Builder:
    """The backward FlatBuffers construction used by flatbuffers.Builder."""

    def __init__(self):
        self.buf = bytearray()
        self.min_align = 1
        self.slots = []
        self.object_end = 0

    def offset(self):
        return len(self.buf)

    def prep(self, size, additional):
        self.min_align = max(self.min_align, size)
        padding = (-(self.offset() + additional)) % size
        if padding:
            self.buf[:0] = b"\0" * padding

    def place(self, fmt, value):
        self.buf[:0] = struct.pack("<" + fmt, value)

    def scalar(self, fmt, value):
        self.prep(struct.calcsize(fmt), 0)
        self.place(fmt, value)

    def u16(self, value):
        self.scalar("H", value)

    def u32(self, value):
        self.scalar("I", value)

    def i32(self, value):
        self.scalar("i", value)

    def i64(self, value):
        self.scalar("q", value)

    def f32(self, value):
        self.scalar("f", value)

    def uoffset(self, target):
        self.prep(4, 0)
        if target > self.offset():
            raise ValueError("FlatBuffers offsets must refer to earlier objects")
        self.place("I", self.offset() - target + 4)

    def start_object(self, fields):
        self.object_end = self.offset()
        self.slots = [0] * fields

    def slot(self, number):
        self.slots[number] = self.offset()

    def uint_slot(self, number, value, default=0):
        if value != default:
            self.u32(value)
            self.slot(number)

    def byte_slot(self, number, value, default=0):
        if value != default:
            self.scalar("B", value)
            self.slot(number)

    def offset_slot(self, number, target):
        if target:
            self.uoffset(target)
            self.slot(number)

    def end_object(self):
        self.i32(0)  # patched with the distance back to the vtable below
        obj = self.offset()
        for field in reversed(self.slots):
            self.u16(obj - field if field else 0)
        self.u16(obj - self.object_end)
        self.u16(2 * (len(self.slots) + 2))
        vtable = self.offset()
        struct.pack_into("<i", self.buf, self.offset() - obj, vtable - obj)
        self.slots = []
        return obj

    def start_vector(self, element_size, count, alignment):
        self.prep(4, element_size * count)
        self.prep(alignment, element_size * count)

    def end_vector(self, count):
        self.u32(count)

    def ivec(self, values):
        self.start_vector(4, len(values), 4)
        for value in reversed(values):
            self.i32(value)
        self.end_vector(len(values))
        return self.offset()

    def fvec(self, values):
        self.start_vector(4, len(values), 4)
        for value in reversed(values):
            self.f32(value)
        self.end_vector(len(values))
        return self.offset()

    def lvec(self, values):
        self.start_vector(8, len(values), 8)
        for value in reversed(values):
            self.i64(value)
        self.end_vector(len(values))
        return self.offset()

    def ovec(self, offsets):
        self.start_vector(4, len(offsets), 4)
        for target in reversed(offsets):
            self.uoffset(target)
        self.end_vector(len(offsets))
        return self.offset()

    def string(self, text):
        raw = text.encode("utf-8")
        self.prep(4, len(raw) + 1)
        self.buf[:0] = raw + b"\0"
        self.end_vector(len(raw))
        return self.offset()

    def byte_vector(self, raw):
        self.start_vector(1, len(raw), 1)
        self.buf[:0] = raw
        self.end_vector(len(raw))
        return self.offset()

    def finish(self, root):
        self.prep(self.min_align, 8)
        self.buf[:0] = b"TFL3"
        self.uoffset(root)
        return bytes(self.buf)


class Model:
    def __init__(self, description):
        self.description = description
        self.tensors = []
        self.buffers = [b""]
        self.inputs = []
        self.outputs = []
        self.ops = []

    def tensor(self, name, shape, kind, scale=None):
        self.tensors.append((name, shape, kind, len(self.buffers) - 1, scale))
        if kind == INT8:
            if scale is None:
                raise ValueError("an int8 fixture tensor needs a scale")
            self.buffers.append(b"")  # inputs/intermediates have no data
        else:
            self.buffers.append(b"")
        return len(self.tensors) - 1

    def add(self, left, right, output):
        self.ops.append((left, right, output))

    def to_bytes(self):
        b = Builder()
        buffers = []
        for raw in self.buffers:
            data = b.byte_vector(raw) if raw else 0
            b.start_object(1)
            b.offset_slot(0, data)
            buffers.append(b.end_object())

        tensors = []
        for name, shape, kind, buffer, scale in self.tensors:
            name_offset = b.string(name)
            shape_offset = b.ivec(shape)
            quantization = 0
            if scale is not None:
                scales = b.fvec([scale])
                zero_points = b.lvec([0])
                b.start_object(7)
                b.offset_slot(2, scales)
                b.offset_slot(3, zero_points)
                # quantized_dimension (slot 6) defaults to zero
                quantization = b.end_object()
            b.start_object(5)
            b.offset_slot(0, shape_offset)
            b.byte_slot(1, kind)
            b.uint_slot(2, buffer)
            b.offset_slot(3, name_offset)
            b.offset_slot(4, quantization)
            tensors.append(b.end_object())

        operators = []
        for left, right, output in self.ops:
            inputs = b.ivec([left, right])
            outputs = b.ivec([output])
            b.start_object(8)  # AddOptions; fused_activation defaults to NONE
            options = b.end_object()
            b.start_object(5)
            b.uint_slot(0, 0)  # the sole OperatorCode is ADD
            b.offset_slot(1, inputs)
            b.offset_slot(2, outputs)
            b.byte_slot(3, ADD_OPTIONS)
            b.offset_slot(4, options)
            operators.append(b.end_object())

        tensor_vector = b.ovec(tensors)
        input_vector = b.ivec(self.inputs)
        output_vector = b.ivec(self.outputs)
        operator_vector = b.ovec(operators)
        subgraph_name = b.string("main")
        b.start_object(5)
        b.offset_slot(0, tensor_vector)
        b.offset_slot(1, input_vector)
        b.offset_slot(2, output_vector)
        b.offset_slot(3, operator_vector)
        b.offset_slot(4, subgraph_name)
        subgraph = b.end_object()

        b.start_object(4)
        b.byte_slot(0, ADD)
        # version (slot 2) defaults to 1; builtin_code (slot 3) is ADD = 0
        operator_code = b.end_object()
        code_vector = b.ovec([operator_code])
        subgraph_vector = b.ovec([subgraph])
        buffer_vector = b.ovec(buffers)
        description = b.string(self.description)
        b.start_object(5)
        b.uint_slot(0, 3)
        b.offset_slot(1, code_vector)
        b.offset_slot(2, subgraph_vector)
        b.offset_slot(3, description)
        b.offset_slot(4, buffer_vector)
        return b.finish(b.end_object())


def make_model(kind):
    name = "multi_f32" if kind == FLOAT32 else "multi_i8"
    scale = None if kind == FLOAT32 else 0.25
    model = Model(name + ": gen_tflite_multi.py standard-library writer")
    a = model.tensor("a", [1, 4], kind, scale)
    b = model.tensor("b", [1, 4], kind, scale)
    total = model.tensor("sum", [1, 4], kind, scale)
    again = model.tensor("sum_plus_b", [1, 4], kind, scale)
    model.add(a, b, total)
    model.add(total, b, again)
    model.inputs = [a, b]
    model.outputs = [total, again]
    return name + ".tflite", model.to_bytes()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for kind in (FLOAT32, INT8):
        name, blob = make_model(kind)
        (OUT / name).write_bytes(blob)
        print(f"{name}: {len(blob)} bytes")


if __name__ == "__main__":
    main()
