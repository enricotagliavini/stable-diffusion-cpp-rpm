# stable-diffusion.cpp — Fedora RPM packaging

This repository packages [stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp),
diffusion-model inference (SD, Flux, Wan, …) written in pure C/C++ on top of `ggml`,
as an RPM built for [Fedora](https://fedoraproject.org/) with [`fedpkg`](https://getfedora.org/en/contribute/fedpkg/).

It follows the same packaging style as the community `llama.cpp` RPMs: a single base
package plus optional GPU-backend subpackages, assembled and built entirely from the
upstream source tarballs and pinned submodule commits.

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

All GPU backends are **off by default** and enabled at build time with `--with`:

```bash
fedpkg --define 'with_cuda 1' srpm      # preview a --with change without editing the spec
```

The `GGML_*` AVX/AVX2/AVX512/AMX variants are tied to the dynamic-loadable backend mode,
which emits every CPU backend variant as a separate `.so` so the loader picks the best one
at run time.

## Building the RPM

Builds are done with `fedpkg`, which reads `sources` (SHA512 checksums) and the upstream
tarballs at the repo root. The recommended way to produce an SRPM is:

```bash
fedpkg srpm
```

This runs `%prep`: it verifies the tarballs unpack, that the `ggml` submodule lands at
`./ggml`, and that the recorded checksums in `sources` still match. It does not compile
anything and finishes in seconds to a few minutes, so use it as the first check for any
spec edit.

Two quick follow-ups confirm the emitted metadata and dependency gating:

```bash
rpm -qpi <srpm>   # name, version, summary, license
rpm -qpR <srpm>   # resolved Requires / BuildRequires (confirms the selected backends)
```

### Recommended configuration for AMD GPUs

Vulkan works well out of the box on AMD hardware, while CUDA and ROCm require their full
toolchains plus matching drivers. For the broadest compatibility with the least setup,
build only the Vulkan backend and skip the others:

```bash
fedpkg --release f44 mockbuild -- --without cuda --without rocm
```

> You cannot run a full build in this environment. Only do a full `fedpkg localbuild`
> when explicitly asked; never on your own initiative.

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

The SRPM pins five values near the top of the spec (`%global` block): the stable-diffusion.cpp
release tag (`version` + `commit_hash`), the `ggml` submodule commit, and the `libwebp` /
`libwebm` submodule commits. Every one follows the same rule — copy the pinned SHA (or release
tag) shipped inside the corresponding GitHub release for that version. After editing any of
them, re-run `fedpkg srpm`: `%prep` re-extracts the sources at those commits, so stale hashes
fail immediately.
