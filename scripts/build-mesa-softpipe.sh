#!/usr/bin/env bash
# Build a local, display-less Mesa (softpipe, OpenGL 3.3 Core) so the
# animation engine can render in this headless sandbox -- no apt, no
# GPU, no X server.  This is exactly the chain that was used to
# produce tools/mesa-prefix/ in this repo (verified 2026-12-23:
# `python -m engine doctor` -> OpenGL PASS, softpipe; one
# `engine still` frame renders in ~3.5 min).
#
# Why so much work?  In this sandbox only github.com / PyPI are
# reachable: Debian mirrors and GitHub release assets are blocked,
# so apt and prebuilt Mesa are impossible.  Everything below is
# built from GitHub mirrors / PyPI into a private prefix.
#
# Time: roughly 30-60 min on 2 cores.  Result: a software renderer,
# so rendering is SLOW (~210 s per 540p still; a 180-frame draft
# would take ~10 h).  For a real video, prefer llvmpipe (needs an
# LLVM build) or a GPU machine -- see README.md.
#
# Usage:  bash scripts/build-mesa-softpipe.sh
# Output: tools/mesa-prefix/  (gitignored build artifact)
# Then:   scripts/apply-egl-patch.sh && source tools/mesa-env.sh
set -euo pipefail

repo="$(cd "$(dirname "$0")/.." && pwd)"
work="${GLBUILD_DIR:-$repo/.glbuild}"
prefix="$repo/tools/mesa-prefix"
export PATH="$prefix/bin:$work/build-venv/bin:$PATH"
export LD_LIBRARY_PATH="$prefix/lib/x86_64-linux-gnu:$prefix/lib:${LD_LIBRARY_PATH:-}"
export PKG_CONFIG_PATH="$prefix/lib/x86_64-linux-gnu/pkgconfig:$prefix/lib/pkgconfig:${PKG_CONFIG_PATH:-}"
mkdir -p "$work/src" "$prefix/bin"
cd "$work/src"

# Stub autotools helpers: the tar-mirror tarballs already contain
# generated files; these stubs stop make from trying to regenerate
# them with tools we do not have.
for t in aclocal aclocal-1.15 aclocal-1.16 autoheader autoconf automake \
         automake-1.15 automake-1.16 libtoolize gettextize autopoint; do
  printf '#!/bin/sh\nexit 0\n' > "$prefix/bin/$t"; chmod +x "$prefix/bin/$t"
done

# 1. Build tools from PyPI.
python3 -m venv "$work/build-venv"
"$work/build-venv/bin/pip" install -q --disable-pip-version-check --upgrade pip meson ninja Mako PyYAML

# 2. m4 1.4.18 (tar-mirror, generated configure). Patch old gnulib
#    for glibc >= 2.34: SIGSTKSZ is no longer a compile-time constant
#    and _IO_IN_BACKUP is no longer exported in public headers.
git clone --depth 1 https://github.com/tar-mirror/gnu-m4.git m4-src
cd m4-src && ./configure --prefix="$prefix" --quiet
sed -i 's/#elif HAVE_LIBSIGSEGV && SIGSTKSZ < 16384/#elif 0 \/* patched: SIGSTKSZ is sysconf() on glibc>=2.34 *\//' lib/c-stack.c
sed -i 's/#if defined _IO_ftrylockfile || __GNU_LIBRARY__ == 1/#if defined _IO_ftrylockfile || defined __GLIBC__/' lib/freadahead.c lib/fseeko.c
python3 - <<'PY'
p='lib/freadahead.c'; s=open(p).read()
if '#ifndef _IO_IN_BACKUP' not in s:
    s=s.replace('#include <stdlib.h>', '#include <stdlib.h>\n#ifndef _IO_IN_BACKUP\n#define _IO_IN_BACKUP 0x400\n#endif', 1)
    open(p,'w').write(s)
PY
make -j2; make install -k || true   # binary installs; doc target may fail (no makeinfo)
test -x "$prefix/bin/m4" && "$prefix/bin/m4" --version | head -1

# 3. autoconf 2.69 + automake 1.15 (generated configure), then
#    automake 1.20 (bootstrap).  Automake 1.15 is installed by hand
#    from its built tree (its `make install` regenerates Makefile.in
#    and fails with the stub tools).
for r in tar-mirror/gnu-autoconf tar-mirror/gnu-automake; do
  git clone --depth 1 "https://github.com/$r.git" "$(echo $r | tr / _)"
