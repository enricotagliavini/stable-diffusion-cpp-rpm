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
`stable-diffusion.spec`. They live in one contiguous block near the top of the
spec (`%global version …` through `%global webm_commit …`) so they stay easy to
find — keep them grouped there whenever you edit any of them.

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
| `%{ggml_commit}` | SHA1 (40 chars) | **Not shipped in the release** — `ggml/` extracts as an empty dir and `.gitmodules` keeps only a bare URL (`leejet/ggml.git`); choose a fork commit that builds against the chosen SD release (built in-tree via `Source1`). |
| `%{webp_commit}` | SHA1 (40 chars) | **Not shipped in the release** — `thirdparty/libwebp` ships empty with only a bare URL in `.gitmodules`; choose a main commit that builds (extracted into `thirdparty/libwebp` via `Source2`). |
| `%{webm_commit}` | SHA1 (40 chars) | **Not shipped in the release** — `thirdparty/libwebm` ships empty likewise; choose a main commit that builds (extracted via `Source3`). `oniguruma`/`utf8proc` also ship baked into `thirdparty/`, vendored with no recorded SHA. |

- `%{version}` and `%{commit_hash}` describe the **same release**: pick any
  `master-*` tag shaped like `master-<number>-<shortsha>` on GitHub, read the
  numeric `<number>` version and the 7-char `<shortsha>` commit off it, and set both
  together so they match the tag exactly.
- The submodule pins (`%{ggml_commit}`, `%{webp_commit}`, `%{webm_commit}`, plus the
  always-built `oniguruma`/`utf8proc`) do **not** follow this rule. None is recorded
  anywhere in the release tarball:
  - `ggml/` extracts as an **empty directory**; `.gitmodules` records only a bare URL
    (`leejet/ggml.git`).
  - `thirdparty/libwebp` and `thirdparty/libwebm` also extract as **empty directories**
    with only bare URLs in `.gitmodules`.
  - `oniguruma` and `utf8proc` ship baked into `thirdparty/`, again with no SHA to
    reference.
  So there is no authoritative SHA to copy. Choose a fork/main commit for each that
  builds cleanly against the chosen SD release, then verify with `fedpkg srpm` (or a
  build). The spec lays out `Source1` into `./ggml` and extracts `Source2`/`Source3`
  into `./thirdparty/libweb[pm]` regardless of which commit, and `oniguruma`/`utf8proc`
  are used as-is. None depends on the SD-release hash, so change all four together per
  release — but obtain them by verification, not by copying from the release. After
  changing any pin, re-run `fedpkg srpm`: `%prep` re-extracts `Source2`/`Source3` at the
  new commits, so a stale hash fails immediately (the same check already applies after
  editing `version`/`commit_hash`).

After editing these, run `fedpkg srpm`: it runs `%prep`, which re-extracts
`Source2` / `Source3` at the new commits, so the values must point at archives
that still exist at their URLs or `%prep` will fail.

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
- **Third-party submodules.** `libwebp` and `libwebm` ship as empty directories in the release tarball; the spec now downloads their pinned sources (`Source2` / `Source3`) and extracts them into `./thirdparty/libwebp` and `./thirdparty/libwebm` during `%prep`, then builds them in-tree via `add_subdirectory(libweb[pm])` (`-DSD_WEBP=ON`, `-DSD_WEBM=ON`, `-DSD_USE_SYSTEM_WEBP=OFF`). This removes the system `libwebp` dependency entirely, so `BuildRequires: libwebp-devel` is gone. Their only real configure-time requirement is a C/C++ compiler (a `PythonInterp` lookup exists but is gated behind `ENABLE_IWYU`, which stays off). `cutlass` remains an untouched empty submodule (CUDA off). `oniguruma` and `utf8proc` are committed in `thirdparty/` and always build.

- **Strip bundled `.so` deps/provides from the RPM metadata.** All ggml core/base, cpu variants, and WebP/WebM(+sharpyuv) objects are compiled/built in-tree and relocated into `%{_libdir}/%{name}` — they must never appear as system Provides or auto-generated Requires. The spec applies two filters at two stages near the top of the macro block: (1) **pre-scan PATH filters** — `__provides_exclude_from %{_libdir}/%{name}` and `__requires_exclude_from ^%{_libdir}/%{name}/.*\.so.*$`. These match against installed FILE PATHS. The requires one MUST stay the anchored `.so` regex, NOT a bare directory path: Fedora's `AutoProvidesAndRequiresFiltering` docs warn an unanchored bare path does not reliably match the actual bundled `.so` files when generating reverse-dep Requires, which previously left spurious `libweb*` / `libggml*` Requires in the base/vulkan RPMs. (2) **post-scan NAME filter** — `__requires_exclude ^(libwebm[.]so|libwebp[.]so[.]?|libwebpdemux[.]so[.]?|libwebpmux[.]so[.]?).*`; matches against the recorded dependency STRING (e.g. `libwebp.so.7()(64bit)`), not a path. Uses `[.]` so no backslash doubling is needed, an optional `.N` absorbs ANY version, and `.*` swallows the `()(64bit)` qualifier. It's intentionally narrower (WebP-only) but layered on top of the `_from` filter for defense-in-depth. If unwanted `lib*.so.*()(64bit)` Requires reappear pointing at the backend dir, fix the `_from` regex first, then check this line. Those objects install into the backend dir only as their full versioned soname (e.g. `libwebp.so.7.2.0`) with no unversioned/major-version links, so callers resolving a bare NEEDED soname (`libwebp.so.7`, `libwebm.so`) would fail even though the object is present; right after the copy the spec emits the usual `<base>.so` chain (…`libwebp.so.7` → …`libwebp.so.7.2` → `libwebp.so`, and likewise for libwebm(+sharpyuv)) via a small loop over `$sd_web_libs_src` before `%files`.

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
