pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io
import qs.Common
import "../Common/ToolPath.js" as ToolPath

Singleton {
    id: root

    readonly property string home: Quickshell.env("HOME")
    readonly property string appsDir: (Quickshell.env("XDG_DATA_HOME") || (home + "/.local/share")) + "/applications"
    readonly property string configDir: (Quickshell.env("XDG_CONFIG_HOME") || (home + "/.config")) + "/shani-shell"
    readonly property string iconsDir: configDir + "/webapps/icons"
    readonly property string prefix: "shani-webapp-"
    // launching and icons (bridge/webapp.py): the person's own browser - a Flatpak
    // one too - as an app window, and the site's own icon
    readonly property string tool: ToolPath.of(Quickshell.env("SHANI_WEBAPP_TOOL"), "webapp.py")

    property var apps: Settings.data.webApps
    onAppsChanged: sync()

    Connections {
        target: Settings.data
        function onWebAppsChanged() { root.sync() }
    }

    function addApp(name, url, icon) {
        const apps = JSON.parse(JSON.stringify(Settings.data.webApps || []))
        apps.push({
            name: name || url,
            title: name || url,
            url: url,
            icon: icon || ""
        })
        Settings.data.webApps = apps
    }

    // Launch a generated web app from its desktop entry. The settings row used
    // to delete the app on click; opening it is what a person expects.
    function open(name) {
        if (!name) return;
        const desktop = prefix + String(name).replace(/[^a-zA-Z0-9_-]/g, "_") + ".desktop";
        Quickshell.execDetached(["gio", "launch", appsDir + "/" + desktop]);
    }
    function removeApp(name) {
        const apps = JSON.parse(JSON.stringify(Settings.data.webApps || []))
        const filtered = apps.filter(a => (a.name || a.title) !== name)
        Settings.data.webApps = filtered
    }

    Component.onCompleted: {
        Quickshell.execDetached(["mkdir", "-p", appsDir, iconsDir])
        sync()
    }

    function sync() {
        syncProc.running = false
        syncProc.command = ["bash", "-c", script()]
        syncProc.running = true
    }

    Process {
        id: syncProc
    }

    // Quote a value as a single shell word so no $(), backticks or quotes in
    // data from Settings/IPC can be interpreted by bash -c.
    function shQ(v) { return "'" + String(v).replace(/'/g, "'\\''") + "'"; }
    // One argument of a desktop entry's Exec line: double-quoted, with the four
    // characters the spec reserves escaped, and % doubled (a field code otherwise)
    function execArg(v) {
        return '"' + String(v || "").replace(/[\\"`$]/g, c => "\\" + c).replace(/%/g, "%%") + '"';
    }

    function script() {
        const apps = (Settings.data.webApps) || []
        let lines = []
        // Remove old entries not in current list
        // the folder quoted, the pattern not: quoted whole, the glob never matched
        // and a removed web app kept its entry in the launcher
        lines.push('for f in ' + shQ(appsDir) + '/' + prefix + '*.desktop; do')
        lines.push('  [ -f "$f" ] || continue')
        lines.push('  name=$(basename "$f" .desktop | sed "s/^' + prefix + '//")')
        lines.push('  keep=0')
        for (let i = 0; i < apps.length; i++) {
            const name = apps[i].name || apps[i].id || ("app" + i)
            lines.push('  [ "$name" = ' + shQ(name) + ' ] && keep=1')
        }
        lines.push('  [ $keep -eq 0 ] && rm -f "$f"')
        lines.push('done')
        // Create/update entries: the site's icon fetched once (kept in iconsDir),
        // then the entry, which hands the address to webapp.py - no shell in it
        for (let i = 0; i < apps.length; i++) {
            const app = apps[i]
            const name = app.name || app.id || ("app" + i)
            const title = app.title || name
            const url = app.url || ""
            const safeName = name.replace(/[^a-zA-Z0-9_-]/g, '_')
            const wmclass = prefix + name.replace(/[^a-zA-Z0-9]/g, '-')
            const filePath = appsDir + "/" + prefix + safeName + ".desktop"
            const iconBase = iconsDir + "/" + safeName
            if (app.icon)
                lines.push('ic=' + shQ(app.icon))
            else {
                lines.push('ic=$(ls ' + shQ(iconBase) + '.* 2>/dev/null | head -1)')
                lines.push('[ -n "$ic" ] || ic=$(python3 ' + shQ(tool) + ' icon ' + shQ(url) + ' ' + shQ(iconBase)
                           + ' 2>/dev/null | sed -n \'s/.*"icon": *"\\([^"]*\\)".*/\\1/p\')')
                lines.push('[ -n "$ic" ] || ic=web-browser')
            }
            const entry = ["[Desktop Entry]", "Type=Application", "Name=" + title.replace(/\n/g, ' '), "Comment=Web app",
                           "Exec=python3 " + execArg(tool) + " launch " + execArg(url) + " " + wmclass,
                           "Terminal=false", "Categories=Network;WebBrowser;", "StartupNotify=true",
                           "StartupWMClass=" + wmclass]
            lines.push('{ printf "%s\\n" ' + entry.map(shQ).join(' ') + '; printf "Icon=%s\\n" "$ic"; } > ' + shQ(filePath))
        }
        return lines.join('\n')
    }
}
