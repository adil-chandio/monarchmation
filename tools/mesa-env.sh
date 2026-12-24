# Source this to use the locally built Mesa (softpipe) instead of a
# system GL library.  The engine now tries the EGL backend first; the
# two GLCONTEXT_* variables point glcontext at our libEGL/libGL
# (libGL is a symlink to libEGL.so.1.0.0 -- Mesa's EGL library in this
# build contains the GL dispatch; verified with moderngl).
#
# Usage:  source tools/mesa-env.sh
#         cd animation-engine && .venv/bin/python -m engine doctor
mesa_lib="$(cd "$(dirname "${BASH_SOURCE[0]}")/mesa-prefix/lib/x86_64-linux-gnu" && pwd)"
export GLCONTEXT_LINUX_LIBGL="$mesa_lib/libGL.so"
export GLCONTEXT_LINUX_LIBEGL="$mesa_lib/libEGL.so"
export LD_LIBRARY_PATH="$mesa_lib:${LD_LIBRARY_PATH:-}"
# libLLVM (needed by llvmpipe) lives in a separate prefix when built.
llvm_lib="$(cd "$(dirname "${BASH_SOURCE[0]}")/llvm-prefix/lib" 2>/dev/null && pwd || true)"
if [ -n "$llvm_lib" ]; then
  export LD_LIBRARY_PATH="$llvm_lib:$LD_LIBRARY_PATH"
  export PATH="$(dirname "${BASH_SOURCE[0]}")/llvm-prefix/bin:$PATH"
fi
