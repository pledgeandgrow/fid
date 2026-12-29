#!/usr/bin/env python3
"""Focused EV18/EV19/EV20/EV23/EV29 static-tool tests."""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def load(name: str):
    path = ROOT / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


diverse = load("evolution_diverse")
bounds = load("evolution_bounds")
proof = load("evolution_verify_proof")
wiping = load("evolution_wiping")
sandbox = load("evolution_sandbox")


class DiverseTests(unittest.TestCase):
    def test_plan_is_per_channel_and_deterministic(self):
        doc = {"format": "fides-diverse-input-v1", "functions": [
            {"name": "parse", "redundant": True, "backend": "pe_ir"},
            {"name": "checksum", "redundant": True, "backend": "nat",
             "optimizer_a": "none", "optimizer_b": "iropt"},
        ]}
        first = diverse.make_plan(doc)
        self.assertEqual(first, diverse.make_plan(doc))
        channels = first["functions"][0]["channels"]
        self.assertNotEqual(channels[0], channels[1])
        self.assertEqual(channels[0]["backend"], channels[1]["backend"])
        self.assertEqual(first["functions"][0]["voter"]["on_mismatch"], "trap")

    def test_rejects_nondiverse_and_unknown_pipeline(self):
        base = {"format": "fides-diverse-input-v1", "functions": [{"name": "f", "redundant": True}]}
        for change in ({"optimizer_b": "iropt", "allocator_b": "greedy"}, {"backend": "c"}, {"redundant": False}):
            doc = copy.deepcopy(base)
            doc["functions"][0].update(change)
            with self.assertRaises(ValueError):
                diverse.make_plan(doc)


class BoundsTests(unittest.TestCase):
    def doc(self):
        return {"format": "fides-machine-frames-v1", "functions": [
            {"name": "main", "frame_bytes": 32, "calls": ["parse", "other"]},
            {"name": "parse", "frame_bytes": 16, "calls": ["leaf"]},
            {"name": "leaf", "frame_bytes": 64},
            {"name": "other", "frame_bytes": 48},
        ]}

    def test_deepest_bytes_not_call_count(self):
        result = bounds.stack_bounds(self.doc(), "main")
        self.assertEqual(result["deepest_stack_bytes"], 112)
        self.assertTrue(result["acyclic_direct_calls"])

    def test_unrelated_runtime_rows_do_not_block_a_closed_entry_graph(self):
        doc = self.doc()
        doc["functions"].append({"name": "runtime", "frame_bytes": 48,
                                 "calls": ["machine_stub"], "supported": False})
        result = bounds.stack_bounds(doc, "main")
        self.assertEqual(result["deepest_stack_bytes"], 112)
        self.assertNotIn("runtime", result["frame_bytes"])

    def test_rejects_cycle_indirect_unknown_and_bound_violation(self):
        doc = self.doc()
        doc["functions"][2]["calls"] = ["main"]
        with self.assertRaisesRegex(ValueError, "recursive"):
            bounds.stack_bounds(doc, "main")
        doc = self.doc()
        doc["functions"][1]["indirect"] = True
        with self.assertRaisesRegex(ValueError, "indirect"):
            bounds.stack_bounds(doc, "main")
        doc = self.doc()
        doc["functions"][0]["calls"] = ["missing"]
        with self.assertRaisesRegex(ValueError, "unknown callee"):
            bounds.stack_bounds(doc, "main")
        doc = self.doc()
        doc["functions"][0]["supported"] = False
        doc["functions"][0]["reason"] = "temporary stack is not represented"
        with self.assertRaisesRegex(ValueError, "unsupported final-code frame"):
            bounds.stack_bounds(doc, "main")
        doc = self.doc()
        doc["declared_bounds"] = {"main": 111}
        with self.assertRaisesRegex(ValueError, "exceeds"):
            bounds.stack_bounds(doc, "main")


