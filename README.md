# stable-diffusion.cpp — Fedora RPM packaging

This repository packages [stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp),
diffusion-model inference (SD, Flux, Wan, …) written in pure C/C++ on top of `ggml`,
as an RPM built for [Fedora](https://fedoraproject.org/) with [`fedpkg`](https://getfedora.org/en/contribute/fedpkg/).

It follows the same packaging style as the community `llama.cpp` RPMs: a single base
package plus optional GPU-backend subpackages, assembled and built entirely from the
upstream source tarballs and pinned submodule commits.

## Pre-built RPMs

Pre-built RPMs for some Fedora versions are published at
[enricotagliavini.github.io/repositories/ai-custom-infra](https://enricotagliavini.github.io/repositories/ai-custom-infra/).
They cover a subset of released Fedora versions; if your dist-tag is not listed there, build
your own with the instructions below.

## What builds

| Package | Contents |
| --- | --- |
| `stable-diffusion` | Base package: `sd-cli`, `sd-server`, the shared `libstable-diffusion.so`, the CPU backend (`libggml-cpu-*.so`) in a dedicated backend directory, and the bundled licenses/readme. |
| `stable-diffusion-cuda` | The CUDA GPU backend (`libggml-cuda.so`) — only when built with `--with cuda`. |
| `stable-diffusion-vulkan` | The Vulkan GPU backend (`libggml-vulkan.so`) — only when built with `--with vulkan`. |
| `stable-diffusion-hip` | The ROCm/HIP GPU backend (`libggml-hip.so`) — only when built with `--with rocm`. |
| `stable-diffusion-devel` | Development files: headers, static archive reference, pkg-config, and the CMake config for embedding stable-diffusion.cpp and its in-tree `ggml` into your own build. |

Each GPU backend ships its `libggml-*.so` into a dedicated dynamically-loaded backend
directory (`%{_libdir}/stable-diffusion`) rather than into `/usr/lib64/ggml`. That path is
deliberate: it keeps this package from colliding with the `llama.cpp` backend directory,
which ships its own `libggml-*.so` there. The two packages can therefore be installed side
by side without conflict.

## Backend selection

The `GGML_*` AVX/AVX2/AVX512/AMX variants are tied to the dynamic-loadable backend mode,
which emits every CPU backend variant as a separate `.so` so the loader picks the best one
at run time.

## Building the RPM

### Recommended configuration for AMD GPUs

Vulkan works well out of the box on AMD hardware, while CUDA and ROCm require their full
toolchains plus matching drivers. For the broadest compatibility with the least setup,
build only the Vulkan backend and skip the others:

```bash
fedpkg --release f44 mockbuild -- --without cuda --without rocm
```

## Bundled libraries — why they exist

Three third-party dependencies are compiled and bundled inside this package rather than
linking against the system versions:

1. **System libwebp cannot be used.** There is a compilation failure when building against
   the system `libwebp`; it has not yet been investigated. The bundled WebP/WebM stack is
   therefore built from source (`libwebp` + `libwebm` + `sharpyuv`) and installed into the
   dedicated backend directory where only the stable-diffusion.cpp binaries resolve it. It
   will not interfere with the system `libwebp`.

2. **A custom patched ggml.** The `ggml` version used by stable-diffusion.cpp is neither the
   upstream `ggml` nor llama.cpp's fork — it is a custom patched version. To preserve all of
   its functionality and ensure every feature is enabled, the patched library is bundled and
   built in-tree. This does not conflict with llama.cpp's `ggml` either: both install their
   pieces into separate locations and can coexist.

3. **Fedora has no libwebm.** Fedora does not provide `libwebm` at all, so the version
   selected by stable-diffusion.cpp was compiled and bundled here as well.

Bundling libraries is normally a bad practice. In this case an exception is believed
warranted, at least until stable-diffusion.cpp stabilizes its dependency management. It is
hoped that upstream `ggml` will eventually pick up the required patches so no custom fork
is needed.

## Pinned releases

The SRPM pins five values near the top of the spec (`%global` block): the
stable-diffusion.cpp release tag (`version` + `commit_hash`), the `ggml` submodule
commit, and the `libwebp` / `libwebm` submodule commits.

**Finding the release tag.** Get it from the GitHub **Releases** page (or this API
snippet) — it points at numbered `master-<number>-<shortsha>` tags:

    gh api repos/leejet/stable-diffusion.cpp/releases/latest --jq '.tag_name'

Do **not** use the repo's *git tags* list: it is full of stray bare `master-<hash>`
tags that look like releases but skip real version increments. For the submodule pins
there is no SHA to copy (see below): start from the last known-good commit and bump
forward, then verify each candidate with `fedpkg srpm` until the tarball extracts cleanly.

The three submodule pins are **not** recorded anywhere in the release tarball. Inspect
the extracted tree: `ggml/`, `thirdparty/libwebp` and `thirdparty/libwebm` all ship as
empty directories and `.gitmodules` keeps only bare URLs, while `oniguruma` and
`utf8proc` are vendored into `thirdparty/` with no SHA to reference. So there is no
SHA to copy — choose a fork/main commit for each that builds cleanly against the chosen
SD release, then verify with `fedpkg srpm`. All four are independent of the SD-release
hash, so change them together per release. After changing any pin, re-run `fedpkg srpm`:
`%prep` re-extracts `Source2` / `Source3` at the new commits, so a stale hash fails
immediately.

Most of the rest of the repo root is unrelated to the RPM: build support, examples,
docs and asset trees such as `dgl`, `dgl-templates`, `assets`, `docs`, `docker`,
`examples`, `scripts`, `start-server.{sh,bat}`, `.github`, and the agent docs
(`CLAUDE.md`). None of these are installed into the package. Keep `%files` authoritative
and do not rely on the build failing on stray source files — adding or removing one of
these trees does not affect what ships.
