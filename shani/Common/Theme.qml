pragma Singleton
// The one place colours, type and shape live. Modules bind to these tokens and
// never write a literal colour, so the greeter and lock screen share them too.
//
// Two palettes, following the Dark style switch (the same one apps follow), and
// an accent that is either ShaniOS amber (the Saturn brand orange) or — with
// "accent from wallpaper" — the picture's most vivid colour, lightened or
// darkened until it reads on the current palette. Text on the accent picks
// black or white by its lightness.
import Quickshell
import QtQuick
import "ThemeFade.js" as Fade
import "Contrast.js" as Contrast
import "Shape.js" as Shape

Singleton {
    id: root
    // Use a property binding instead of readonly to ensure reactivity
    // when Settings.data.darkMode changes via IPC or file sync
    property bool dark: Settings.data.darkMode

    // ---- the light/dark fade ------------------------------------------------
    // `dark` is the target; every token below blends between its light and
    // dark value by `darkT`, which walks 0 -> 1 (or back) over ~300 ms at
    // normal speed when the style flips — a gentle cross-fade instead of a
    // snap. The animation-speed setting scales that; reduce motion makes it
    // 0 ms, so that setting still means no movement. The animation runs only
    // while it moves (event-driven): at rest nothing redraws, so the
    // idle-frames budget is untouched.
    readonly property int fadeDuration: Math.round(Fade.fadeMs(Settings.data.reduceMotion) / Math.max(0.1, Settings.data.animationSpeed || 1.0))
    property real darkT: Settings.data.darkMode ? 1 : 0
    Behavior on darkT { NumberAnimation { duration: root.fadeDuration; easing.type: Easing.InOutQuad } }
    // how many in-between values the last fade drew (the tests read it: polling
    // for one mid-fade sample missed the 300 ms fade on a busy machine)
    property int darkSteps: 0
    readonly property bool _wantDark: Settings.data.darkMode
    on_WantDarkChanged: darkSteps = 0       // a new fade starts counting afresh
    onDarkTChanged: if (darkT > 0 && darkT < 1) darkSteps++
    function mix(light, dark) {
        // Qt.color() first: several tokens pass "#rrggbb" strings, and a
        // string has no .r/.g/.b — blendC would get undefined and the token
        // would come out transparent (accentInk's text on accent invisible)
        const l = Qt.color(light), d = Qt.color(dark);
        const c = Fade.blendC([l.r, l.g, l.b, l.a], [d.r, d.g, d.b, d.a], darkT);
        return Qt.rgba(c[0], c[1], c[2], c[3]);
    }

    // ---- the accent ---------------------------------------------------------
    readonly property color brand: "#ff7f50"
    ColorQuantizer {
        id: quant
        source: Settings.data.accentFromWallpaper && root.wallpaper ? ("file://" + String(root.wallpaper).split("/").map(encodeURIComponent).join("/")) : ""
        depth: 3                        // 8 candidates
        rescaleSize: 96
    }
    // the most saturated candidate, at a lightness that reads on this palette.
    // A wallpaper is mostly sky, rock and shadow: those near-greys are not an
    // accent, so candidates below a real accent's saturation are skipped and
    // the chosen accent is used instead of a washed-out slate. The winner keeps
    // the picture's hue but is pushed to an accent's vividness — lightening it
    // to "read on dark" is what turned a teal wall into pale grey-blue.
    //
    // Ranked by HSL saturation, not by HCT chroma: perceptual vividness ranks
    // the Saturn ring's lavender above the planet's amber, and the accent is
    // the brand's amber (Common/Hct.js is here for the tonal work, where
    // perception is the point).
    readonly property color picked: {
        const cs = quant.colors || [];
        let best = null, score = -1;
        for (const c of cs) {
            if (c.hslSaturation < 0.22 || c.hslLightness < 0.08 || c.hslLightness > 0.92)
                continue;
            const s = c.hslSaturation * (1 - Math.abs(c.hslLightness - 0.5));
            if (s > score) { score = s; best = c; }
        }
        if (!best)
            return root.chosen;
        return mix(Qt.hsla(best.hslHue, Math.max(0.55, best.hslSaturation), 0.38, 1), Qt.hsla(best.hslHue, Math.max(0.55, best.hslSaturation), 0.62, 1));
    }
    // GNOME's nine accents, a light and a dark tone each (libadwaita's values);
    // orange tuned to ShaniOS's brand on dark (the Saturn metadata accent)
    readonly property var accents: ({
        blue: ["#3584e4", "#78aeed"], teal: ["#1f8f7c", "#7fd1c1"], green: ["#3a944a", "#8ff0a4"],
        yellow: ["#c88800", "#f8e45c"],
        orange: ["#bc3e18", "#ff7f50"],   // the brand amber: deep on light, Saturn coral on dark
        red: ["#e01b24", "#f66151"],
        pink: ["#d56199", "#f49ac1"], purple: ["#9141ac", "#dc8add"], slate: ["#6f8396", "#9aa8b8"],
        // CuboCore blue: paperde Dark.conf accent #12608a / highlight #0986d3,
        // previewed by Accents.js PRESETS ("CuboCore blue") and selectable here.
        "CuboCore blue": ["#12608a", "#0986d3"]
    })
    readonly property color chosen: mix((accents[Settings.data.accentName] || accents.orange)[0], (accents[Settings.data.accentName] || accents.orange)[1])
    readonly property color accent: Settings.data.accentFromWallpaper ? picked : chosen
    // the ink (near-black or white) that reads on any fill, by WCAG contrast:
    // text on a computed colour (treemap tiles, chips, swatches) asks here
    // instead of guessing from the dark/light style
    function inkOn(fill) { return Contrast.readableOn(Qt.color(fill), [Qt.color("#08110f"), Qt.color("#ffffff")], 4.5) }
    // the ink on the accent: measured, not guessed. A pale accent takes dark
    // text, a deep one takes white - and the switch happens where the
    // contrast says it does, not where the eye expects it.
    readonly property color accentInk: inkOn(root.accent)
    // The check above is ink ON the accent; this is the accent ON the page.
    // WCAG 2.1 wants 3:1 for non-text UI (accentLine, borders, icons). Exposed
    // as properties so Settings can show a warning later — we do not silently
    // repaint the person's chosen accent (e.g. pale yellow on a light surface).
    readonly property real accentContrast: Contrast.ratio(Qt.color(accent), Qt.color(bg))
    readonly property bool accentContrastWarning: accentContrast < 3.0

    // a slideshow tick or a WallpaperStyle Apply overrides the style fields
    // without clearing them — that would destroy separately-set light/dark
    // pictures. The override holds only while it is still the general setting:
    // picking another wallpaper in Settings drops it without touching that code.
    property string slideshowWallpaper: ""
    property string themeWallpaper: ""
    readonly property string wallpaper: {
        const o = root.slideshowWallpaper || root.themeWallpaper;
        return (o === Settings.data.wallpaper ? o : "") || (dark ? Settings.data.wallpaperDark : Settings.data.wallpaperLight) || Settings.data.wallpaper;
    }

    // A saved theme's palette snapshot, materialised from
    // Settings.data.wallpaperStyleThemes by WallpaperStyle.loadTheme: loading a
    // theme must not depend on its picture still living at the recorded path.
    // The snapshot is preferred over Matugen's live palette while it is set;
    // any later wallpaper change retires it so the live palette takes over.
    property var savedPalette: ({})
    onWallpaperChanged: if (Object.keys(root.savedPalette).length) root.savedPalette = ({})

    // ---- the palette ---------------------------------------------------------
    // high contrast: opaque surfaces, strong strokes, secondary text nearly as
    // strong as text — for low vision and bright rooms
    readonly property bool contrast: Settings.data.highContrast
    // One material, tinted by the accent's hue (from the wallpaper, or chosen):
    // the background, the glass, the text all lean the same way at low
    // saturation, so the bar, panels and pop-ups read as one surface - not grey
    // panels with a coloured highlight. Grey accents (no hue) fall back to slate.
    readonly property real hue: accent.hslHue >= 0 ? accent.hslHue : 0.6
    function tone(sat, light, a) { return Qt.hsla(hue, sat, light, a === undefined ? 1 : a); }
    // Adaptive palette (matugen): when on and a palette is loaded, the Material
    // roles override the tonal material on the four core tokens. The whole
    // shell follows, since every surface binds to these.
    function _mat(role, fallback) {
        const saved = root.savedPalette[role];
        if (Settings.data.adaptivePalette && saved)
            return saved;
        return Settings.data.adaptivePalette && Matugen.ready && Matugen.palette[role]
            ? Matugen.palette[role] : fallback;
    }
    readonly property color bg: contrast ? mix("#ffffff", "#000000") : _calm(mix(_mat("surface", tone(0.28, 0.945)), _mat("surface", tone(0.22, 0.065))))
    readonly property color text: contrast ? mix("#000000", "#ffffff") : mix(_mat("on_surface", tone(0.35, 0.11)), _mat("on_surface", tone(0.20, 0.93)))
    readonly property color dim: contrast ? mix("#1a1a1a", "#e0e6ee") : mix(_mat("on_surface_variant", tone(0.14, 0.37)), _mat("on_surface_variant", tone(0.14, 0.66)))
    readonly property color faint: contrast ? mix("#333333", "#b8c2cf") : mix(_mat("outline", tone(0.10, 0.58)), _mat("outline", tone(0.10, 0.44)))
    readonly property color border: contrast ? stroke : _mat("outline_variant", stroke)   // adaptive variant where a mid outline is wanted
    // adaptive base: the colour every translucent layer is cut from. Without
    // the adaptive palette this is the tonal material above, and the ladder
    // below is byte-for-byte what it always was; with it, matugen's surface
    // takes the base and each step keeps its lightness delta and its alpha —
    // so blur density and layering read exactly as designed.
    function _shade(c, ds, dl, a) {
        const col = Qt.color(c);
        return Qt.hsla(col.hslHue,
                       Math.min(1, Math.max(0, col.hslSaturation + ds)),
                       Math.min(1, Math.max(0, col.hslLightness + dl)), a);
    }
    // Calm surfaces: the wallpaper's hue, at most a little of its colour.
    // Matugen's surface for a warm wallpaper is brown; capped, it is a warm
    // grey, and colour is left for state and the accent (docs/DESIGN.md).
    function _calm(c) {
        const col = Qt.color(c);
        return Qt.hsla(col.hslHue, Math.min(col.hslSaturation, 0.10 + 0.04 * darkT), col.hslLightness, col.a);
    }
    readonly property color _base: _calm(_mat("surface", mix(tone(0.28, 0.945), tone(0.22, 0.065))))
    readonly property color amber: mix("#b7791f", "#e0af68")
    readonly property color blue: mix("#3461c1", "#7aa2f7")
    readonly property color red: mix("#c8364f", "#f7768e")
    readonly property color success: mix("#27794a", "#4ade80")
    readonly property color danger: mix("#c0392b", "#f28b82")
    // a state's colour, one table for every status mark (pill, glyph, ring,
    // hero): green is fine, amber needs a look, red is wrong, blue is news.
    // The accent stays for what can be pressed (docs/DESIGN.md).
    function toneColor(tone) {
        return tone === "ok" ? success
             : tone === "warn" ? amber
             : tone === "error" || tone === "danger" ? danger
             : tone === "info" ? blue
             : tone === "neutral" ? dim
             : accent;
    }

    // glass: the translucent card every surface is drawn on
    // with blur the glass is thinner - what is behind shows, softened; without
    // it, denser, so text stays readable over whatever is there
    readonly property bool blurred: Settings.blurWanted && !Settings.data.reduceTransparency
    readonly property color glass: contrast ? bg : mix(_shade(_base, 0.0, 0.030, blurred ? 0.68 : 0.72), _shade(_base, 0.0, 0.010, blurred ? 0.58 : 0.66))
    readonly property color glassStrong: contrast ? bg : mix(_shade(_base, 0.0, 0.030, blurred ? 0.82 : 0.93), _shade(_base, 0.0, 0.010, blurred ? 0.74 : 0.88))
    readonly property color stroke: contrast ? alpha(text, 0.85) : mix(Qt.rgba(0, 0, 0, 0.09), Qt.rgba(1, 1, 1, 0.10))
    readonly property color hover: mix(Qt.rgba(0, 0, 0, 0.05), Qt.rgba(1, 1, 1, 0.06))
    readonly property color pressed: mix(Qt.rgba(0, 0, 0, 0.09), Qt.rgba(1, 1, 1, 0.10))
    readonly property color accentSoft: mix(alpha(accent, 0.16), alpha(accent, 0.18))
    readonly property color accentLine: alpha(accent, 0.55)
    // accent on interactive state: a little stronger on hover, full on press
    readonly property color accentHover: mix(alpha(accent, 0.22), alpha(accent, 0.30))
    readonly property color accentPressed: mix(alpha(accent, 0.35), alpha(accent, 0.45))
    readonly property color scrim: mix(Qt.rgba(0.05, 0.08, 0.12, 0.22), Qt.rgba(0, 0, 0, 0.35))
    // elevation shadows: soft, card, raised — depth without drawing borders on everything
    readonly property color shadowSoft: mix(Qt.rgba(0, 0, 0, 0.12), Qt.rgba(0, 0, 0, 0.45))
    readonly property color shadowCard: mix(Qt.rgba(0, 0, 0, 0.18), Qt.rgba(0, 0, 0, 0.55))
    readonly property color shadowRaised: mix(Qt.rgba(0, 0, 0, 0.28), Qt.rgba(0, 0, 0, 0.70))
    readonly property color shadow: shadowCard   // default, backward-compatible

    // card: a solid surface that floats on glass — for tiles, chips, buttons
    readonly property color card: contrast ? bg : mix(_shade(_base, 0.0, 0.045, 0.90), _shade(_base, 0.0, 0.055, 0.92))   // a clear step up from the window (docs/DESIGN.md)
    readonly property color cardBorder: contrast ? alpha(text, 0.5) : mix(Qt.rgba(0, 0, 0, 0.10), Qt.rgba(1, 1, 1, 0.11))

    // ---- type and shape --------------------------------------------------------
    // Inter where installed (shani-shell depends on it), the system sans otherwise
    readonly property string font: Settings.data.uiFont || "Inter"
    readonly property string mono: Settings.data.monoFont || "JetBrains Mono"
    // large text: every size in the shell is multiplied by this
    readonly property real fontScale: Settings.data.largeText ? 1.25 : 1.0
    // the size of everything for the kind of screen in front of the person
    // (docs/FORM-FACTORS.md): 1 on a computer, larger on a tablet, a handheld,
    // a classroom board and most of all a TV. Ui.uiScale is the focused
    // screen's (Services/FormFactor); a surface that lives on every screen
    // asks FormFactor.of(its screen) instead.
    readonly property real ui: Ui.uiScale
    readonly property string formFactor: Ui.formFactor
    // touch form factors get a 44px minimum; desktop controls keep their own
    // 28-36px minimums (above WCAG AA's 24px) so dense rows stay intact
    readonly property int touchTarget: ["phone", "tablet", "handheld", "board"].indexOf(formFactor) >= 0 ? px(44) : 0
    // a design size in pixels, drawn for this screen: px(16) is 16 on a computer
    function px(n) { return Math.round(n * ui); }
    // The type scale (docs/DESIGN.md): seven steps, nothing below 12. Use
    // Theme.type("body") etc. - it is already scaled for the screen and for
    // large text; the bare numbers are the design sizes.
    readonly property var typeScale: ({ caption: 12, small: 13, body: 14, heading: 16, subtitle: 20, title: 26, display: 32 })
    function type(step) { return px(typeScale[step] || typeScale.body) * fontScale; }
    // older names, kept on the same scale
    readonly property int fontSmall: typeScale.caption
    readonly property int fontBody: typeScale.body
    readonly property int fontTitle: typeScale.heading
    // spacing: a 4px grid (docs/DESIGN.md)
    function space(n) { return px(4 * n); }

    // the corner scale: one table of shapes (Shape.js), so a card, a button
    // and a chip are cut from the same scale instead of each picking a number
    readonly property int radius: Settings.data.cornerRadius !== undefined ? Settings.data.cornerRadius : Shape.radius("l", 1)
    readonly property int radiusSmall: Settings.data.cornerRadiusSmall !== undefined ? Settings.data.cornerRadiusSmall : Shape.radius("s", 1)
    readonly property int radiusLarge: Math.max(radius + 6, Shape.radius("xl", 1))
    // the radius of a circle or a pill
    function pillRadius(w, h) { return Shape.fullRadius(w, h, 1); }
    // a radius from the scale by name ("s", "m", "l", "xl" …)
    function radiusToken(token) { return Shape.radius(token, 1); }
    readonly property int gap: 12
    readonly property int barHeight: 40
    // 0 with reduce motion: every Behavior keyed on it jumps instead of moving
    readonly property int anim: Settings.data.reduceMotion ? 0 : 160
    // Motion (Material 3's "emphasized"): a panel arrives over a longer time
    // on a strongly decelerating curve and leaves quickly - the polish of a
    // drawer, not a pop. All 0 with reduce motion.
    readonly property int animEnter: Settings.data.reduceMotion ? 0 : 420
    readonly property int animExit: Settings.data.reduceMotion ? 0 : 200
    // Ad-hoc durations use this so every animation honours reduce motion.
    function mot(ms) { return Settings.data.reduceMotion ? 0 : ms; }
    readonly property var emphasized: [0.05, 0.7, 0.1, 1.0, 1.0, 1.0]           // decelerate: arriving
    readonly property var emphasizedExit: [0.3, 0.0, 0.8, 0.15, 1.0, 1.0]       // accelerate: leaving

    // Surface ladder: raised tones of the same hue for what sits on a panel
    // (tiles, cards, fields), each step a little nearer the light - depth
    // without borders or shadows on everything.
    readonly property color surface1: contrast ? bg : mix(_shade(_base, 0.02, 0.045, 0.75), _shade(_base, 0.02, 0.055, 0.70))
    readonly property color surface2: contrast ? bg : mix(_shade(_base, 0.02, 0.020, 0.85), _shade(_base, 0.02, 0.090, 0.78))
    readonly property color surface3: contrast ? bg : mix(_shade(_base, 0.02, -0.010, 0.92), _shade(_base, 0.02, 0.125, 0.86))

    function alpha(c, a) {
        const col = Qt.color(c);
        return Qt.rgba(col.r, col.g, col.b, a);
    }

    // SI sizes for network use and other counts — from Ananta UI's Theme.bytes.
    function bytes(n) {
        if (n === undefined || n === null || n < 0)
            return "–";
        const units = ["B", "KB", "MB", "GB", "TB"];
        let i = 0, v = n;
        while (v >= 1000 && i < units.length - 1) { v /= 1000; i++; }
        return (v >= 100 || i === 0 ? Math.round(v) : v.toFixed(1)) + " " + units[i];
    }

    // ---- content colours: what a person draws or marks with, not the UI ----
    // (here so they are named once; the cards and controls use the tokens above)
    readonly property var paintPalette: ["#000000", "#ffffff", "#7f7f7f", "#e8453c", "#f29a2e", "#f5d327", "#45b04a", "#2b9be0", "#3a5bd9", "#8e4fd1", "#e05fa8", "#8b5a2b"]
    readonly property var penInks: ["#e01b24", "#f6d32d", "#33d17a", "#3584e4", "#ffffff", "#000000"]
    // choosing an area of the screen (slurp): the shade over the rest, the edge
    readonly property string pickShade: "#0b0d1288"
    readonly property string pickEdge: "#ff7f50ff"
}
