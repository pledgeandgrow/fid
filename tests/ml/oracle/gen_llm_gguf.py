# Convert the toy2 safetensors checkpoint into a llama-family GGUF, so the
# GGUF load path can be checked against the safetensors one bit for bit.
# The numpy arrays are passed unchanged: numpy row-major [out, in] memory
# order IS the ggml ne=[in, out] physical order, which is what the convert
# scripts rely on too.
import json
import sys
import numpy as np
import gguf
from safetensors import safe_open

src = 'tests/ml/data/llm/toy2/model.safetensors'
dst = 'tests/ml/data/llm/toy2.gguf'

NAME = {
    'model.embed_tokens.weight': 'token_embd.weight',
    'model.norm.weight': 'output_norm.weight',
    'lm_head.weight': 'output.weight',
}
def layer_name(hf):
    # model.layers.N.<rest> -> blk.N.<ggml>
    parts = hf.split('.')
    n = parts[2]
    rest = '.'.join(parts[3:])
    rest = rest.replace('input_layernorm.weight', 'attn_norm.weight')
    rest = rest.replace('post_attention_layernorm.weight', 'ffn_norm.weight')
    rest = rest.replace('self_attn.q_proj', 'attn_q')
    rest = rest.replace('self_attn.k_proj', 'attn_k')
    rest = rest.replace('self_attn.v_proj', 'attn_v')
    rest = rest.replace('self_attn.o_proj', 'attn_output')
    rest = rest.replace('mlp.gate_proj', 'ffn_gate')
    rest = rest.replace('mlp.up_proj', 'ffn_up')
    rest = rest.replace('mlp.down_proj', 'ffn_down')
    return f'blk.{n}.{rest}'

w = gguf.GGUFWriter(dst, 'qwen2')
w.add_embedding_length(16)
w.add_block_count(2)
w.add_head_count(4)
w.add_head_count_kv(2)
w.add_feed_forward_length(32)
w.add_layer_norm_rms_eps(1e-5)
w.add_rope_freq_base(10000.0)
w.add_context_length(32)

with open('tests/ml/data/llm/toy2/tokenizer.json', encoding='utf-8') as f:
    tok = json.load(f)['model']
vocab = tok['vocab']
tokens = [piece for piece, _ in sorted(vocab.items(), key=lambda item: item[1])]
w.add_tokenizer_model('fides')
w.add_token_list(tokens)
w.add_token_merges(tok.get('merges', []))
w.add_token_scores([0.0] * len(tokens))
token_types = [gguf.TokenType.NORMAL] * len(tokens)
token_types[0] = gguf.TokenType.CONTROL
w.add_token_types(token_types)
w.add_eos_token_id(0)

with safe_open(src, 'np') as f:
    keys = sorted(f.keys())
    for k in keys:
        arr = f.get_tensor(k).astype(np.float32)
        if k in NAME:
            gg = NAME[k]
        elif k.startswith('model.layers.'):
            gg = layer_name(k)
        else:
            raise SystemExit('unmapped tensor ' + k)
        w.add_tensor(gg, arr)

w.write_header_to_file()
w.write_kv_data_to_file()
w.write_tensors_to_file()
w.close()
print('wrote', dst)
