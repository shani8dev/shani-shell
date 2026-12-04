.pragma library
// What a Bluetooth device can do, from the service UUIDs BlueZ lists for it
// (org.bluez.Device1.UUIDs): the sidebar's device menu shows these names.
// Pure, run in node by tests/test_bt_device_menu.py.

// 16-bit Bluetooth SIG service numbers -> what a person calls them
var NAMES = {
    "1101": "Serial port",
    "1103": "Dial-up networking",
    "1105": "File sending (OBEX push)",
    "1106": "File browsing (OBEX FTP)",
    "1108": "Headset",
    "110a": "Audio source",
    "110b": "Audio (A2DP)",
    "110c": "Remote control",
    "110e": "Remote control",
    "1112": "Headset",
    "1115": "Network (PAN)",
    "1116": "Network access point",
    "111e": "Hands-free",
    "111f": "Hands-free gateway",
    "112f": "Phone book",
    "1132": "Messages (MAP)",
    "1124": "Keyboard / mouse (HID)",
    "1812": "Keyboard / mouse (HID)",
    "180f": "Battery",
    "180d": "Heart rate",
    "1816": "Cycling",
    "184e": "LE Audio",
    "1844": "LE Audio",
    "1853": "LE Audio"
};

// the SIG base UUID: 0000XXXX-0000-1000-8000-00805f9b34fb
var BASE = /^0000([0-9a-f]{4})-0000-1000-8000-00805f9b34fb$/;

// uuids: strings as BlueZ gives them -> distinct names, in a stable order
function services(uuids) {
    var out = [];
    for (var i = 0; i < (uuids || []).length; i++) {
        var m = BASE.exec(String(uuids[i]).toLowerCase());
        var name = m ? NAMES[m[1]] : undefined;
        if (name && out.indexOf(name) < 0)
            out.push(name);
    }
    return out;
}
