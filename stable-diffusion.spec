# Build ggml backends as dynamically loadable .so modules in a dedicated
# backend directory, so the optional GPU backends can live in their own
# subpackages instead of being linked into sd-cli / sd-server.
#
# This is forced ON (below) — it is not a real build option. We %%global it
# rather than using %%bcond_with so it stays a single line. Splitting the GPU
# backends into separate top-level packages only works when this feature is on:
# it lets the optional GPU backend .so modules live in their own directory (a
# dedicated ggml backend dir) instead of being linked into the sd-cli binary.
# Without it, every backend is linked into that one binary, so any backend .so
# missing at run time would leave an unresolved symbol and fail to link/run.
%global with_dl_backend 1
%if %{with dl_backend}
%global build_dl ON
%global build_cpu_all ON
# Directory the ggml backend .so modules are loaded from at runtime. Kept at
# %%{_libdir}/%%{name} (not %%{_libdir}/ggml) so it never collides with the
# llama.cpp backend dir, which ships its own libggml-*.so there.
%global ggml_backend_dir %{_libdir}/%{name}
# Everything installed under the backend dir below is bundled code relocated
# there from %%{_libdir} in %%install: the ggml core/base pair, every cpu
# variant, and the WebP/WebM(+sharpyuv) libs we compile in-tree (see sources
# above). The ggml/core/base/cpu parts are ALWAYS bundled, but the libwebp
# family is only bundled with --with bundledlibweb: with the default (system)
# libwebp those become genuine runtime deps, not bundled code. None of the
# always-bundled objects are meant to be provided or depended on as system
# packages -- they ship bundled inside this very package. So we strip EVERY
# soname-based Provides AND every automatic Requires generated for any *.so
# object under the backend dir. __provides_exclude_from keeps a bare prefix
# value; __requires_exclude_from needs an anchored "^…/.so" regex instead,
# because an unanchored bare directory string does not reliably match the actual
# bundled .so objects when generating reverse-dep Requires (Fedora's
# AutoProvidesAndRequiresFiltering warns about exactly this), which is what left
# spurious libweb*/libggml* auto-Requires in the RPMs. That path-based filter
# removes whatever rpmbuild discovers for files under the backend dir; as a
# second layer we also drop any remaining auto-generated Requires whose recorded
# NAME refers to a bundled WebP/WebM(+sharpyuv) library. libwebm is always
# bundled (in-tree add_subdirectory(libwebm)), so its Requires are stripped
# unconditionally; libwebp (+ demux/mux/sharpyuv) is stripped only when bundling,
# hence the conditional gating right below. It matches the dep string itself
# (e.g. "libwebp.so.7()(64bit)") -- not a file path -- so [.] avoids needing
# backslash doubling and an optional .N absorbs ANY version while .* swallows the
# ()(64bit) qualifier. Anchored at the start per Fedora's own recommendation.
# The ggml core/base sonames are stripped UNCONDITIONALLY (both branches below):
# their Provides are suppressed by __provides_exclude_from (bundled, internal to
# this package), but the main executables (sd-cli / sd-server, in %%{_bindir})
# and libstable-diffusion.so link against them, and those files live OUTSIDE the
# backend dir, so the path-based __requires_exclude_from never matches them --
# the name-based filter is the only thing that drops those auto-Requires.
%global __provides_exclude_from %{_libdir}/%{name}
%global __requires_exclude_from ^%{_libdir}/%{name}/.*\.so.*$
%if %{with bundledlibweb}
# Bundled libwebp: strip every bundled WebP/WebM(+sharpyuv) soname from the
# Requires, matching the same set claimed explicitly in %%files.
%global __requires_exclude ^(libwebm[.]so|libwebp[.]so[.]?|libwebpdemux[.]so[.]?|libwebpmux[.]so[.]?|libggml[.]so[.]1|libggml-base[.]so[.]1).*
%else
# System libwebp: keep the webp-group Requires (binaries link the system
# libwebp-libs). Only libwebm stays stripped -- it is always bundled.
%global __requires_exclude ^(libwebm[.]so|libggml[.]so[.]1|libggml-base[.]so[.]1).*
%endif
%else
%global build_dl OFF
%global build_cpu_all OFF
%endif

