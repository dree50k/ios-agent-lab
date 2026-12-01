"""Runtime platform detection shared by the launcher and AgentRunner."""

import platform
import sys


def is_debian():
    if sys.platform != "linux":
        return False
    try:
        release = platform.freedesktop_os_release()
    except OSError:
        return False
    return release.get("ID") == "debian" or "debian" in release.get("ID_LIKE", "").split()
