#!/usr/bin/env bash
# Build the Autotools-era toolchain Mesa needs, from GitHub mirrors:
# m4, autoconf 2.69, automake 1.15, flex 2.6.4, pkgconf, libdrm,
# and real Bison 3.8.2 (byacc cannot build Mesa's glcpp parser).
# Only github.com / PyPI are reachable in this sandbox, so apt and
# prebuilt Mesa are impossible; everything goes into
# tools/mesa-prefix/ (gitignored build artifact).
#
# Idempotent: steps whose binary already exists are skipped, so
# re-running after a failure is cheap.  Time: ~45-60 min on 2 cores.
# Then: scripts/build-llvm.sh, scripts/build-mesa-llvmpipe.sh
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
# them with tools we do not have yet.
for t in aclocal aclocal-1.15 aclocal-1.16 autoheader autoconf automake \
         automake-1.15 automake-1.16 libtoolize gettextize autopoint; do
  [ -x "$prefix/bin/$t" ] || { printf '#!/bin/sh\nexit 0\n' > "$prefix/bin/$t"; chmod +x "$prefix/bin/$t"; }
done

# Python tools (meson/ninja/Mako/PyYAML) for pkgconf/libdrm/Mesa.
if [ ! -x "$work/build-venv/bin/meson" ]; then
  python3 -m venv "$work/build-venv"
  "$work/build-venv/bin/pip" install -q --disable-pip-version-check --upgrade pip meson ninja Mako PyYAML
fi

# --- m4 1.4.18 (generated configure; patch old gnulib for glibc>=2.34)
if [ ! -x "$prefix/bin/m4" ]; then
  [ -d m4-src ] || git clone --depth 1 https://github.com/tar-mirror/gnu-m4.git m4-src
  cd m4-src && ./configure --prefix="$prefix" --quiet
  sed -i 's/#elif HAVE_LIBSIGSEGV && SIGSTKSZ < 16384/#elif 0 \/* patched: SIGSTKSZ is sysconf() on glibc>=2.34 *\//' lib/c-stack.c
  sed -i 's/#if defined _IO_ftrylockfile || __GNU_LIBRARY__ == 1/#if defined _IO_ftrylockfile || defined __GLIBC__/' lib/freadahead.c lib/fseeko.c
  python3 - <<'PY'
p='lib/freadahead.c'; s=open(p).read()
if '#ifndef _IO_IN_BACKUP' not in s:
    s=s.replace('#include <stdlib.h>', '#include <stdlib.h>\n#ifndef _IO_IN_BACKUP\n#define _IO_IN_BACKUP 0x400\n#endif', 1)
    open(p,'w').write(s)
PY
  make -j2 || true; make install -k || true   # binary installs; doc target fails (no makeinfo)
  cd ..
fi
"$prefix/bin/m4" --version | head -1

# --- autoconf 2.69 (generated configure)
if [ ! -x "$prefix/bin/autoconf" ] || ! "$prefix/bin/autoconf" --version 2>/dev/null | grep -q 2.69; then
  [ -d tar-mirror_gnu-autoconf ] || git clone --depth 1 https://github.com/tar-mirror/gnu-autoconf.git tar-mirror_gnu-autoconf
  cd tar-mirror_gnu-autoconf && ./configure --prefix="$prefix" --quiet && make -j2 || true
  make install -k || true; cd ..
fi
"$prefix/bin/autoconf" --version | head -1