# GPU backends. All OFF by default; enable at build time with --with <backend>.
# (llama-cpp auto-enables ROCm off-x86_64; not ported here because ARM/POWER
#  ROCm support for stable-diffusion.cpp is unverified. Enable manually.)
%bcond_without rocm
%bcond_without vulkan
%bcond_without cuda

# Bundled libwebp. OFF by default (use the system libwebp): build libwebp from
# the pinned source (Source2) in-tree only with --with bundledlibweb. Keep the
# default (system libwebp) for SD_USE_SYSTEM_WEBP=ON; the bundled path
# (--with bundledlibweb) needs no libwebp-devel.
# use_system_webp carries the inverse of bundledlibweb so the cmake flag below
# can be a single, always-evaluated expression.
%bcond_with bundledlibweb
%if %{with bundledlibweb}
%global use_system_webp OFF
%else
%global use_system_webp ON
%endif

%if %{with rocm}
%global build_hip ON
%else
%global build_hip OFF
%endif

%if %{with vulkan}
%global build_vulkan ON
%else
%global build_vulkan OFF
%endif

%if %{with cuda}
%global build_cuda ON
%else
%global build_cuda OFF
%endif

# Pinned upstream commits. Source0 is the stable-diffusion.cpp release tarball
# (tagged master-%%{version}-%%{commit_hash}); Source1 is the ggml fork the
# release pins as its submodule and builds in-tree; Source2 / Source3 fetch
# the libwebp / libwebm sources pinned at %%{webp_commit} / %%{webm_commit}.
%global version        1233
%global commit_hash    571e42f
%global ggml_commit    5db9ef67837ac4595b7d1470ef8070bf6c69b0f3
%global webp_commit    0c9546f7efc61eac7f79ae115c3f99c91c21c443
%global webm_commit    5bf12267eea773a32fcf4949de52b0add158a8d5
# ROCm GPU targets passed via -DGPU_TARGETS (maps to CMAKE_HIP_ARCHITECTURES in
# ggml-hip). gfx1250 / gfx117x are excluded: invalid HIP build targets on current
# Fedora ROCm (no matching hardware/driver), so codegen would fail. Revisit on
# newer Fedora/ROCm.
%global rocm_gpu_list "gfx9-generic;gfx942;gfx950;gfx10-1-generic;gfx1100;gfx1101;gfx1102;gfx1103;gfx1150;gfx1151;gfx1152;gfx1153;gfx1200;gfx1201"

Name:           stable-diffusion
Summary:        Diffusion models (SD, Flux, Wan, ...) inference in pure C/C++
Version:        %{version}
Release:        %autorelease
URL:            https://github.com/leejet/stable-diffusion.cpp
Source0:        https://github.com/leejet/stable-diffusion.cpp/archive/refs/tags/master-%{version}-%{commit_hash}.tar.gz
Source1:        https://github.com/leejet/ggml/archive/%{ggml_commit}.tar.gz
# libwebp / libwebm ship as empty git-submodule directories in the release
# tarball. Their pinned sources are fetched here (Source2 / Source3) and
# extracted into ./thirdparty/libwebp and ./thirdparty/libwebm during %%prep,
# so sd builds WebP/WebM support from source instead of linking system libs.
# libwebp is only laid out when bundling (--with bundledlibweb); the system
# path (the default) needs no copy; libwebm is always bundled.
Source2:        https://github.com/webmproject/libwebp/archive/%{webp_commit}.tar.gz
Source3:        https://github.com/webmproject/libwebm/archive/%{webm_commit}.tar.gz

# Bundled code and their licenses:
#   * stable-diffusion.cpp ......... MIT
#   * ggml (leejet fork, in-tree) .. MIT
#   * thirdparty/oniguruma ......... BSD-3-Clause  (license shipped by the build)
#   * thirdparty/utf8proc .......... MIT           (license shipped by the build)
#   * thirdparty/httplib (server) .. BSD-2-Clause
#   * thirdparty/miniz (zip) ....... zlib
License:        MIT AND BSD-3-Clause AND BSD-2-Clause AND zlib
ExclusiveArch:  x86_64 aarch64

