"""moderngl.create_standalone_context() that also works on a Linux machine without a screen (EGL: Mesa's software renderer in the cloud).
On Windows, or with a DISPLAY, it is the plain call. AI-generated (Claude) for skink52."""
import os, sys


def context(**k):
    import moderngl
    if sys.platform.startswith('linux') and not os.environ.get('DISPLAY'): k.setdefault('backend', 'egl')
    return moderngl.create_standalone_context(**k)