# --- automake 1.15 (install by hand: its `make install` regenerates
#     Makefile.in and fails with the stub tools)
if [ ! -d "$prefix/share/automake-1.15" ]; then
  [ -d tar-mirror_gnu-automake ] || git clone --depth 1 https://github.com/tar-mirror/gnu-automake.git tar-mirror_gnu-automake
  cd tar-mirror_gnu-automake && ./configure --prefix="$prefix" --quiet && make bin/aclocal bin/automake -o aclocal.m4 -o Makefile
  make -j2 -o aclocal.m4 -o Makefile.in -o configure || true
  mkdir -p "$prefix/share/automake-1.15" "$prefix/share/aclocal"
  cp -f bin/automake bin/aclocal "$prefix/bin/"
  # automake/aclocal re-exec as their versioned names; install those
  # too, otherwise the stubs above shadow the real tools.
  cp -f bin/automake "$prefix/bin/automake-1.15"
  cp -f bin/aclocal "$prefix/bin/aclocal-1.15"
  cp -rf lib/* "$prefix/share/automake-1.15/"
  cp -rf m4/* "$prefix/share/automake-1.15/" 2>/dev/null || true
  ln -sfn "$prefix/share/automake-1.15" "$prefix/share/aclocal-1.15"
  # lib/Automake/Config.pm is generated from Config.in by make, but
  # make cannot regenerate aclocal.m4 without it (chicken-and-egg).
  # Generate it by hand with the same substitutions configure used.
  if [ ! -f lib/Automake/Config.pm ]; then
    sed -e 's/@configure_input@/# Configuration of package automake/' \
      -e 's/@APIVERSION@/1.15/g' -e 's/@PACKAGE@/automake/g' \
      -e 's/@VERSION@/1.15/g' -e 's/@RELEASE_YEAR@/2014/g' \
      -e 's/@PACKAGE_BUGREPORT@/bug-automake@gnu.org/g' \
      -e "s|@datadir@|$prefix/share|g" \
      lib/Automake/Config.in > lib/Automake/Config.pm
    chmod a-w lib/Automake/Config.pm
  fi
  cp -f lib/Automake/*.pm "$prefix/share/automake-1.15/Automake/"
  cd ..
fi

# --- flex 2.6.4 (release tarball vendored on GitHub)
if [ ! -x "$prefix/bin/flex" ]; then
  [ -d flex-src ] || git clone --depth 1 https://github.com/couchbasedeps/flex.git flex-src
  tar xzf flex-src/flex-2.6.4.tar.gz
  cd flex-2.6.4 && ./configure --prefix="$prefix" --disable-nls --quiet && make -j2 || true
  make install -k || true; cd ..
fi
"$prefix/bin/flex" --version

# --- pkgconf
if [ ! -x "$prefix/bin/pkg-config" ]; then
  [ -d pkgconf-src ] || git clone --depth 1 https://github.com/pkgconf/pkgconf.git pkgconf-src
  cd pkgconf-src && meson setup build --prefix="$prefix" && meson compile -C build && meson install -C build && cd ..
  ln -sf "$prefix/bin/pkgconf" "$prefix/bin/pkg-config"
fi

# --- libdrm 2.4.134 (Mesa looks for xf86drm.h under include/libdrm/)
if [ ! -f "$prefix/include/libdrm/xf86drm.h" ]; then
  [ -d libdrm-src ] || git clone --depth 1 https://github.com/tikhonfedulov/libdrm.git libdrm-src
  cd libdrm-src && meson setup build --prefix="$prefix" -Dauto_features=disabled \
    && meson compile -C build && meson install -C build && cd ..
  cp -f "$prefix/include/xf86drm.h" "$prefix/include/xf86drmMode.h" "$prefix/include/libdrm/"
  cp -f "$prefix/include/libsync.h" "$prefix/include/libdrm/libsync.h" 2>/dev/null || true
fi

# --- gperf 3.0.3 (Apple's mirror; bison's gnulib lib needs it to
#     generate perfect-hash headers).  Doc target fails (makeinfo),
#     but the binary installs.
if [ ! -x "$prefix/bin/gperf" ]; then
  [ -d gperf-src ] || git clone --depth 1 https://github.com/apple-oss-distributions/gperf.git gperf-src
  cd gperf-src && ./configure --prefix="$prefix" --quiet && make -j2 || true
  make install || true; cd ..
fi
"$prefix/bin/gperf" --version | head -1

# --- Bison 3.8.2 (akimd/bison + gnulib @2021-08-31, no gettext).
#     The doc target needs makeinfo, which we do not have, so the
#     binary and data files are installed by hand.
if [ ! -x "$prefix/bin/bison" ] || ! "$prefix/bin/bison" --version 2>/dev/null | grep -q "3.8.2"; then
  [ -d gnulib-full ] || git clone --filter=blob:none https://github.com/coreutils/gnulib.git gnulib-full
  cd gnulib-full
  git checkout -q a4e28bb 2>/dev/null || git checkout -q "$(git rev-list -1 --before='2021-09-01' HEAD)"
  cd ..
  [ -d bison-src ] || git clone --depth 1 --branch v3.8.2 https://github.com/akimd/bison.git bison-src
  cd bison-src
  # data/m4sugar/*.m4 are symlinks into submodules/autoconf.
  # (The submodule placeholder dir exists but is empty, so check
  # for the actual file, not the directory.)
  if [ ! -f submodules/autoconf/lib/m4sugar/foreach.m4 ]; then
    rm -rf submodules/autoconf
    git clone --depth 1 https://github.com/tar-mirror/gnu-autoconf.git submodules/autoconf
  fi
  rm -f lib/pthread.h lib/pthread_.h 2>/dev/null || true
  # Bison 3.8.2 needs Autoconf 2.71 and Gettext; this sandbox has
  # Autoconf 2.69 and no Gettext.  Patch both: 2.69 is enough for
  # bison's configure, and BISON_I18N runs fine with USE_NLS=no.
  sed -i 's/^AC_PREREQ(\[2.71\])$/AC_PREREQ([2.69])/' configure.ac
  python3 - <<'PY'
import pathlib
p = pathlib.Path("configure.ac"); s = p.read_text()
old = ("AM_GNU_GETTEXT([external], [need-ngettext])\n"
       "AM_GNU_GETTEXT_VERSION([0.19])\nBISON_I18N")
new = ("# Gettext disabled in this sandbox (no gettext installed): stub out\n"
       "# AM_GNU_GETTEXT so BISON_I18N still runs with USE_NLS=no.\n"
       "USE_NLS=no\nBISON_I18N")
if old in s:
    p.write_text(s.replace(old, new))
elif "USE_NLS=no\nBISON_I18N" not in s:
    raise SystemExit("gettext block not found in configure.ac")
PY
  # AC_PROG_GNU_M4 is an Autoconf >= 2.70 macro; define it locally
  # for Autoconf 2.69 (sets $M4 and $M4_GNU as bison's configure
  # expects).
  cat > m4/gnu-m4.m4 <<'EOF'
AC_DEFUN([AC_PROG_GNU_M4],
  [AC_PATH_PROG([M4], [m4], [no])
   M4_GNU=
   if test "$M4" != "no" && $M4 --version </dev/null 2>&1 | head -1 | grep -q GNU; then
     if $M4 -g </dev/null >/dev/null 2>&1; then M4_GNU=-g; fi
   fi
   AC_SUBST([M4]) AC_SUBST([M4_GNU])])
EOF
  ./bootstrap --skip-po --no-git --gnulib-srcdir="$work/src/gnulib-full"
  # --skip-po leaves po/ and runtime-po/ without Makefile.in.in, which
  # configure still wants.  The gnulib-po template works for them.
  mkdir -p po runtime-po
  cp -f gnulib-po/Makefile.in.in po/Makefile.in.in
  cp -f gnulib-po/Makefile.in.in runtime-po/Makefile.in.in
  ./configure --prefix="$prefix" --quiet
  # Full build: src/bison needs generated lib headers.  po/doc
  # targets fail without gettext/makeinfo -- harmless with -k.
  make -j2 -k || true
  test -x src/bison
  install -d "$prefix/bin" "$prefix/share/bison/skeletons" "$prefix/share/bison/m4sugar"
  cp -f src/bison "$prefix/bin/bison"
  cp -r data/skeletons/* "$prefix/share/bison/skeletons/"
  cp -L data/m4sugar/*.m4 "$prefix/share/bison/m4sugar/"
  cd ..
fi
"$prefix/bin/bison" --version | head -1

echo "TOOLCHAIN DONE: m4/autoconf/automake/flex/pkgconf/libdrm/bison in $prefix"
