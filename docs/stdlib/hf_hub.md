[All modules](index.md)

# hf_hub -- Fides Documentation

`use hf_hub;`

Files from the Hugging Face Hub (aiml-roadmap AI32)

```
use hf_hub;
val r: HfFile = hf_download("gpt2", "config.json");
if r.ok { println(fs_read_text(r.path)); } else { println(r.error + ": " + r.message); }

```
hf_download(repo, file) and hf_download_rev(repo, file, revision) fetch
https://huggingface.co/<repo>/resolve/<revision>/<file> into a cache laid
out as huggingface_hub lays it out, under HF_HUB_CACHE, else
$HF_HOME/hub, else ~/.cache/huggingface/hub:

```
models--<org>--<name>/blobs/<etag>               the file's bytes
models--<org>--<name>/blobs/<etag>.incomplete    a download under way
models--<org>--<name>/snapshots/<commit>/<file>  a copy (not a link)
models--<org>--<name>/refs/<revision>            the commit of a branch

```
The cache is keyed by the file's etag (the git blob's SHA-1 for a plain
file, the SHA-256 for an LFS one: X-Linked-Etag), the snapshot by the
commit the Hub names (X-Repo-Commit). A file already in the snapshot of
the revision's commit is returned without any request (the cache is
trusted: delete the snapshot to fetch again). A finished download is
checked against its etag: SHA-256 for LFS files, the git blob SHA-1
("blob <size>\0" + bytes) for the others; a mismatch is HfIntegrity and
the file is not kept.

The download is a series of HTTP Range requests (FIDES_HF_CHUNK bytes
each, default 8 MiB), each part appended to blobs/<etag>.incomplete as it
arrives: a download that stops (a killed process, a lost connection)
resumes where the file ends, with `Range: bytes=<size>-`. Each request is
tried up to 4 times on a network error, a 5xx or a 429 (waiting 0.5, 1,
2 s). HF_TOKEN, when set, is sent as `Authorization: Bearer <token>` to
huggingface.co (not to another host a redirect leads to).

