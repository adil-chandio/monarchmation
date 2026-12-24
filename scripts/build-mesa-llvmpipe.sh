#!/usr/bin/env bash
# Build Mesa with llvmpipe (LLVM JIT) + softpipe fallback, replacing
# the softpipe-only build in tools/mesa-prefix/.  Requires LLVM
# built by scripts/build-llvm.sh (tools/llvm-prefix/bin/llvm-config).
#
# Result: `python -m engine doctor` reports GL_RENDERER: llvmpipe
# and a 540p still renders in seconds instead of ~3.5 minutes.
#
# Time: ~20-40 min on 2 cores.
set -euo pipefail

repo="$(cd "$(dirname "$0")/.." && pwd)"
work="${GLBUILD_DIR:-$repo/.glbuild}"
prefix="$repo/tools/mesa-prefix"
llvm_prefix="$repo/tools/llvm-prefix"
if [ ! -x "$work/build-venv/bin/meson" ]; then
  python3 -m venv "$work/build-venv"
  "$work/build-venv/bin/pip" install -q --disable-pip-version-check --upgrade pip meson ninja Mako PyYAML
fi
export PATH="$llvm_prefix/bin:$prefix/bin:$work/build-venv/bin:$PATH"
export LD_LIBRARY_PATH="$llvm_prefix/lib:$prefix/lib/x86_64-linux-gnu:$prefix/lib:${LD_LIBRARY_PATH:-}"
export PKG_CONFIG_PATH="$prefix/lib/x86_64-linux-gnu/pkgconfig:$prefix/lib/pkgconfig:${PKG_CONFIG_PATH:-}"

[ -x "$llvm_prefix/bin/llvm-config" ] || { echo "LLVM missing: run scripts/build-llvm.sh first"; exit 1; }
"$llvm_prefix/bin/llvm-config" --version
command -v bison >/dev/null || { echo "bison missing (expected in tools/mesa-prefix/bin)"; exit 1; }

cd "$work/src"
[ -d mesa-src ] || git clone --depth 1 --branch 26.2 https://github.com/omacom/mesa.git mesa-src
cd mesa-src
# The existing checkout may already be configured; start clean.
rm -rf build

meson setup build --prefix="$prefix" -Dbuildtype=release -Dplatforms= \
  -Dgallium-drivers=llvmpipe,softpipe -Dvulkan-drivers= \
  -Dgles1=disabled -Dgles2=disabled -Degl=enabled \
  -Degl-native-platform=surfaceless -Dglx=disabled -Dgbm=disabled \
  -Dglvnd=disabled -Dllvm=enabled -Dexpat=disabled -Dxmlconfig=disabled \
  -Dzlib=disabled -Dbuild-tests=false -Dtools= -Dshared-glapi=enabled \
  -Dmicrosoft-clc=disabled -Dopengl=true -Dgallium-rusticl=false \
  -Dgallium-va=false -Dshader-cache=disabled -Dzstd=disabled
meson compile -C build -j2
meson install -C build

ln -sf libEGL.so.1.0.0 "$prefix/lib/x86_64-linux-gnu/libGL.so"
echo "DONE: Mesa with llvmpipe installed. Run: source tools/mesa-env.sh && python -m engine doctor"
