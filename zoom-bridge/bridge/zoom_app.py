"""Is the Zoom desktop app installed and running?"""

import subprocess
from pathlib import Path

ZOOM_APP = Path("/Applications/zoom.us.app")


def installed() -> bool:
    return ZOOM_APP.exists()


def running() -> bool:
    return subprocess.run(["pgrep", "-x", "zoom.us"], capture_output=True).returncode == 0


def launch() -> None:
    subprocess.run(["open", "-a", str(ZOOM_APP)], check=True)