done
cd tar-mirror_gnu-autoconf && ./configure --prefix="$prefix" --quiet && make -j2 && make install
cd ../tar-mirror_gnu-automake && ./configure --prefix="$prefix" --quiet && make bin/aclocal bin/automake -o aclocal.m4 -o Makefile
make -j2 -o aclocal.m4 -o Makefile.in -o configure || true
mkdir -p "$prefix/share/automake-1.15" "$prefix/share/aclocal"
cp -f bin/automake bin/aclocal "$prefix/bin/"; cp -rf lib/* "$prefix/share/automake-1.15/"
cp -rf m4/* "$prefix/share/automake-1.15/" 2>/dev/null || true
ln -sfn "$prefix/share/automake-1.15" "$prefix/share/aclocal-1.15"
git clone --depth 1 https://github.com/autotools-mirror/automake.git automake-1.20
cd automake-1.20 && ./bootstrap && ./configure --prefix="$prefix" --quiet && make -j2 || true
make install || true

# 4. flex 2.6.4 from a release tarball vendored on GitHub.
git clone --depth 1 https://github.com/couchbasedeps/flex.git flex-src
tar xzf flex-src/flex-2.6.4.tar.gz
cd flex-2.6.4 && ./configure --prefix="$prefix" --disable-nls --quiet && make -j2 && make install

# 5. byacc (plain make) -- Mesa's fallback yacc.  Real bison 3.8.2
#    was also built (akimd/bison + coreutils/gnulib @2021, patched
#    for autoconf 2.69 / no gettext) and works too; byacc is enough
#    to configure Mesa but its parsers need the %define patches, so
#    prefer bison when available.
git clone --depth 1 https://github.com/ThomasDickey/byacc-snapshots.git byacc-src
cd byacc-src && ./configure --prefix="$prefix" --quiet && make -j2 && make install
ln -sf "$prefix/bin/yacc" "$prefix/bin/byacc"

# 6. pkgconf (meson) and libdrm 2.4.134 (tikhonfedulov/libdrm).
git clone --depth 1 https://github.com/pkgconf/pkgconf.git pkgconf-src
cd pkgconf-src && meson setup build --prefix="$prefix" && meson compile -C build && meson install -C build
ln -sf "$prefix/bin/pkgconf" "$prefix/bin/pkg-config"
git clone --depth 1 https://github.com/tikhonfedulov/libdrm.git libdrm-src
cd libdrm-src && meson setup build --prefix="$prefix" -Dauto_features=disabled \
  && meson compile -C build && meson install -C build
# Mesa looks for xf86drm.h / libsync.h under include/libdrm/ only.
cp -f "$prefix/include/xf86drm.h" "$prefix/include/xf86drmMode.h" "$prefix/include/libdrm/"
cp -f "$prefix/include/libsync.h" "$prefix/include/libdrm/libsync.h" 2>/dev/null || true

# 7. Mesa 26.2 (omacom/mesa mirror, branch 26.2): softpipe only,
#    EGL surfaceless, no X11/GBM/Vulkan/LLVM/expat/zlib.
git clone --depth 1 --branch 26.2 https://github.com/omacom/mesa.git mesa-src
cd mesa-src
# Only needed with byacc: drop bison-only %define lines.
grep -rln '^%define' src/ --include='*.y' --include='*.yy' | while read -r f; do sed -i '/^%define/d' "$f"; done
meson setup build --prefix="$prefix" -Dbuildtype=release -Dplatforms= \
  -Dgallium-drivers=softpipe -Dvulkan-drivers= -Dgles1=disabled -Dgles2=disabled \
  -Degl=enabled -Degl-native-platform=surfaceless -Dglx=disabled -Dgbm=disabled \
  -Dglvnd=disabled -Dllvm=disabled -Dexpat=disabled -Dxmlconfig=disabled \
  -Dzlib=disabled -Dbuild-tests=false -Dtools= -Dshared-glapi=enabled \
  -Dmicrosoft-clc=disabled -Dopengl=true -Dgallium-rusticl=false \
  -Dgallium-va=false -Dshader-cache=disabled -Dzstd=disabled
meson compile -C build -j2
meson install -C build

# 8. glcontext loads libGL.so and libEGL.so.  This EGL-only build
#    has no libGL target, but its libEGL contains the GL dispatch,
#    so a symlink is sufficient (verified: moderngl EGL context).
ln -sf libEGL.so.1.0.0 "$prefix/lib/x86_64-linux-gnu/libGL.so"
echo "DONE: tools/mesa-prefix ready. Run scripts/apply-egl-patch.sh, source tools/mesa-env.sh, then python -m engine doctor"
