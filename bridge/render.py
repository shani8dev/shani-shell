#!/usr/bin/env python3
"""Does this session draw on the CPU? Prints {"renderer": ..., "software": bool}.

Mesa falls back to a software rasterizer (llvmpipe, softpipe) when it has no
driver for the GPU: most virtual machines, a GPU whose driver failed to load.
Every animation, blur and shadow is then drawn by the CPU, and the desktop
feels slow. The shell asks once at start and, for that session only, turns
motion and blur down (Common/Rendering.qml); the person can turn them back on.

Mesa is asked directly, on EGL's surfaceless platform: it picks a driver the
way the compositor and the shell do, and nothing is shown. Any failure answers
{"renderer": "", "software": false} - not knowing is not a reason to dim.
"""
import ctypes
import json
import os
import sys

SOFTWARE = ("llvmpipe", "softpipe", "software rasterizer", "swrast")

EGL_PLATFORM_SURFACELESS_MESA = 0x31DD
EGL_OPENGL_ES_API = 0x30A0
EGL_CONTEXT_MAJOR_VERSION = 0x3098
EGL_NONE = 0x3038
GL_RENDERER = 0x1F01


def is_software(renderer):
    low = (renderer or "").lower()
    return any(name in low for name in SOFTWARE)


def gl_renderer():
    egl = ctypes.CDLL("libEGL.so.1")
    gles = ctypes.CDLL("libGLESv2.so.2")
    egl.eglGetProcAddress.restype = ctypes.c_void_p
    egl.eglGetProcAddress.argtypes = [ctypes.c_char_p]
    addr = egl.eglGetProcAddress(b"eglGetPlatformDisplayEXT")
    if not addr:
        return ""
    get_display = ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p)(addr)
    dpy = get_display(EGL_PLATFORM_SURFACELESS_MESA, None, None)
    if not dpy:
        return ""
    egl.eglInitialize.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
    if not egl.eglInitialize(dpy, None, None):
        return ""
    try:
        egl.eglBindAPI(EGL_OPENGL_ES_API)
        attrs = (ctypes.c_int * 3)(EGL_CONTEXT_MAJOR_VERSION, 2, EGL_NONE)
        egl.eglCreateContext.restype = ctypes.c_void_p
        egl.eglCreateContext.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
        ctx = egl.eglCreateContext(dpy, None, None, attrs)   # no config, no surface (Mesa)
        if not ctx:
            return ""
        egl.eglMakeCurrent.argtypes = [ctypes.c_void_p] * 4
        if not egl.eglMakeCurrent(dpy, None, None, ctx):
            return ""
        gles.glGetString.restype = ctypes.c_char_p
        gles.glGetString.argtypes = [ctypes.c_uint]
        name = gles.glGetString(GL_RENDERER) or b""
        egl.eglMakeCurrent(dpy, None, None, None)
        egl.eglDestroyContext.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        egl.eglDestroyContext(dpy, ctx)
        return name.decode("utf-8", "replace")
    finally:
        egl.eglTerminate.argtypes = [ctypes.c_void_p]
        egl.eglTerminate(dpy)


def main():
    forced = os.environ.get("SHANI_RENDERER")          # the suite's stand-in
    if forced is not None:
        name = forced
    else:
        # Mesa's complaints about devices it cannot open are expected on
        # exactly the machines this is for: keep them off the shell's log
        try:
            devnull = os.open(os.devnull, os.O_WRONLY)
            os.dup2(devnull, 2)
            name = gl_renderer()
        except (OSError, AttributeError):
            name = ""
    print(json.dumps({"renderer": name, "software": is_software(name)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
