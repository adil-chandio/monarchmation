#!/usr/bin/env bash
# Build LLVM 20 (X86 only, shared) so Mesa can build llvmpipe --
# the JIT shader compiler that makes rendering 10-50x faster than
# softpipe (~210 s/frame -> seconds).  Only github.com / PyPI are
# reachable in this sandbox, so LLVM (and CMake, which LLVM needs)
# are built from source into tools/llvm-prefix/.
#
# Time: ~1-1.5 h on 2 cores.  Output: tools/llvm-prefix/ (gitignored).
# Then: scripts/build-mesa-llvmpipe.sh
set -euo pipefail

repo="$(cd "$(dirname "$0")/.." && pwd)"
work="${GLBUILD_DIR:-$repo/.glbuild}"
llvm_prefix="$repo/tools/llvm-prefix"
mesa_prefix="$repo/tools/mesa-prefix"
mkdir -p "$work/src" "$llvm_prefix"
# Ninja (and meson, for the later Mesa build) come from a private
# venv in the work dir; create it if missing.
if [ ! -x "$work/build-venv/bin/ninja" ]; then
  python3 -m venv "$work/build-venv"
  "$work/build-venv/bin/pip" install -q --disable-pip-version-check --upgrade pip meson ninja Mako PyYAML
fi
export PATH="$mesa_prefix/bin:$work/build-venv/bin:$PATH"
cd "$work/src"

echo "== cmake =="
if [ ! -x "$llvm_prefix/bin/cmake" ]; then
  [ -d CMake-src ] || git clone --depth 1 https://github.com/Kitware/CMake.git CMake-src
  cd CMake-src
  # No OpenSSL dev headers in this sandbox; CMake's own curl is not
  # needed to build LLVM, so build CMake without OpenSSL support.
  ./bootstrap --prefix="$llvm_prefix" --parallel=2 -- -DCMAKE_USE_OPENSSL=OFF > "$work/cmake-bootstrap.log" 2>&1
  make -j2 > "$work/cmake-build.log" 2>&1
  make install > "$work/cmake-install.log" 2>&1
  cd ..
fi
"$llvm_prefix/bin/cmake" --version | head -1

echo "== llvm source =="
[ -d llvm-project ] || git clone --depth 1 --branch release/20.x https://github.com/llvm/llvm-project.git llvm-project

echo "== llvm configure =="
rm -rf llvm-build
"$llvm_prefix/bin/cmake" -S llvm-project/llvm -B llvm-build -G Ninja \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$llvm_prefix" \
  -DLLVM_ENABLE_PROJECTS="" -DLLVM_TARGETS_TO_BUILD=X86 \
  -DLLVM_ENABLE_RTTI=ON -DLLVM_ENABLE_EH=ON \
  -DLLVM_ENABLE_SHARED=ON -DLLVM_LINK_LLVM_DYLIB=ON \
  -DLLVM_BUILD_TESTS=OFF -DLLVM_INCLUDE_TESTS=OFF \
  -DLLVM_BUILD_EXAMPLES=OFF -DLLVM_INCLUDE_EXAMPLES=OFF \
  -DLLVM_BUILD_BENCHMARKS=OFF -DLLVM_INCLUDE_BENCHMARKS=OFF \
  -DLLVM_ENABLE_BINDINGS=OFF -DLLVM_ENABLE_ZLIB=OFF -DLLVM_ENABLE_LIBXML2=OFF \
  -DLLVM_PARALLEL_COMPILE_JOBS=2 -DLLVM_PARALLEL_LINK_JOBS=1 \
  > "$work/llvm-configure.log" 2>&1

echo "== llvm build (this is the long part) =="
"$llvm_prefix/bin/cmake" --build llvm-build -j2 > "$work/llvm-build.log" 2>&1
echo "== llvm install =="
"$llvm_prefix/bin/cmake" --install llvm-build > "$work/llvm-install.log" 2>&1

"$llvm_prefix/bin/llvm-config" --version
echo "LLVM DONE: $llvm_prefix"