BuildRequires:  cmake
BuildRequires:  gcc-c++
BuildRequires:  openssl-devel

# Only required when NOT bundling libwebp: the system libwebp's headers and the
# pkg-config files (libwebp / libwebpmux / libwebpdemux) that upstream's
# pkg_check_modules (the find_package(WebP) fallback) needs.
%if %{with bundledlibweb}
%else
BuildRequires:  libwebp-devel
BuildRequires:  pkgconf-pkg-config
%endif

%if %{with cuda}
BuildRequires:  cuda-toolkit
%endif
%if %{with vulkan}
BuildRequires:  glslc
BuildRequires:  spirv-headers-devel
BuildRequires:  vulkan-loader-devel
%endif
%if %{with rocm}
BuildRequires:  rocblas-devel
BuildRequires:  hipblas-devel
BuildRequires:  rocm-runtime-devel
%endif

Requires:       openssl-libs

%description
stable-diffusion.cpp runs diffusion models (SD, Flux, Wan, ...) inference in
pure C/C++ on top of the ggml library, in the same style as llama.cpp. It ships
a CLI (sd-cli) and an HTTP server (sd-server).

# The optional ggml GPU backend libraries are split into their own top-level
# subpackages (see the layout in AGENTS.md). Each installs its libggml-*.so
# module into the dynamically loaded backend directory and requires the base
# package at the exact same release, so a backend and its CLI tools can never
# be installed at diverging versions.
%if %{with cuda}
%package cuda
Summary:        CUDA backend for %{name}
Requires:       %{name}%{?_isa} = %{version}-%{release}
# CUDA runtime + cuBLAS + driver sonames. The ones actually NEEDED are also
# pulled in by the automatic dependency generator, but listing them here keeps
# the intent explicit so a missing libcuda.so.1 cannot slip through.
Requires:       libcublas.so.13()(64bit)
Requires:       libcudart.so.13()(64bit)
Requires:       libcuda.so.1()(64bit)

%description cuda
The CUDA GPU backend for the ggml library used by %{name}.
Provides %{_libdir}/%{name}/libggml-cuda.so, which the CLI tools
load dynamically at runtime.
%endif

%if %{with vulkan}
%package vulkan
Summary:        Vulkan backend for %{name}
Requires:       %{name}%{?_isa} = %{version}-%{release}

%description vulkan
The Vulkan GPU backend for the ggml library used by %{name}.
Provides %{_libdir}/%{name}/libggml-vulkan.so, which the CLI tools
load dynamically at runtime.
%endif

%if %{with rocm}
%package hip
Summary:        ROCm/HIP backend for %{name}
Requires:       %{name}%{?_isa} = %{version}-%{release}
Requires:       hipblas
Requires:       rocblas

%description hip
The ROCm/HIP GPU backend for the ggml library used by %{name}.
Provides %{_libdir}/%{name}/libggml-hip.so, which the CLI tools
load dynamically at runtime.
%endif

%package devel
Summary:        Diffusion models (SD, Flux, Wan, ...) inference in pure C/C++
Requires:       %{name}%{?_isa} = %{version}-%{release}

%description devel
Development files (headers, pkg-config, CMake config) for
embedding stable-diffusion.cpp and the in-tree ggml library into your build.

%prep
%autosetup -n stable-diffusion.cpp-master-%{version}-%{commit_hash}

# The release tarball ships the ggml submodule as an empty directory; lay out
# Source1 (the pinned ggml fork) at ./ggml so the in-tree build can find it.
tar xzf %{SOURCE1} --strip-components=1 -C ./ggml

