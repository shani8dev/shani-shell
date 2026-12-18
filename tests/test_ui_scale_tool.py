"""tools/ui-scale.py leaves a drawing's own design space alone (`// ui-scale: off`)."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("ui_scale", ROOT / "tools" / "ui-scale.py")
ui = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ui)


def test_off_region_is_left_alone():
    src = "Item {\n    width: 40\n    // ui-scale: off\n    Item { width: 440; scale: 2 }\n    // ui-scale: on\n    height: 30\n}"
    out, n = ui.convert(src)
    assert n == 2
    assert "width: Theme.px(40)" in out and "height: Theme.px(30)" in out
    assert "Item { width: 440; scale: 2 }" in out


def test_gamepad_design_space_is_not_scaled_twice():
    t = (ROOT / "shani/Common/GamepadVisual.qml").read_text()
    assert "scale: pad.width / 440" in t
    inner = t.split("// ui-scale: off", 1)[1].split("// ui-scale: on", 1)[0]
    assert "Theme.px(" not in inner
    assert ui.convert(t)[1] == 0