class ProofTests(unittest.TestCase):
    def setUp(self):
        self.artifact = b"final native bytes"
        self.manifest = {"format": "fides-proof-manifest-v1",
                         "artifact_sha256": hashlib.sha256(self.artifact).hexdigest(),
                         "functions": [{"name": "f", "effects": ["IO"], "constant_time": True}]}
        self.listing = {"format": "fides-machine-proof-input-v1", "functions": [
            {"name": "f", "instructions": [
                {"offset": 0, "mnemonic": "mov", "effects": [], "condition": "public", "address": "public"},
                {"offset": 4, "mnemonic": "syscall", "effects": ["IO"], "control": True,
                 "memory": True, "condition": "public", "address": "public"},
            ]}
        ]}

    def test_valid_proof_rechecks_effects_and_instructions(self):
        result = proof.verify_proof(self.manifest, self.listing, self.artifact)
        self.assertEqual(result["verified"][0]["effects"], ["IO"])
        self.assertEqual(result["verified"][0]["instruction_count"], 2)

    def test_rejects_hash_effect_secret_branch_and_unknown_provenance(self):
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            proof.verify_proof(self.manifest, self.listing, b"different")
        manifest = copy.deepcopy(self.manifest)
        manifest["functions"][0]["effects"] = []
        with self.assertRaisesRegex(ValueError, "effect proof"):
            proof.verify_proof(manifest, self.listing, self.artifact)
        listing = copy.deepcopy(self.listing)
        listing["functions"][0]["instructions"][1]["condition"] = "secret"
        with self.assertRaisesRegex(ValueError, "secret/unknown branch"):
            proof.verify_proof(self.manifest, listing, self.artifact)
        listing = copy.deepcopy(self.listing)
        listing["functions"][0]["instructions"][1]["address"] = "unknown"
        with self.assertRaisesRegex(ValueError, "secret/unknown address"):
            proof.verify_proof(self.manifest, listing, self.artifact)

    def test_rejects_missing_machine_coverage(self):
        listing = copy.deepcopy(self.listing)
        listing["functions"][0]["name"] = "other"
        with self.assertRaisesRegex(ValueError, "match exactly"):
            proof.verify_proof(self.manifest, listing, self.artifact)


class WipingTests(unittest.TestCase):
    def doc(self):
        return {"format": "fides-final-wiping-v1", "functions": [{
            "name": "secret_fn",
            "slots": [
                {"name": "local", "width": 8, "secret_at_entry": True},
                {"name": "spill", "width": 8, "spill": True},
            ],
            "instructions": [
                {"op": "copy", "src": "local", "dst": "spill"},
                {"op": "read", "src": "spill"},
                {"op": "zero", "dst": "spill", "width": 8},
                {"op": "zero", "dst": "local", "width": 8},
                {"op": "ret"},
            ],
        }]}

    def test_tracks_secret_copy_and_full_wipes(self):
        result = wiping.verify_wiping(self.doc())
        self.assertEqual(result["functions"][0]["max_live_secret_slots"], 2)
        self.assertTrue(result["functions"][0]["wiped_at_return"])

    def test_rejects_live_partial_rewrite_and_control_flow(self):
        doc = self.doc()
        doc["functions"][0]["instructions"] = [{"op": "ret"}]
        with self.assertRaisesRegex(ValueError, "remain at return"):
            wiping.verify_wiping(doc)
        doc = self.doc()
        doc["functions"][0]["instructions"][2]["width"] = 4
        with self.assertRaisesRegex(ValueError, "partial/invalid wipe"):
            wiping.verify_wiping(doc)
        doc = self.doc()
        doc["functions"][0]["instructions"].insert(-1, {"op": "write", "dst": "local", "value": "secret"})
        with self.assertRaisesRegex(ValueError, "remain at return"):
            wiping.verify_wiping(doc)
        doc = self.doc()
        doc["functions"][0]["instructions"].insert(0, {"op": "branch"})
        with self.assertRaisesRegex(ValueError, "outside this linear"):
            wiping.verify_wiping(doc)