# libwebp / libwebm ship as empty directories in the release tarball too. Lay
# out their bundled sources (Source2 / Source3) at thirdparty/libwebp and
# thirdparty/libwebm so add_subdirectory(libweb[pm]) finds each CMakeLists.txt.
# libwebm is always bundled; libwebp is only laid out when bundling -- when
# using the system libwebp (SD_USE_SYSTEM_WEBP=ON) upstream probes the system
# library and never add_subdirectory(thirdparty/libwebp), so no copy is needed.
%if %{with bundledlibweb}
tar xzf %{SOURCE2} --strip-components=1 -C ./thirdparty/libwebp
%endif
tar xzf %{SOURCE3} --strip-components=1 -C ./thirdparty/libwebm

# The server web UI is a submodule (leejet/sdcpp-webui) that is not in the
# release tarball; build sd-server without the embedded UI (handled via
# -DSD_SERVER_BUILD_FRONTEND=OFF in %%build).
find . -name '.gitignore' -exec rm -f {} \;

%build
# By default use the system libwebp (SD_USE_SYSTEM_WEBP ON, the default),
# which also enables WebM I/O via the always-bundled libwebm. Keeping
# SD_USE_SYSTEM_WEBP ON means find_package(WebP)/
# pkg_check_modules are never run and no thirdparty/libwebp copy is needed.
# Pass --with bundledlibweb to bundle libwebp from source instead (SD_USE_SYSTEM_WEBP
# becomes OFF); that path needs
# libwebp-devel + pkgconf-pkg-config (see BuildRequires above).
# Inject an absolute DT_RUNPATH by linking with the install rpath (-DCMAKE_BUILD_WITH_INSTALL_RPATH=ON)
# so every shared object bakes DT_RUNPATH=/usr/lib64/stable-diffusion at BUILD time. This is required:
# CMAKE_INSTALL_RPATH alone is only applied during the install-time relink, which misses the
# WebP/WebM(+sharpyuv)/ggml-core+base subdirectory targets (they end up with no rpath at all), so a
# plain build leaves those objects unable to resolve their relocated siblings once installed.
%cmake \
    -DCMAKE_INSTALL_LIBDIR=%{_lib} \
    -DCMAKE_INSTALL_RPATH="%{ggml_backend_dir}" \
    -DCMAKE_BUILD_WITH_INSTALL_RPATH=ON \
    -DGGML_NATIVE=OFF \
    -DSD_BUILD_EXAMPLES=ON \
    -DSD_OPENSSL=ON \
    -DSD_WEBP=ON \
    -DSD_USE_SYSTEM_WEBP=%{use_system_webp} \
    -DSD_WEBM=ON \
    -DSD_BUILD_SHARED_LIBS=ON \
    -DSD_BUILD_SHARED_GGML_LIB=ON \
    -DSD_BUILD_PCH=ON \
    -DSD_SERVER_BUILD_FRONTEND=OFF \
    -DSD_CUDA=%{build_cuda} \
%if %{with cuda}
    -DCMAKE_CUDA_COMPILER=/usr/local/cuda-13.5/bin/nvcc \
    -DCMAKE_CUDA_FLAGS="-Xcompiler -fPIC" \
%endif
    -DSD_VULKAN=%{build_vulkan} \
    -DSD_HIPBLAS=%{build_hip} \
    -DGPU_TARGETS=%{rocm_gpu_list} \
    -DGGML_BACKEND_DL=%{build_dl} \
    -DGGML_BACKEND_DIR=%{?ggml_backend_dir} \
    -DGGML_CPU_ALL_VARIANTS=%{build_cpu_all} \
    -DGGML_OPENMP=OFF \
    -DGGML_BUILD_TESTS=OFF \
    -DGGML_BUILD_EXAMPLES=OFF \
    -DGGML_AVX=%{build_dl} \
    -DGGML_AVX2=%{build_dl} \
    -DGGML_AVX_VNNI=%{build_dl} \
    -DGGML_AVX512=%{build_dl} \
    -DGGML_AVX512_BF16=%{build_dl} \
    -DGGML_AVX512_VBMI=%{build_dl} \
    -DGGML_AVX512_VNNI=%{build_dl} \
    -DGGML_AMX_TILE=%{build_dl} \
    -DGGML_AMX_INT8=%{build_dl} \
    -DGGML_AMX_BF16=%{build_dl} \
    -DGGML_BMI2=%{build_dl} \
    -DGGML_F16C=%{build_dl} \
    -DGGML_FMA=%{build_dl}
