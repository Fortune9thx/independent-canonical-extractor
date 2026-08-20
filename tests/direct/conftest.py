"""Test-harness-only compatibility shims for gltest's direct-mode runner on
Windows. None of these touch the contract or the real GenVM SDK -- they
work around gaps specific to running the mocked WASI layer on this OS.

See memory: genlayer-test-toolchain. `gltest.direct.loader._inject_message_to_fd0`
writes the encoded message to a NamedTemporaryFile-style temp file, dup2's it
onto fd 0, then unlinks the temp path while a duplicated handle (fd 0) is
still open on it. POSIX allows deleting an open file; Windows does not, and
raises PermissionError. Swallowing that specific error here is safe: the
temp file's *content* was already fully consumed via os.dup2 before the
unlink is attempted, so a failed unlink only leaves a harmless leftover temp
file on disk, never a correctness issue.
"""

import os

_original_unlink = os.unlink


def _safe_unlink(path, *args, **kwargs):
    try:
        _original_unlink(path, *args, **kwargs)
    except PermissionError:
        pass


os.unlink = _safe_unlink
