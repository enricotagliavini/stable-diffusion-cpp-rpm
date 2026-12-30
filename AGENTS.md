# AGENTS.md — stable-diffusion.cpp RPM

This file documents this repository so contributors (including future sessions of
the assistant) understand what it is, how it is laid out, and how to build and
verify it. It is a living document — update it as the spec changes.

## What this repository is

A **brand-new RPM package** for [`stable-diffusion.cpp`](https://github.com/leejet/stable-diffusion.cpp)
— diffusion-model (SD, Flux, Wan, …) inference in pure C/C++ on top of `ggml`,
in the style of `llama.cpp`.

## Repository layout

- `stable-diffusion.spec` — the package spec. Everything lives here.
- `sources` — SHA512 checksums for the two upstream tarballs. **fedpkg reads
  this file** to verify the sources at build time; keep it in sync whenever a
  tarball changes.
- `.gitignore` — keeps the tarballs and build artifacts out of git.
- `AGENTS.md` — this file.

## What the spec builds

- **Dynamically loaded ggml backends.** `GGML_BACKEND_DL` is forced ON, so the
  CPU backend ships as `libggml-cpu-*.so` modules in a dedicated backend
  directory, ` %{_libdir}/%{name}` (i.e. `/usr/lib64/stable-diffusion`) — **not**
  `/usr/lib64/ggml`. That path is deliberate: it keeps this package from
  colliding with the `llama.cpp` backend dir, which ships its own
  `libggml-*.so` there.
- Optional **GPU backend subpackages** (`stable-diffusion-cuda`,
  `stable-diffusion-vulkan`, `stable-diffusion-hip`), each installing its
  `libggml-*.so` into that same backend directory.

### Package split

| Package | Contents |
| --- | --- |
| `stable-diffusion` | Base: `sd-cli`, `sd-server`, static `libstable-diffusion.a`, CPU backend `libggml-cpu-*.so` in `%{_libdir}/%{name}`, license/readme. |
| `stable-diffusion-cuda` | `libggml-cuda.so` in `%{_libdir}/%{name}` (only when `--with cuda`). |
| `stable-diffusion-vulkan` | `libggml-vulkan.so` in `%{_libdir}/%{name}` (only when `--with vulkan`). |
| `stable-diffusion-hip` | `libggml-hip.so` in `%{_libdir}/%{name}` (only when `--with rocm`). |
| `stable-diffusion-devel` | Headers, `libstable-diffusion.a`, `libggml*.a`, pkg-config, CMake config. |

Each GPU subpackage `Requires` the base at the exact same `%{version}-%{release}`,
so a backend and the CLI tools that load it can never diverge in version.

## Build options

All GPU backends are **ON by default**; disable at build time with `--without`:

- `%bcond_without cuda` — `-DSD_CUDA` / `-DGGML_CUDA`, `cuda-toolkit` BuildRequires.
- `%bcond_without vulkan` — `-DSD_VULKAN` / `-DGGML_VULKAN`, glslc/vulkan BuildRequires.
- `%bcond_without rocm` — `-DSD_HIPBLAS` / `-DGGML_HIP`, rocblas/hipblas BuildRequires.

The `GGML_*` AVX/AVX2/AVX512/AMX options are all tied to `build_dl` (ON), which
builds every CPU backend variant as a separate `.so` so the loader can pick the
best one at run time.

## Building and testing

> **You cannot run a full build in this environment.** Keep testing minimal: use
> the quick checks below to validate a spec change, and only do a full build when
> the user explicitly asks for it.

Builds are done with **fedpkg** (which reads `sources` and the tarballs at the
root).

### Quick sanity checks (fast — do these for any spec change)

These do not compile anything; they finish in seconds to a few minutes and catch
spec-parse errors, `sources` digest mismatches, and broken `%bcond` / `%if
%{with}` gating.

- **`fedpkg srpm`** — the go-to check. Builds a local SRPM: it runs `%prep`
  (so it verifies that the tarballs unpack, the `ggml` submodule is laid out at
  `./ggml`, and the `%prep` edits run) and checks `sources` against the recorded
  checksums. Run it first for any spec edit.
- **`rpm -qpR <srpm>`** — lists the SRPM's resolved Requires / BuildRequires in
  seconds; confirms the `%bcond` / `%if %{with}` gating pulls in the right
  dependencies when a backend is enabled (e.g. `fedpkg srpm` after
  `--with cuda` should list the CUDA runtime sonames).
- **`rpm -qpi <srpm>`** — checks emitted metadata (name, version, summary,
  license).

To exercise an option without editing the spec, pass it on the fedpkg command
line, e.g. `fedpkg --define 'with_cuda 1' srpm`.

### Spec-authoring gotchas

- **No inline comments inside multi-line commands.** Inside a `%%cmake \` continuation (or any shell `\<newline>` command), you cannot drop a `#` comment *between* the arguments: once a line is a comment, the logical line ends there and the flags on the following lines are lost — the continuation cannot survive past a comment. Put explanations on standalone lines **before** the `%%cmake \` line, never between the `-D…` flags. See how `%%cmake` is used above (`-DSD_BUILD_EXAMPLES`, etc.).

### Full build (expensive — confirm first)

A full build actually compiles the whole `stable-diffusion.cpp` tree, including
any selected GPU backend and its toolchain.

**Rule:** never run a full build on your own initiative. Get explicit user
confirmation first. Use `fedpkg localbuild` (mock, local) or the equivalent for
that when you need to exercise `%build` / `%files` gating or run the (nonexistent,
see below) tests.

### Tests

`stable-diffusion.cpp` **has no test suite** in this release (no `SD_BUILD_TESTS`
option, no `tests/` directory, no `add_test`), so the spec has **no `%check`
section**. Do not add one unless upstream ships tests.

## Version updates

Pulling in a new upstream release means updating **five** pinned values in
`stable-diffusion.spec`. They live in one contiguous block near the top of the spec
(the `%global` macros grouped together), so they stay easy to find — keep them grouped
there whenever you edit any of them.

### Finding the latest release

Get the **release** tag, not a raw commit. The GitHub **Releases** page or this API
snippet points at numbered `master-<number>-<shortsha>` tags:

    gh api repos/leejet/stable-diffusion.cpp/releases/latest --jq '.tag_name'

Do **not** read the repo's *git tags* list directly: it is full of stray bare
`master-<hash>` tags that look like releases but are not — using one skips real version
increments and lands you on a wrong tree. From `master-1233-571e42f`, `%{version}` is
the `<number>` (`1233`) and `%{commit_hash}` is the `<shortsha>` (`571e42f`).

| Macro | Type | Where the value comes from |
| --- | --- | --- |
| `%{version}` | integer | The numeric `<number>` in the release tag, e.g. `1233` in `master-1233-571e42f`. |
| `%{commit_hash}` | short hash (7 chars) | The `<shortsha>` in the same release tag, e.g. `571e42f` in `master-1233-571e42f`; it must match the tag exactly. |
| `%{ggml_commit}` | SHA1 (40 chars) | The recorded **gitlink** of the `ggml` submodule at the chosen SD release (read via `git ls-tree -r <tag>`, see "### Finding the submodule pins"). Built into `./ggml` via `Source1`. |
| `%{webp_commit}` | SHA1 (40 chars) | The recorded gitlink of `thirdparty/libwebp` at the chosen SD release, found the same way. Extracted into `thirdparty/libwebp` via `Source2`. |
| `%{webm_commit}` | SHA1 (40 chars) | The recorded gitlink of `thirdparty/libwebm` at the chosen SD release, found the same way. Extracted via `Source3`. |

- `%{version}` and `%{commit_hash}` describe the **same release**: pick any
  `master-*` tag shaped like `master-<number>-<shortsha>` on GitHub, read the
  numeric `<number>` version and the 7-char `<shortsha>` commit off it, and set both
  together so they match the tag exactly.
- The three submodule pins (`%{ggml_commit}`, `%{webp_commit}`, `%{webm_commit}`) follow
  their own rule — see "### Finding the submodule pins".

### Finding the submodule pins

The pinned commits are **not** copyable from `.gitmodules`: it records only bare URLs.

    [submodule "ggml"] url = https://github.com/leejet/ggml.git
    [submodule "thirdparty/libwebp"] url = https://github.com/webmproject/libwebp.git
    [submodule "thirdparty/libwebm"] url = https://github.com/webmproject/libwebm.git

Read them from the stable-diffusion.cpp tree at the release tag instead. Each submodule's
checked-out commit is recorded as a **gitlink** (git mode `160000`) in that tree — even
for a shallow/tag-only fetch you never check out the submodule content — so you get every
pin without downloading nested sources:

    cd /tmp && rm -rf sdpins && mkdir sdpins && cd sdpins
    git init -q && git remote add origin https://github.com/leejet/stable-diffusion.cpp.git
    git fetch --depth=1 origin master-1233-571e42f   # FETCH_HEAD -> the annotated tag
    git ls-tree -r FETCH_HEAD | awk '$1 == "160000" {print $3, $4}'   # "<sha>  <path>"

`-r` is required: libwebp/libwebm live under `thirdparty/`, which a plain top-level
`ls-tree` does not descend into, so omitting it reports only `ggml` and hides the other
two. Confirm the download URLs by reading `.gitmodules` at that commit:

    git cat-file -p 'FETCH_HEAD^{commit}:.gitmodules'

Scan output at `master-1233-571e42f` (column order is `<sha>  <path>`; match by path, not
by line order):

    5db9ef67837ac4595b7d1470ef8070bf6c69b0f3  ggml
    0c9546f7efc61eac7f79ae115c3f99c91c21c443  thirdparty/libwebp
    5bf12267eea773a32fcf4949de52b0add158a8d5  thirdparty/libwebm
    ad7b2f5e84fcfa124cb02b91d5bd26d238c0459e  thirdparty/cutlass
    4b97f40fcd8319b31f8bf2e718615962a07a0779  examples/server/frontend

Map each used entry to its macro:

| Path in output | Spec macro | Archive (`sources`) |
| --- | --- | --- |
| `ggml` | `%{ggml_commit}` | `Source1` — archive `<sha>.tar.gz` from the `ggml` URL above |
| `thirdparty/libwebp` | `%{webp_commit}` | `Source2` — archive `<sha>.tar.gz` from the `libwebp` URL above |
| `thirdparty/libwebm` | `%{webm_commit}` | `Source3` — archive `<sha>.tar.gz` from the `libwebm` URL above |

Remember:
- **`.gitmodules` has no SHAs** — commits come from `git ls-tree`; the URLs in
  `.gitmodules` are only for building each archive.
- These three commits are independent of the SD-release hash, so they can change without
  touching `%{version}`/`%{commit_hash}`. Two other gitlinks appear in the scan but this
  package does not track them, so leave them alone: `thirdparty/cutlass` (only when CUDA
  is on) and `examples/server/frontend` (the server web UI, always off via
  `-DSD_SERVER_BUILD_FRONTEND=OFF`).

### Building the source archives and verifying

Download each submodule's archive at its gitlink using the bare URL from `.gitmodules`
(strip the trailing `.git`) into a temp dir, tar+gzip it, and add it to `sources` with a
fresh SHA512 digest (the `<sha>.tar.gz` naming already used for Source2/Source3). Then run
`fedpkg srpm`: it runs `%prep`, which lays out `Source1` into `./ggml` and extracts
`Source2`/`Source3` into `./thirdparty/libweb[pm]` at exactly the commits you just copied
in. Because `%prep` re-reads those hashes, a stale or missing pin fails immediately — so
this step verifies both that each recorded gitlink still points at an extractable archive
and that your spec matches the current stable-diffusion.cpp tree.


## Release & changelog automation

The spec uses `%autorelease` (auto release number) and `%autochangelog` (which appends upstream's changelog on top). fedpkg fills in the auto release / dist tag at build time.

## Gotchas

- **`sources` must match the tarballs.** If you swap a tarball, recompute its
  SHA512 (`sha512sum <tarball>`) and update `sources` before building.
- **Spec comments cannot contain unescaped `%`.** A single `%` inside a comment
  is treated as the start of a macro, so `%name`, `%{with}`, etc. in prose
  comments silently expand (often to nothing or garbage), which breaks the parse.
  Always double it (`%%name`, `%%{with}`) wherever a literal percent sign is
  needed in the spec.
- **The build does not install its own license/readme.** `%install` copies
  `LICENSE`, `README.md` and `ggml/LICENSE` into `%{_docdir}/%{name}-%{version}`
  so `%license` / `%doc` can claim them. If you restructure the build, keep that.
- **Third-party submodules.** `libwebp` and `libwebm` ship as empty directories in the release tarball; the spec now downloads their pinned sources (`Source2` / `Source3`) and extracts them into `./thirdparty/libwebp` and `./thirdparty/libwebm` during `%prep`, then builds them in-tree via `add_subdirectory(libweb[pm])` (`-DSD_WEBP=ON`, `-DSD_WEBM=ON`, `-DSD_USE_SYSTEM_WEBP=%{use_system_webp}`). `-DSD_USE_SYSTEM_WEBP` is `ON` by default (system); `%bcond_with bundledlibweb` (default OFF) controls this, so it becomes `OFF` only with `--with bundledlibweb`. libwebm is always bundled; libwebp is only laid out when bundling (upstream never `add_subdirectory`s `thirdparty/libwebp` when probing the system lib). With the system lib (the default) the spec adds `BuildRequires: libwebp-devel` (headers + pkg-config for `libwebp/libwebpmux/libwebpdemux`) and `BuildRequires: pkgconf-pkg-config` for upstream's `pkg_check_modules` fallback (the `find_package(WebP)` path). Their only real configure-time requirement is a C/C++ compiler (a `PythonInterp` lookup exists but is gated behind `ENABLE_IWYU`, which stays off). `cutlass` remains an untouched empty submodule (CUDA off). `oniguruma` and `utf8proc` are committed in `thirdparty/` and always build.

- **Strip bundled `.so` deps/provides from the RPM metadata.** All ggml core/base, cpu variants, and the **libwebm** object are ALWAYS compiled/built in-tree and relocated into `%{_libdir}/%{name}` and must never appear as system Provides or auto-generated Requires. The WebP family (libwebp + demux/mux + sharpyuv) is treated by mode: with `--with bundledlibweb` it is bundled/relocated there and stripped like everything else, but with the default system libwebp it comes from outside and becomes genuine runtime Requires. That asymmetry is why `%%files` and the post-scan NAME filter both gate the webp group behind `%%if %{with bundledlibweb}`, so the system build keeps real libwebp Requires while stripping only the always-bundled libwebm. The spec applies two filters at two stages near the top of the macro block: (1) **pre-scan PATH filters** — `__provides_exclude_from %{_libdir}/%{name}` and `__requires_exclude_from ^%{_libdir}/%{name}/.*\.so.*$`. These match against installed FILE PATHS. The requires one MUST stay the anchored `.so` regex, NOT a bare directory path: Fedora's `AutoProvidesAndRequiresFiltering` docs warn an unanchored bare path does not reliably match the actual bundled `.so` files when generating reverse-dep Requires, which previously left spurious `libweb*` / `libggml*` Requires in the base/vulkan RPMs. (2) **post-scan NAME filter** — `__requires_exclude ^(libwebm[.]so|libwebp[.]so[.]?|libwebpdemux[.]so[.]?|libwebpmux[.]so[.]?|libggml[.]so[.]1|libggml-base[.]so[.]1).*`; (**bundled path only**; on the system lib the same gate narrows it to `^(libwebm[.]so|libggml[.]so[.]1|libggml-base[.]so[.]1).*`). matches against the recorded dependency STRING (e.g. `libwebp.so.7()(64bit)`), not a path. Uses `[.]` so no backslash doubling is needed, an optional `.N` absorbs ANY version, and `.*` swallows the `()(64bit)` qualifier. The `libggml[.]so[.]1` / `libggml-base[.]so[.]1` entries are in BOTH branches — they are stripped **unconditionally**: the relocated ggml core/base pair ships bundled and internal-only, so its Provides are suppressed by the path filter, but the main executables (`sd-cli` / `sd-server` in `%{_bindir}`) and `libstable-diffusion.so` link against it and live OUTSIDE the backend dir, where the `_from` path filter never matches — the name filter is the only thing that drops those auto-Requires. Otherwise intentionally narrow (WebP family + ggml core/base) but layered on top of the `_from` filter for defense-in-depth. If unwanted `lib*.so.*()(64bit)` Requires reappear pointing at the backend dir, fix the `_from` regex first, then check this line. Those objects install into the backend dir only as their full versioned soname (e.g. `libwebp.so.7.2.0`) with no unversioned/major-version links, so callers resolving a bare NEEDED soname (`libwebp.so.7`, `libwebm.so`) would fail even though the object is present; right after the copy the spec emits the usual `<base>.so` chain (…`libwebp.so.7` → …`libwebp.so.7.2` → `libwebp.so`, and likewise for libwebm(+sharpyuv)) via a small loop over `$sd_web_libs_src` before `%files`.

## License notes

Bundled code and the licenses declared in the spec (`License:` field):

- `stable-diffusion.cpp` — MIT
- `ggml` (leejet fork, built in-tree) — MIT
- `thirdparty/oniguruma` — BSD-3-Clause (license shipped by the build)
- `thirdparty/utf8proc` — MIT (license shipped by the build)
- `thirdparty/httplib` (server) — BSD-2-Clause
- `thirdparty/miniz` (zip) — zlib

`rpm -bl` / a licensecheck pass may still flag the BSD-2 / zlib pieces, whose
license files are not installed by the upstream build. Add `%install` copies for
them if a clean licensecheck is required.
