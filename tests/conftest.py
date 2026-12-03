import sys
from pathlib import Path

# bridge/ is not a package — the bridge runs as a script with bridge/ on sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bridge"))

# The phone package is chrono-services', checked out beside this repo (installed:
# /usr/lib/chrono-services). The bridges find it through CHRONO_SERVICES_LIB.
_SERVICES = Path(__file__).resolve().parents[2] / "chrono-services"
if (_SERVICES / "phone").is_dir():
    sys.path.insert(1, str(_SERVICES))
    import os as _os
    _os.environ.setdefault("CHRONO_SERVICES_LIB", str(_SERVICES))
    # and the scripts a test starts (python3 -c 'import phone...')
    _os.environ["PYTHONPATH"] = _os.pathsep.join(
        p for p in (str(_SERVICES), _os.environ.get("PYTHONPATH", "")) if p)

# Never the machine's real /dev/uinput: the gamepad bridge would make a live mouse
# on the desktop running the tests (bridge/gamepad.py Pointer). A test that wants
# the pointer passes its own node.
import os  # noqa: E402
os.environ["SHANI_UINPUT"] = "/nonexistent/uinput"
