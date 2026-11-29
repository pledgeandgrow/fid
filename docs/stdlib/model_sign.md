[All modules](index.md)

# model_sign -- Fides Documentation

Signed, versioned models (aiml-roadmap AI65). A model is a directory of
files; signing it writes a manifest of every file's size and SHA-256 and an
Ed25519 signature over the manifest. A loader checks the directory against
a public key it pins and refuses the model at the first thing wrong.

```fides
use model_sign;

// sign (the 32-byte secret seed as hex)
val err: str = ms_sign_dir("models/tiny", ms_unhex(secret_hex), "tiny", "0.8.7", 1);

// load
val c: MsCheck = ms_verify_dir("models/tiny", ms_unhex(PINNED_KEY_HEX), MS_ENGINE_VERSION, false);
if !c.ok {
    println("refused: " + c.reason);
}
```

## Files

`fides-model.json`, the manifest (one file per line, sorted by path, `/`
separators; its bytes are what is signed):

```json
{
  "fides_model": 1,
  "format_version": 1,
  "min_engine": "0.8.7",
  "name": "tiny",
  "files": [
    {"path": "config.json", "size": 40, "sha256": "15bad801..."},
    {"path": "weights/w.bin", "size": 300, "sha256": "9b854f0a..."}
  ]
}
```

`fides-model.sig`: `{"alg": "ed25519", "public_key": "<64 hex>",
"signature": "<128 hex>"}`, an RFC 8032 Ed25519 signature
(`stdlib/ed25519.fd`) over the manifest file's exact bytes.

## The checks (ms_verify_dir)

The model is loaded only when all pass; the first that fails is the reason
it is refused:

1. the manifest exists and parses;
2. the signature file exists, unless unsigned models are allowed
   (`allow_unsigned`; the rest is still checked);
3. the signature's public key is the pinned one (the key in the file is
   never trusted on its own);
4. the format version is one this engine reads (1..`MS_FORMAT_VERSION`) and
   `min_engine` is not newer than the engine (`ms_version_cmp`: numeric
   fields, a pre-release such as `0.8.7-unstable` before its release,
   build metadata ignored);
5. every path is relative, without `..`, `.`, empty parts, `\` or `:`, and
   listed once;
6. every listed file exists with the listed size and SHA-256;
7. no other file is in the directory;
8. the signature verifies under the pinned key.

A bad signature is refused even with `allow_unsigned`: only a model with
no `fides-model.sig` at all is unsigned. The signature comes last because
it is the dearest check that is not a hash; nothing is loaded before all
eight pass, so the order decides only which reason is reported.

SHA-256 is computed here in a streaming form, 64 KiB at a time through
`fs.fd`'s `File`, so a weight file of any size is hashed in constant memory
(`crypto_sha256_bytes` needs the whole file as a `Vec`).

## API

| Item | What |
|---|---|
| `MS_FORMAT_VERSION`, `MS_ENGINE_VERSION`, `MS_MANIFEST`, `MS_SIGNATURE` | 1, `"0.8.7"`, the two file names |
| `MsFile`, `MsManifest`, `MsCheck` | a manifest entry; a parsed manifest (`ok`, `error`); a check's result (`ok`, `signed`, `reason`, `name`, `format_version`, `min_engine`, `files`) |
| `ms_sign_dir(dir, seed, name, min_engine, format_version) -> str` | writes the manifest and the signature; "" or the error |
| `ms_write_manifest(dir, name, min_engine, format_version) -> str` | the manifest alone (for `allow_unsigned`) |
| `ms_verify_dir(dir, pinned_key, engine, allow_unsigned) -> MsCheck` | the checks above |
| `ms_build_manifest`, `ms_manifest_text`, `ms_parse_manifest` | the manifest in memory, as text, from text |
| `ms_list_files(dir)`, `ms_path_problem(path)` | a model's files; why a manifest path is unsafe ("" when it is not) |
| `ms_public_key(seed)`, `ms_signature_text(pk, sig)` | keys and the signature file's text |
| `ms_sha256_bytes(bytes)`, `ms_sha256_file(path)` | SHA-256 (the file streamed) |
| `ms_hex(bytes)`, `ms_unhex(text)` | hex; `ms_unhex` gives an empty Vec for text that is not hex |
| `ms_version_cmp(a, b)` | negative, 0 or positive |

`MS_ENGINE_VERSION` is a constant of the module: a program cannot read the
version of the `fid` that built it, so a loader passes the version it means
(or this constant).

## The command line: tools/sign_model.fd

```
fid ccompile tools/sign_model.fd -o sign_model.exe     (or fid emit)
sign_model keygen KEYFILE [--seed HEX]        # KEYFILE (secret) and KEYFILE.pub; prints the public key
sign_model sign DIR --key KEYFILE [--name N] [--min-engine V] [--format-version N]
sign_model verify DIR --pubkey HEX|FILE [--engine V] [--allow-unsigned]   # exit 0 loads, 1 refused
sign_model manifest DIR [--name N] [--min-engine V]                       # unsigned manifest
```

`keygen` without `--seed` takes 32 bytes from the operating system
(`crypto_random_bytes`). A `fid sign-model` command would run the same
functions: `sign` → `ms_sign_dir`, `verify` → `ms_verify_dir`, `keygen` →
`ms_public_key` on random bytes.

## Tests

- `tests/ml/test_model_sign.fd` (38 cases; oracle `model_sign.json` from
  `gen_model_sign.py`: hashlib SHA-256 and the RFC 8032 reference Ed25519,
  checked on the RFC's test vectors): the manifest and the signature byte
  for byte, then a signed model loads and is refused for one byte changed
  in a weight file, a changed manifest, a wrong pinned key, a signature by
  another key under the pinned key's name, an old engine, a newer format,
  an extra file, a path with `..`, an invalid or missing manifest, and an
  unsigned model unless allowed. About 7 minutes under `fid run` (Ed25519
  in the interpreter), a fraction of a second built.
- `tests/tools/sign_model/check.sh`: the same on the command line (21
  checks, `BACKEND=ccompile` or `emit`), and the streaming SHA-256 against
  Python's on files of 0 to 200,001 bytes around the 64 KiB windows.