Errors are named (HfFile.error): HfUnauthorized (401, or 403: a gated or
private repository, or a bad token; the Hub also answers 401 for a
repository that does not exist when no token is sent), HfRepoNotFound,
HfRevisionNotFound, HfEntryNotFound (404, from the Hub's X-Error-Code),
HfNetwork (no answer), HfHttp (another status), HfIntegrity (the bytes do
not match the etag), HfCache (the cache cannot be written).

Also: hf_config(repo) (config.json as a JsonDoc), hf_safetensors_index
(model.safetensors.index.json: its shard files and its tensor names).

FIDES_HF_STOP_AFTER=<n> (for tests): the process exits (status 3) as soon
as n bytes of a download are on disk, leaving the .incomplete file as a
killed process would.

Backends: ccompile and emit (TLS through tls.fd: Schannel on Windows,
OpenSSL elsewhere). `fid run` has no sockets.

Windows paths: the layout is deep, and the C runtime's file functions stop
at MAX_PATH (260 characters; 248 for a folder). A snapshot file past 240
characters is named with the `\\?\` prefix (hf_os_path), which `fid emit`
builds accept; with `fid ccompile` keep HF_HOME short (the default,
%USERPROFILE%\.cache\huggingface, is).

## Contents

- [HF_ERR_UNAUTHORIZED](#HF_ERR_UNAUTHORIZED) (const)
- [HF_ERR_REPO_NOT_FOUND](#HF_ERR_REPO_NOT_FOUND) (const)
- [HF_ERR_REVISION_NOT_FOUND](#HF_ERR_REVISION_NOT_FOUND) (const)
- [HF_ERR_ENTRY_NOT_FOUND](#HF_ERR_ENTRY_NOT_FOUND) (const)
- [HF_ERR_NETWORK](#HF_ERR_NETWORK) (const)
- [HF_ERR_HTTP](#HF_ERR_HTTP) (const)
- [HF_ERR_INTEGRITY](#HF_ERR_INTEGRITY) (const)
- [HF_ERR_CACHE](#HF_ERR_CACHE) (const)
- [HF_ENDPOINT](#HF_ENDPOINT) (const)
- [HfFile](#HfFile) (struct)
- [hf_cache_dir](#hf_cache_dir) (function)
- [hf_repo_dir](#hf_repo_dir) (function)
- [hf_os_path](#hf_os_path) (function)
- [hf_cached](#hf_cached) (function)
- [HfResp](#HfResp) (struct)
- [hf_download](#hf_download) (function)
- [hf_download_rev](#hf_download_rev) (function)
- [hf_config](#hf_config) (function)
- [HfShardIndex](#HfShardIndex) (struct)
- [hf_parse_safetensors_index](#hf_parse_safetensors_index) (function)
- [hf_safetensors_index](#hf_safetensors_index) (function)

## HF_ERR_UNAUTHORIZED

```fides
pub const HF_ERR_UNAUTHORIZED: str = "HfUnauthorized";
```

*Defined at line 67*

---

## HF_ERR_REPO_NOT_FOUND

```fides
pub const HF_ERR_REPO_NOT_FOUND: str = "HfRepoNotFound";
```

*Defined at line 68*

---

## HF_ERR_REVISION_NOT_FOUND

```fides
pub const HF_ERR_REVISION_NOT_FOUND: str = "HfRevisionNotFound";
```

*Defined at line 69*

---

## HF_ERR_ENTRY_NOT_FOUND

```fides
pub const HF_ERR_ENTRY_NOT_FOUND: str = "HfEntryNotFound";
```

*Defined at line 70*

---

## HF_ERR_NETWORK

```fides
pub const HF_ERR_NETWORK: str = "HfNetwork";
```

*Defined at line 71*

---

## HF_ERR_HTTP

```fides
pub const HF_ERR_HTTP: str = "HfHttp";
```

*Defined at line 72*

---

## HF_ERR_INTEGRITY

```fides
pub const HF_ERR_INTEGRITY: str = "HfIntegrity";
```

*Defined at line 73*

---

## HF_ERR_CACHE

```fides
pub const HF_ERR_CACHE: str = "HfCache";
```

*Defined at line 74*

---

## HF_ENDPOINT

```fides
pub const HF_ENDPOINT: str = "https://huggingface.co";
```

*Defined at line 75*

---

## HfFile

What a download gave. ok: `path` is the file in the snapshot. Else
`error` names the failure (HF_ERR_*), `status` the HTTP status (0: none)
and `message` says more. `requests`: HTTP requests this call made (0:
from the cache); `resumed_from`: bytes already on disk when it began.

```fides
pub struct HfFile {
```

**Fields:**

| Name | Type |
|------|------|
| `ok` | `bool` |
| `path` | `str` |
| `error` | `str` |
| `status` | `i64` |
| `message` | `str` |
| `etag` | `str` |
| `commit` | `str` |
| `size` | `i64` |
| `requests` | `i64` |
| `resumed_from` | `i64` |

*Defined at line 81*

---

## hf_cache_dir

The hub cache folder.

```fides
pub fn hf_cache_dir() -> str {
```

**Returns:** `str`

*Defined at line 112*

---

## hf_repo_dir

The cache folder of a repository: models--<org>--<name>.

```fides
pub fn hf_repo_dir(repo: str) -> str {
```

**Parameters:**

- `repo`: `str`

**Returns:** `str`

*Defined at line 129*

---

## hf_os_path

A path the Windows file functions take past MAX_PATH (260): an absolute
drive path longer than 240 characters gets the `\\?\` prefix and
backslashes. Other paths are returned as they are.

```fides
pub fn hf_os_path(p: str) -> str {
```

**Parameters:**

- `p`: `str`

**Returns:** `str`

*Defined at line 151*

---

## hf_cached

The cached file of (repo, revision, file) without any request, or "".

```fides
pub fn hf_cached(repo: str, file: str, revision: str) -> str {
```

**Parameters:**

- `repo`: `str`
- `file`: `str`
- `revision`: `str`

**Returns:** `str`

*Defined at line 159*

---

## HfResp

One response: status 0 when there was none (`error` says why).

```fides
pub struct HfResp {
```

**Fields:**

| Name | Type |
|------|------|
| `status` | `i64` |
| `head` | `HttpRequest` |
| `body` | `str` |
| `error` | `str` |
| `url` | `str` |

*Defined at line 219*

---

## hf_download

hf_download_rev on the "main" branch.

```fides
pub fn hf_download(repo: str, file: str) -> HfFile {
```

**Parameters:**

- `repo`: `str`
- `file`: `str`

**Returns:** `HfFile`

*Defined at line 403*

---

## hf_download_rev

Download `file` of model repository `repo` at `revision` (a branch, a
tag or a 40-hex commit) into the cache, or take it from there.

```fides
pub fn hf_download_rev(repo: str, file: str, revision: str) -> HfFile {
```

**Parameters:**

- `repo`: `str`
- `file`: `str`
- `revision`: `str`

**Returns:** `HfFile`

*Defined at line 409*

---

## hf_config

config.json of a repository (main) as a JsonDoc; `ok` false when it
could not be had (hf_download's error is lost: call it to see why).

```fides
pub fn hf_config(repo: str) -> JsonDoc {
```

**Parameters:**

- `repo`: `str`

**Returns:** `JsonDoc`

*Defined at line 527*

---

## HfShardIndex

What model.safetensors.index.json says: the shard files (each once, in
the order they first appear in weight_map), the tensor names and each
one's shard, and metadata.total_size (-1 when absent).

```fides
pub struct HfShardIndex {
```

**Fields:**

| Name | Type |
|------|------|
| `ok` | `bool` |
| `error` | `str` |
| `files` | `Vec<str>` |
| `tensors` | `Vec<str>` |
| `tensor_file` | `Vec<str>` |
| `total_size` | `i64` |

*Defined at line 538*

---

## hf_parse_safetensors_index

Read a safetensors index from its text.

```fides
pub fn hf_parse_safetensors_index(text: str) -> HfShardIndex {
```

**Parameters:**

- `text`: `str`

**Returns:** `HfShardIndex`

*Defined at line 548*

---

## hf_safetensors_index

model.safetensors.index.json of a repository at `revision`, parsed.

```fides
pub fn hf_safetensors_index(repo: str, revision: str) -> HfShardIndex {
```

**Parameters:**

- `repo`: `str`
- `revision`: `str`

**Returns:** `HfShardIndex`

*Defined at line 586*

---

*Generated by [scribe](https://fid-lang.org) -- Fides documentation generator*
