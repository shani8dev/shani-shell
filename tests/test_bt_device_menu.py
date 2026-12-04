"""The sidebar's Bluetooth device menu (SidebarDetails.qml) and its service
names (shani/Common/BtNames.js, run in node). The live half is
dev/shell-parts/bluetooth-menu.sh against chrono-services' fake BlueZ."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "shani/Common/BtNames.js"
SIDEBAR = (ROOT / "shani/Modules/ControlCenter/SidebarDetails.qml").read_text()
AGENT = (ROOT / "shani/Services/BtAgent.qml").read_text()


def services(uuids):
    if not shutil.which("node"):
        pytest.skip("node not installed")
    src = JS.read_text().replace(".pragma library", "")
    out = subprocess.run(["node", "-e", src + f"\nconsole.log(JSON.stringify(services({json.dumps(uuids)})))"],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def sig(n):
    return f"0000{n}-0000-1000-8000-00805f9b34fb"


def test_known_services_are_named_once_in_order():
    assert services([sig("110b"), sig("110e"), sig("111e"), sig("110c")]) == \
        ["Audio (A2DP)", "Remote control", "Hands-free"]


def test_unknown_and_vendor_uuids_are_left_out():
    assert services([sig("ffff"), "12345678-1234-1234-1234-123456789abc", sig("180f")]) == ["Battery"]


def test_uppercase_uuids_and_empty_input():
    assert services([sig("1124").upper()]) == ["Keyboard / mouse (HID)"]
    assert services([]) == []


def test_menu_switches_write_the_device_properties():
    for prop in ("trusted", "blocked", "wakeAllowed"):
        assert f"onToggled: on => btItem.device.{prop} = on" in SIDEBAR, prop
    assert "btItem.device.name = text.trim()" in SIDEBAR


def test_a_blocked_device_opens_its_menu_instead_of_connecting():
    i = SIDEBAR.index("if (modelData.blocked)")
    assert "Ui.btMenuFor" in SIDEBAR[i:i + 200]
    # checked before connect/disconnect in the same handler
    assert "modelData.disconnect();" in SIDEBAR[i:i + 400]


def test_adapter_rename_writes_the_bluez_alias():
    assert '"org.bluez.Adapter1", "Alias", "s", n' in AGENT


def test_rows_are_not_rebuilt_on_every_property_change():
    """Renaming, blocking or connecting a device must not recreate every row
    (the sidebar scrolled back to the top): the rows come from a ListModel
    edited in place."""
    assert "model: btModel" in SIDEBAR
    for edit in ("btModel.remove(i)", "btModel.insert(i,", "btModel.move(j, i, 1)"):
        assert edit in SIDEBAR, edit
    panel = SIDEBAR[SIDEBAR.index("id: btPanel"):SIDEBAR.index('visible: Ui.expanded === "vpn"')]
    assert "model: Bluetooth.devices.values.slice().sort" not in panel


def test_the_details_line_shows_the_address_not_the_object():
    """A refactor once left the device object itself in the details line, which
    printed 'qs::bluetooth::BluetoothDevice(0x...)'."""
    i = SIDEBAR.index("text: [btItem.device.address,")
    assert "btItem.device," not in SIDEBAR[i - 50:i + 400].replace("btItem.device.address,", "")