class SandboxTests(unittest.TestCase):
    def doc(self):
        return {"format": "fides-sandbox-externs-v1", "module": "png", "functions": [{
            "name": "decode", "params": [
                {"name": "bytes", "type": "buffer"},
                {"name": "label", "type": "str"},
                {"name": "mode", "type": "i32"},
            ], "result": "i32",
        }]}

    def test_generates_linear_memory_marshalling_and_cleanup(self):
        result = sandbox.generate(self.doc())
        glue = result["glue"]
        self.assertIn("fd_sandbox_range", glue)
        self.assertIn("fd_sandbox_write_u8", glue)
        self.assertIn("wasm_png_decode", glue)
        self.assertIn("if (_fd_offset_0 != 0) fd_sandbox_free", glue)
        self.assertIn("if (_fd_offset_1 != 0) fd_sandbox_free", glue)
        self.assertEqual(result["functions"][0]["marshalled"], ["bytes", "label"])

    def test_rejects_raw_pointer_output_buffer_and_duplicates(self):
        doc = self.doc()
        doc["functions"][0]["params"][0]["type"] = "ptr"
        with self.assertRaisesRegex(ValueError, "raw pointers are rejected"):
            sandbox.generate(doc)
        doc = self.doc()
        doc["functions"][0]["params"][0]["direction"] = "out"
        with self.assertRaisesRegex(ValueError, "input buffers"):
            sandbox.generate(doc)
        doc = self.doc()
        doc["functions"].append(copy.deepcopy(doc["functions"][0]))
        with self.assertRaisesRegex(ValueError, "duplicate extern"):
            sandbox.generate(doc)
        doc = self.doc()
        doc["functions"][0]["result"] = "buffer"
        with self.assertRaisesRegex(ValueError, "buffers are input-only"):
            sandbox.generate(doc)

    def struct_doc(self):
        return {"format": "fides-sandbox-externs-v1", "module": "png",
                "structs": [{"name": "ColorKey", "fields": [
                    {"name": "kind", "type": "u8"},
                    {"name": "width", "type": "u16"},
                    {"name": "height", "type": "i32"},
                    {"name": "stamp", "type": "u64"},
                ]}],
                "functions": [{
                    "name": "hdr_mix",
                    "params": [{"name": "rec", "type": "struct", "struct": "ColorKey"}],
                    "result": "i32",
                }]}

    def test_struct_marshals_a_packed_little_endian_record(self):
        result = sandbox.generate(self.struct_doc())
        plan = result["structs"][0]
        self.assertEqual(plan["name"], "ColorKey")
        self.assertEqual(plan["size_bytes"], 15)
        glue = result["glue"]
        self.assertIn("typedef struct __attribute__((packed)) fd_png_rec_ColorKey "
                      "{ uint8_t kind; uint16_t width; int32_t height; uint64_t stamp; } "
                      "fd_png_rec_ColorKey;", glue)
        self.assertIn("_Static_assert(sizeof(fd_png_rec_ColorKey) == 15", glue)
        self.assertIn("fd_png_rec_ColorKey rec", glue)
        self.assertIn("uint64_t _fd_size_0 = (uint64_t)sizeof(fd_png_rec_ColorKey);", glue)
        self.assertIn("fd_sandbox_write(sandbox, _fd_offset_0, &rec, _fd_size_0)", glue)
        self.assertIn("wasm_png_hdr_mix(sandbox, _fd_offset_0, (uint64_t)sizeof(fd_png_rec_ColorKey))", glue)
        self.assertEqual(result["functions"][0]["marshalled"], [])

    def test_inline_struct_gets_a_unique_record_name(self):
        doc = self.struct_doc()
        doc["functions"][0]["params"] = [{"name": "rec", "type": "struct", "fields": [
            {"name": "tag", "type": "u8"}, {"name": "seed", "type": "u32"}]}]
        doc.pop("structs")
        result = sandbox.generate(doc)
        self.assertEqual(result["structs"][0]["name"], "hdr_mix_rec")
        self.assertEqual(result["structs"][0]["size_bytes"], 5)
        self.assertIn("fd_png_rec_hdr_mix_rec", result["glue"])

    def test_struct_rejections_are_clear(self):
        doc = self.struct_doc()
        doc["functions"][0]["params"][0]["struct"] = "Missing"
        with self.assertRaisesRegex(ValueError, "unknown sandbox struct"):
            sandbox.generate(doc)
        doc = self.struct_doc()
        doc["structs"][0]["fields"][1]["type"] = "buffer"
        with self.assertRaisesRegex(ValueError, "struct fields must be scalar"):
            sandbox.generate(doc)
        doc = self.struct_doc()
        doc["structs"][0]["fields"].append(copy.deepcopy(doc["structs"][0]["fields"][0]))
        with self.assertRaisesRegex(ValueError, "duplicate field"):
            sandbox.generate(doc)
        doc = self.struct_doc()
        doc["structs"].append(copy.deepcopy(doc["structs"][0]))
        with self.assertRaisesRegex(ValueError, "duplicate sandbox struct"):
            sandbox.generate(doc)
        doc = self.struct_doc()
        doc["functions"][0]["params"][0].pop("struct")
        with self.assertRaisesRegex(ValueError, "needs .struct. or inline .fields."):
            sandbox.generate(doc)
        doc = self.struct_doc()
        doc["functions"][0]["params"][0]["direction"] = "out"
        with self.assertRaisesRegex(ValueError, "only input structs"):
            sandbox.generate(doc)

    def callback_doc(self):
        return {"format": "fides-sandbox-externs-v1", "module": "png", "functions": [{
            "name": "keyed_mix",
            "params": [
                {"name": "get_key", "type": "callback",
                 "params": [{"name": "nonce", "type": "u32"}], "result": "i32"},
                {"name": "seed", "type": "i32"},
            ],
            "result": "i32",
        }]}

    def test_callback_installs_and_removes_the_table_entry(self):
        result = sandbox.generate(self.callback_doc())
        param = result["functions"][0]["parameters"][0]
        self.assertEqual(param["kind"], "callback")
        self.assertEqual(param["abi"], ["u32_table_index"])
        glue = result["glue"]
        self.assertIn("typedef int32_t (*fd_png_keyed_mix_get_key_t)(uint32_t nonce);", glue)
        self.assertIn("static int32_t _fd_host_adapter_png_keyed_mix_get_key("
                      "void *user, uint64_t a, uint64_t b, uint64_t c) {", glue)
        self.assertIn("fd_sandbox_install_host(sandbox, _fd_host_adapter_png_keyed_mix_get_key, "
                      "(void *)(uintptr_t)get_key);", glue)
        self.assertIn("if (_fd_cb_index_0 == FD_SANDBOX_NO_HOST_INDEX) goto fail;", glue)
        self.assertIn("wasm_png_keyed_mix(sandbox, (uint32_t)_fd_cb_index_0, seed)", glue)
        removal = ("if (_fd_cb_index_0 != FD_SANDBOX_NO_HOST_INDEX) "
                   "fd_sandbox_remove_host(sandbox, _fd_cb_index_0);")
        self.assertEqual(glue.count(removal), 2, "entry must be removed on success and on failure")

    def test_callback_rejections_are_clear(self):
        doc = self.callback_doc()
        doc["functions"][0]["params"][0]["params"] = [
            {"name": "a", "type": "u32"}, {"name": "b", "type": "u32"},
            {"name": "c", "type": "u32"}, {"name": "d", "type": "u32"}]
        with self.assertRaisesRegex(ValueError, "at most three scalar parameters"):
            sandbox.generate(doc)
        doc = self.callback_doc()
        doc["functions"][0]["params"][0]["params"][0]["type"] = "ptr"
        with self.assertRaisesRegex(ValueError, "callback parameters must be scalar"):
            sandbox.generate(doc)
        doc = self.callback_doc()
        doc["functions"][0]["params"][0]["result"] = "buffer"
        with self.assertRaisesRegex(ValueError, "buffers are input-only"):
            sandbox.generate(doc)
        doc = self.callback_doc()
        doc["functions"][0]["params"][0]["direction"] = "out"
        with self.assertRaisesRegex(ValueError, "callbacks are inputs provided by the glue"):
            sandbox.generate(doc)

    def test_mixed_function_marshals_buffers_structs_and_callbacks(self):
        doc = self.struct_doc()
        doc["functions"][0] = {
            "name": "full",
            "params": [
                {"name": "bytes", "type": "buffer"},
                {"name": "label", "type": "str"},
                {"name": "rec", "type": "struct", "struct": "ColorKey"},
                {"name": "get_key", "type": "callback",
                 "params": [{"name": "nonce", "type": "u32"}], "result": "i32"},
                {"name": "mode", "type": "i32"},
            ],
            "result": "i32",
        }
        result = sandbox.generate(doc)
        glue = result["glue"]
        self.assertEqual(result["functions"][0]["marshalled"], ["bytes", "label"])
        self.assertIn("uint32_t _fd_cb_index_0 = FD_SANDBOX_NO_HOST_INDEX;", glue)
        self.assertIn("if (_fd_offset_2 != 0) fd_sandbox_free", glue)
        self.assertIn("wasm_png_full(sandbox, _fd_offset_0, (uint64_t)bytes_len, _fd_offset_1, "
                      "(uint64_t)label_len, _fd_offset_2, (uint64_t)sizeof(fd_png_rec_ColorKey), "
                      "(uint32_t)_fd_cb_index_0, mode)", glue)
        removal = ("if (_fd_cb_index_0 != FD_SANDBOX_NO_HOST_INDEX) "
                   "fd_sandbox_remove_host(sandbox, _fd_cb_index_0);")
        self.assertEqual(glue.count(removal), 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
