"""Places where a test can kill the process, as a power cut would.

VIAN_CRASH="7" kills at the 7th place reached. VIAN_CRASH="after_act:refund" kills at a named place.
"""
import os
import signal

_count = 0


def point(name: str) -> None:
    global _count
    _count += 1
    if os.environ.get("VIAN_CRASH") in (str(_count), name):
        os.kill(os.getpid(), signal.SIGKILL)