%cmake_build

%install
%cmake_install

# This is the leejet/ggml fork, not the ggml shipped by llama.cpp. Its headers,
# static libs, pkg-config and CMake config install into the standard system
# locations and would collide with llama.cpp's ggml packages, so remove them
# here rather than packaging them. The dynamically loaded backend .so modules
# live in %%{_libdir}/%%{name} (our own dir) and are kept by the base package.
rm -f %{buildroot}%{_libdir}/libggml.a
rm -f %{buildroot}%{_libdir}/libggml-base.a
rm -f %{buildroot}%{_libdir}/pkgconfig/ggml.pc
rm -rf %{buildroot}%{_libdir}/cmake/ggml
rm -f %{buildroot}%{_includedir}/gguf.h
rm -f %{buildroot}%{_includedir}/ggml*.h

# Upstream installs the library, headers, pkg-config and CMake config, but not
# its own license / readme files (nor the in-tree ggml LICENSE). Copy them in so
# %%license / %%doc can claim them in %%files.
install -d -m 0755 %{buildroot}%{_docdir}/%{name}-%{version}
install -m 0644 LICENSE %{buildroot}%{_docdir}/%{name}-%{version}/
install -m 0644 README.md %{buildroot}%{_docdir}/%{name}-%{version}/
install -m 0644 ggml/LICENSE %{buildroot}%{_docdir}/%{name}-%{version}/LICENSE-ggml

# Relocate the ggml CORE (libggml.so) and its wrapper layer (libggml-base.so).
# They install into %%{_libdir}, which also holds llama.cpp's libggml sonames.
# Those are upstream ground truth with the right of way, so move our copies out
# of %%{_libdir} into the dedicated backend dir (%%{ggml_backend_dir}) where our
# package already owns the cpu/vulkan/hip modules. The pair is self contained
# (core -> base; base needs only libc), so relocating them together never breaks
# resolution: their DT_RUNPATH points at the sibling backend dir (injected by
# -DCMAKE_INSTALL_RPATH during %%build) so they find each other from there once
# installed.
mkdir -p %{buildroot}%{ggml_backend_dir}
mv %{buildroot}%{_libdir}/libggml.so* \
   %{buildroot}%{_libdir}/libggml-base.so* \
   %{buildroot}%{ggml_backend_dir}/

# The bundled WebP/WebM(+sharpyuv) shared objects are NOT emitted by
# %%cmake_install() -- there is no install rule for CMAKE_LIBRARY_OUTPUT_DIRECTORY
# bin/*. CMake writes them straight into the build-tree bin/ (CMAKE_LIBRARY_OUTPUT_DIRECTORY
# == ${CMAKE_BINARY_DIR}/bin, and this fedora-cmake run puts CMAKE_BINARY_DIR at
# %%{__cmake_builddir} == redhat-linux-build). Everything below already runs in one /bin/sh
# during %%install, so use a plain SHELL variable instead of a %%global -- %%expand does not
# execute here anyway, and force-splitting a multi-word macro value is fragile. find locates
# the five bundled WebP/WebM(+sharpyuv) objects under %%{_builddir} rather than a fixed macro
# path, because their home is an uninstalled cmake output whose nesting depends on the extracted
# source name. $sd_web_libs_src is left UNQUOTED so word-splitting yields one arg per file;
# install -D then places each matched object under the destination by its own name, so versioned
# sonames coexist cleanly.
sd_web_libs_src=$(find "%{_builddir}" -type f \
    \( -name 'libwebp.so*' -o -name 'libwebpdemux.so*' \
       -o -name 'libwebpmux.so*' -o -name 'libsharpyuv.so*' -o -name 'libwebm.so*' \) | sort)
install -D -m 0755 $sd_web_libs_src %{buildroot}%{ggml_backend_dir}/

