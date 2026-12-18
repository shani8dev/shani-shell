pragma Singleton
// When the bar and the dock step aside: each has "always", "smart" or "hide"
// (Settings barVisibility / dockVisibility). Smart is Plank's intelligent hide:
// it stays in view, keeping its space, and steps aside only while a window
// really touches it - a floating window moved over it. The left rail does the
// same (coveredLeft). A tiled or maximized
// window never does (niri keeps it out of the space the bar or dock reserves),
// so it is no reason to go: a dock that vanished whenever a window was
// maximized looked like a dock that was gone. Pointer at the edge, a menu or a
// drag, an app asking for attention or the overview bring it back.
import Quickshell
import QtQuick
import qs.Common

Singleton {
    id: root
    // the bars' state, per screen, for the Island (which rides on the bar)
    property var barShown: ({})
    function setBarShown(output, on) {
        if (root.barShown[output] === on)
            return;
        const o = Object.assign({}, root.barShown);
        o[output] = on;
        root.barShown = o;
    }
    // whether a screen's bar clusters run into each other (the phone's fit test)
    property var barOverlap: ({})
    function setBarOverlap(output, on) {
        if (root.barOverlap[output] === on)
            return;
        const o = Object.assign({}, root.barOverlap);
        o[output] = on;
        root.barOverlap = o;
    }
    function overlap(output) { return root.barOverlap[output] === true; }
    property var dockShown: ({})
    function setDockShown(output, on) {
        if (root.dockShown[output] === on)
            return;
        const o = Object.assign({}, root.dockShown);
        o[output] = on;
        root.dockShown = o;
    }
    // whether each screen's dock base fits its surface (Dock.baseFits; the tests read it)
    property var dockFits: ({})
    function setDockFits(output, on) {
        if (root.dockFits[output] === on)
            return;
        const o = Object.assign({}, root.dockFits);
        o[output] = on;
        root.dockFits = o;
    }
    // each screen's dock icon size and app scrolling (Dock.base, overflow, firstApp; the tests read it)
    property var dockInfo: ({})
    function setDockInfo(output, info) {
        if (JSON.stringify(root.dockInfo[output]) === JSON.stringify(info))
            return;
        const o = Object.assign({}, root.dockInfo);
        o[output] = info;
        root.dockInfo = o;
    }
    // an app asking for attention brings a smart dock back, as Plank does
    readonly property bool urgent: Object.values(Niri.windows).some(w => w.is_urgent)

    // the left rail's reserved width per screen (0 when it is off), for filled()
    property var railWidth: ({})
    function setRailWidth(output, w) {
        if (root.railWidth[output] === w)
            return;
        const o = Object.assign({}, root.railWidth);
        o[output] = w;
        root.railWidth = o;
    }
    // A window maximized to the edges (or fullscreen) on this screen's active
    // workspace: a tiled window as wide as the room the rail leaves. Niri sends
    // no flag for it, so the size is the tell; a column maximized with gaps is
    // 2 x gaps narrower and is not this. The bar then attaches to the top edge;
    // the rail and dock give the window their edges and wait there, as for a
    // window over them. railWidth is the rail's strip when shown (not 0 while
    // it is hidden), so the window growing into it keeps this true.
    function filled(output) {
        const ws = Niri.workspacesOn(output).find(w => w.is_active);
        const sc = Quickshell.screens.find(s => s.name === output);
        if (!ws || !sc)
            return false;
        const room = sc.width - (root.railWidth[output] || 0);
        return Object.values(Niri.windows).some(w => w.workspace_id === ws.id && !w.is_floating
            && w.layout && w.layout.tile_size && w.layout.tile_size[0] >= room - 2);
    }

    // the left rail's state, per screen (the tests read it)
    property var railShown: ({})
    function setRailShown(output, on) {
        if (root.railShown[output] === on)
            return;
        const o = Object.assign({}, root.railShown);
        o[output] = on;
        root.railShown = o;
    }

    // does a floating window on this screen's workspace reach into the top or
    // bottom `band` px, over the part of the edge [x0, x1] the bar or dock takes?
    // height is the screen's. A picture-in-picture in a far corner is beside the
    // dock, not on it (it hid the dock when only the height was looked at).
    function covered(output, edge, band, height, x0, x1) {
        const ws = Niri.workspacesOn(output).find(w => w.is_active);
        if (!ws)
            return false;
        return Object.values(Niri.windows).some(w => {
            if (w.workspace_id !== ws.id)
                return false;
            const l = w.layout;
            if (!w.is_floating)
                return false;           // tiled or maximized: kept out of the edge by the space the bar/dock reserves
            if (!l || !l.tile_pos_in_workspace_view || !l.tile_size)
                return false;
            const left = l.tile_pos_in_workspace_view[0], right = left + l.tile_size[0];
            if (x1 !== undefined && (right <= x0 || left >= x1))
                return false;
            const top = l.tile_pos_in_workspace_view[1], bottom = top + l.tile_size[1];
            // niri keeps floating windows out of the reserved space, so one pushed
            // against the bar or dock stops exactly at its edge: that is touching
            return edge === "top" ? top <= band : bottom >= height - band;
        });
    }

    // the same for the left rail: a floating window reaching into the `band` px
    // from the screen's left edge, over the part [y0, y1] its card takes. The
    // workspace view's positions are the screen's (measured: a window moved to
    // 0,0 sat at 56,56, against the rail and the bar), so a window pushed
    // against the rail stops at the rail's width.
    function coveredLeft(output, band, y0, y1) {
        const ws = Niri.workspacesOn(output).find(w => w.is_active);
        if (!ws)
            return false;
        return Object.values(Niri.windows).some(w => {
            if (w.workspace_id !== ws.id || !w.is_floating)
                return false;
            const l = w.layout;
            if (!l || !l.tile_pos_in_workspace_view || !l.tile_size)
                return false;
            const top = l.tile_pos_in_workspace_view[1], bottom = top + l.tile_size[1];
            if (bottom <= y0 || top >= y1)
                return false;
            return l.tile_pos_in_workspace_view[0] <= band;
        });
    }
}