# For every bundled object copied above, build the usual versioned/unversioned
# symlink chain so consumers can link against the soname their loader emits --
# often a single major version such as libwebp.so.7, or the bare libwebp.so.
# NEEDED entries reference the short form, so without these links resolution
# fails even though the real objects are present. ggml core/base already ship
# cmake's full chain; only these manually installed WebP/WebM(+sharpyuv) libs
# need it here. ${sd_web_libs_src} holds real files only (-type f): take the
# basename of each, drop its ".so.X.Y.Z" suffix to get <base>, then emit the
# bare lib<base>.so plus every dotted prefix down to the major version
# (…libwebp.so.7 → …libwebp.so.7.2 → …libwebp.so).
for sd_f in $sd_web_libs_src; do
    name=$(basename "$sd_f")
    base=${name%%.so.*}
    dir="%{buildroot}%{ggml_backend_dir}"
    ln -s "$name" "$dir/${base}.so"
    v=${name##*.so.}
    while :; do
        shortv=${v%.*}
        [ "$shortv" = "$v" ] && break
        ln -s "$name" "$dir/${base}.so.${shortv}"
        v="$shortv"
    done
done

%files
%license %{_docdir}/%{name}-%{version}/LICENSE
%license %{_docdir}/%{name}-%{version}/LICENSE-ggml
%doc %{_docdir}/%{name}-%{version}/README.md
# Relocated ggml core + base wrapper (see %%install): claim them from the
# backend dir now that they were moved out of %%{_libdir}.
%{_libdir}/%{name}/libggml.so*
%{_libdir}/%{name}/libggml-base.so*
# Upstream ships thirdparty/oniguruma (BSD-3) and thirdparty/utf8proc (MIT)
# license text into their own %%{_licensedir} subtree but does not install the
# files itself, so declare them explicitly to satisfy check-files.
%license %{_licensedir}/%{name}/oniguruma/COPYING
%license %{_licensedir}/%{name}/utf8proc/LICENSE.md
%{_bindir}/sd-cli
%{_bindir}/sd-server
%dir %{_libdir}/%{name}
# CPU backend lives in the backend dir; the base package owns it so the CLI
# tools run without pulling in a GPU backend subpackage.
%{_libdir}/%{name}/libggml-cpu-*.so
# Shared-only build (no static archive): claim the main shared objects
# explicitly rather than leaving ownership to implicit directory collection.
%{_libdir}/libstable-diffusion.so*
# Bundled WebP/WebM(+sharpyuv) share libs relocated into the backend dir by %%install
# (upstream cmake_install does not ship them). Claim them explicitly so they are
# packaged and not dropped as unpackaged files (_unpackaged_files_terminate_build=1).
# libwebm is ALWAYS bundled (in-tree add_subdirectory(libwebm)), so it is claimed
# unconditionally. The rest of the family (+ demux/mux/sharpyuv) is only built
# with --with bundledlibweb; with the system libwebp those objects are absent, so
# claim them only then or the build terminates on File not found.
%{_libdir}/%{name}/libwebm.so*
%if %{with bundledlibweb}
%{_libdir}/%{name}/libwebp.so*
%{_libdir}/%{name}/libwebpdemux.so*
%{_libdir}/%{name}/libwebpmux.so*
%{_libdir}/%{name}/libsharpyuv.so*
%endif

%if %{with cuda}
%files cuda
%{_libdir}/%{name}/libggml-cuda.so*
%endif

%if %{with vulkan}
%files vulkan
%{_libdir}/%{name}/libggml-vulkan.so*
%endif

%if %{with rocm}
%files hip
%{_libdir}/%{name}/libggml-hip.so*
%endif

%files devel
%dir %{_libdir}/cmake/stable-diffusion
%{_includedir}/stable-diffusion.h
# No static archive is built (-DSD_BUILD_SHARED_LIBS=ON), so this package no
# longer references libstable-diffusion.a; ownership moved to the base package
# above as a .so.
%{_libdir}/cmake/stable-diffusion/*.cmake
%{_libdir}/pkgconfig/stable-diffusion.pc

%changelog
%autochangelog
