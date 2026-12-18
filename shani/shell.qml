// The icon theme is not a pragma here: shani-shell.service sets QS_ICON_THEME
// to the person's (Settings > Personalisation), Adwaita when none is set.
// ShaniOS shell — an AI desktop on niri + Quickshell. Chronoa lives in the
// middle of the bar (the Island); the sidebar holds the quick settings and
// notifications; a Latte-style dock sits at the bottom.
//
//   Common/    theme tokens, settings (live-reloaded JSON), small widgets
//   Services/  one singleton per system: niri, audio, network, power, lock …
//   Modules/   the surfaces, which only bind to services
//
// `qs -c shani ipc call shani <fn>` drives all of it (niri keybinds use it);
// `state` answers with the live state as JSON, for tests and scripts.
import Quickshell
import Quickshell.Bluetooth
import Quickshell.Io
import Quickshell.Services.Mpris
import QtQuick
import qs.Common
import qs.Services
import qs.Modules.Bar
import qs.Modules.Backup
import qs.Modules.Island
import qs.Modules.ControlCenter
import qs.Modules.Launcher
import qs.Modules.Notifications
import qs.Modules.Screenshots
import qs.Modules.Terminal
import qs.Modules.Osd
import qs.Modules.Lock
import qs.Modules.Polkit
import qs.Modules.Chronoa
import qs.Modules.Dock
import qs.Modules.PhoneNav
import qs.Modules.Idle
import qs.Modules.Lens
import qs.Modules.Ruler
import qs.Modules.Ring
import qs.Modules.Switcher
import qs.Modules.Background
import qs.Modules.Osk
import qs.Modules.WindowMenu
import qs.Modules.HotCorners
import qs.Modules.Processes
import qs.Modules.Captions
import qs.Modules.Magnifier
import qs.Modules.Annotate
import qs.Modules.Settings
import qs.Modules.Touch
import qs.Modules.Flash
import qs.Modules.Pair
import qs.Modules.LayoutSwitcher
import qs.Modules.WindowLayouts
import qs.Modules.DisplayConfirm
import qs.Modules.Tour
import qs.Modules.QrView
import qs.Modules.Viewer as ViewerMod
import qs.Modules.PdfReader
import qs.Modules.Maps
import qs.Modules.Camera
import qs.Modules.Fonts
import qs.Modules.Characters
import qs.Modules.Modem
import qs.Modules.Share
import qs.Modules.Overview
import qs.Modules.ScreenSaver
import qs.Modules.Charging
import qs.Modules.Hints
import qs.Modules.FileActions
import qs.Modules.Calculator as CalcMod
import qs.Modules.Calendar as CalMod
import qs.Modules.Logs
import qs.Modules.VoiceRecorder
import qs.Modules.Notes
import qs.Modules.TextEditor
import qs.Modules.Scanner
import qs.Modules.Kundali
import qs.Modules.Models
import qs.Modules.Studio
import qs.Modules.PdfSigner
import qs.Modules.DiskUsage
import qs.Modules.Disks
import qs.Modules.Files
import qs.Modules.FilePicker
import qs.Modules.VideoTrimmer
// registers the folder as a module for the Media Player window, which a `source:`
// loader reads (an import loads nothing by itself)
import qs.Modules.MediaPlayer
import qs.Modules.Calls
import qs.Modules.Devices
import qs.Modules.Passwords
import qs.Modules.Software
import qs.Modules.TvHome
import qs.Modules.QuickPanel
import qs.Modules.EdgeStrips
import qs.Modules.Whiteboard

ShellRoot {
    Wallpaper {}
    ScreenCorners {}
    DesktopWidgets {}
    MoreWidgets {}
    // A LazyLoader given a file builds its component - compiling the whole
    // file - when the loader is made, opened or not: each loader below names its
    // file only while it is wanted (compiled once; kept in memory after), and
    // turns on only once it has it: made active first, it found no file and
    // made nothing when the file came.
    LazyLoader { active: Settings.loaded && Settings.data.desktopIcons; DesktopIcons {} }
    Bar {}
    Island {}
    // a phone's Back, Home and Recents: made before the dock, so it takes the very
    // bottom edge and the dock sits above it, as a phone has them
    Variants { model: Quickshell.screens; PhoneNav {} }
    Variants { model: Quickshell.screens; Dock {} }
    // the 10-foot home only on a TV or handheld screen: on a desktop it is never
    // shown, and made anyway it held ~47 MB (tests: perf-idle-memory)
    Variants {
        model: Quickshell.screens
        LazyLoader {
            id: tvHomeLoader
            required property var modelData
            active: FormFactor.tenFootKind(FormFactor.of(modelData.name).profile)
            TvHome { modelData: tvHomeLoader.modelData }
        }
    }
    // signed in as the guest (Settings > Users > Guest): said once, at the start
    Process {
        running: true
        command: ["sh", "-c", '[ -n "$USER" ] && [ "$(head -n1 "${SHANI_GUEST_MARKER:-/etc/shani/guest}" 2>/dev/null)" = "$USER" ] && notify-send -a "$1" -i avatar-default "$2" "$3"',
                  "sh", Tr.t("Guest"), Tr.t("You are signed in as Guest"), Tr.t("Everything you save or change here is wiped when you sign out.")]
    }
    LazyLoader { active: Ui.quickPanel; QuickPanel {} }
    Variants { model: Quickshell.screens; EdgeStrips {} }
    LazyLoader { active: Niri.overviewOpen; OverviewSearch {} }
    // surfaces most sessions rarely open are made on first use and dropped after:
    // 56 MB of an idle desktop (tests: perf-*); the Quick panel, overview search,
    // Backup, Lens, file actions, a pinned shot and desktop icons too (Dec 2026)
    LazyLoader { active: Niri.overviewOpen; OverviewStats {} }
    LazyLoader { active: ScreenSaver.active; Cover {} }
    ChargeFx {}
    StartHints {}
    LazyLoader { active: FileActions.files.length > 0; FileActionsCard {} }
    Sidebar { id: sidebarWin }
    Launcher { id: launcherWin }
    Popups {}
    LazyLoader { active: Ui.backup; BackupPanel {} }
    LazyLoader { active: Screenshots.pinned && Screenshots.pinnedPath !== ""; PinCapture {} }
    Osd {}
    Dim {}
    PolkitDialog {}
    LazyLoader { active: Lens.phase === "reading" || Lens.phase === "ready" || Lens.phase === "failed"; LensPanel {} }
    LazyLoader { active: Ruler.phase !== "idle"; RulerPanel {} }    Ring {}
    Switcher {}                     // always made: it opens itself on Ui.switcherRequested
    // The surfaces below that say `source:` are the shell's apps and other
    // rarely opened panels: read and compiled when first opened, not at sign-in
    // (measured: 527 -> 512 MB idle). A mistake in one therefore shows when it
    // is opened, not at load - dev/shell-parts/apps.sh opens every one of them.
    LazyLoader { active: (Ui.layoutSwitcher) && source !== ""; source: (Ui.layoutSwitcher) ? "Modules/LayoutSwitcher/LayoutSwitcher.qml" : "" }
    LazyLoader { active: (Ui.windowLayouts) && source !== ""; source: (Ui.windowLayouts) ? "Modules/WindowLayouts/WindowLayouts.qml" : "" }
    Keyboard {}
    OskButton {}
    LazyLoader { active: (Ui.windowMenu) && source !== ""; source: (Ui.windowMenu) ? "Modules/WindowMenu/WindowMenu.qml" : "" }
    HotCorners {}
    LazyLoader { active: (Ui.processes) && source !== ""; source: (Ui.processes) ? "Modules/Processes/Processes.qml" : "" }
    LazyLoader { active: (Ui.logs) && source !== ""; source: (Ui.logs) ? "Modules/Logs/LogsPanel.qml" : "" }
    LazyLoader { active: Captions.on; CaptionBar {} }
    LazyLoader { active: (Ui.magnifier) && source !== ""; source: (Ui.magnifier) ? "Modules/Magnifier/Magnifier.qml" : "" }
    LazyLoader { active: Ui.annotate; Annotate {} }
    LazyLoader { id: whiteboardLoader; active: Ui.whiteboard; Whiteboard {} }
    LazyLoader { active: Ui.settingsOpen; SettingsWindow {} }
    LazyLoader { active: Settings.data.assistiveTouch; AssistiveTouch {} }
    FlashAlert {}
    PairDialog {}
    LazyLoader { active: Displays.pending; DisplayConfirm {} }
    LazyLoader { active: Ui.tour || (Settings.loaded && Settings.data.tourEnabled && !Settings.data.tourSeen && !Quickshell.env("SHANI_NO_TOUR")); Tour {} }
    LazyLoader { active: (Qr.shown) && source !== ""; source: (Qr.shown) ? "Modules/QrView/QrView.qml" : "" }
    LazyLoader { active: (Calculator.shown) && source !== ""; source: (Calculator.shown) ? "Modules/Calculator/Calculator.qml" : "" }
    LazyLoader { active: (Ui.calendar) && source !== ""; source: (Ui.calendar) ? "Modules/Calendar/CalendarPanel.qml" : "" }
    LazyLoader { active: (Viewer.shown) && source !== ""; source: (Viewer.shown) ? "Modules/Viewer/Viewer.qml" : "" }
    LazyLoader { active: (PdfViewer.shown) && source !== ""; source: (PdfViewer.shown) ? "Modules/PdfReader/PdfReader.qml" : "" }
    LazyLoader { active: (Camera.open) && source !== ""; source: (Camera.open) ? "Modules/Camera/CameraPanel.qml" : "" }
    LazyLoader { active: (Ui.maps) && source !== ""; source: (Ui.maps) ? "Modules/Maps/MapsPanel.qml" : "" }
    LazyLoader { active: (Ui.fonts) && source !== ""; source: (Ui.fonts) ? "Modules/Fonts/FontsPanel.qml" : "" }
    LazyLoader { active: (Ui.voiceRecorder) && source !== ""; source: (Ui.voiceRecorder) ? "Modules/VoiceRecorder/VoiceRecorderPanel.qml" : "" }
    LazyLoader { active: (Ui.downloads) && source !== ""; source: (Ui.downloads) ? "Modules/Downloads/DownloadsWindow.qml" : "" }
    LazyLoader { active: (Ui.paint) && source !== ""; source: (Ui.paint) ? "Modules/Paint/PaintWindow.qml" : "" }
    LazyLoader { active: (Ui.help) && source !== ""; source: (Ui.help) ? "Modules/Help/HelpWindow.qml" : "" }
    LazyLoader { active: (Ui.notes) && source !== ""; source: (Ui.notes) ? "Modules/Notes/NotesPanel.qml" : "" }
    LazyLoader { active: (Ui.feeds) && source !== ""; source: (Ui.feeds) ? "Modules/Feeds/FeedsWindow.qml" : "" }
    LazyLoader { active: (Ui.mail) && source !== ""; source: (Ui.mail) ? "Modules/Mail/MailWindow.qml" : "" }
    LazyLoader { active: (Ui.servicesApp) && source !== ""; source: (Ui.servicesApp) ? "Modules/Services/ServicesWindow.qml" : "" }
    LazyLoader { active: (Ui.calls) && source !== ""; source: (Ui.calls) ? "Modules/Calls/CallsWindow.qml" : "" }
    // the shell's own incoming-call card; the phone service no longer posts one
    LazyLoader { active: (!!(Link.incoming && Link.incoming.id)) && source !== ""; source: (!!(Link.incoming && Link.incoming.id)) ? "Modules/Calls/IncomingCall.qml" : "" }
    LazyLoader { active: (Ui.messages) && source !== ""; source: (Ui.messages) ? "Modules/Messages/MessagesWindow.qml" : "" }
    LazyLoader { active: (Ui.devices) && source !== ""; source: (Ui.devices) ? "Modules/Devices/DevicesWindow.qml" : "" }
    LazyLoader { active: (Ui.textEditor) && source !== ""; source: (Ui.textEditor) ? "Modules/TextEditor/TextEditorPanel.qml" : "" }
    LazyLoader { active: (PlayQueue.shown) && source !== ""; source: (PlayQueue.shown) ? "Modules/MediaPlayer/MediaPlayerWindow.qml" : "" }
    LazyLoader { active: (Ui.clocks) && source !== ""; source: (Ui.clocks) ? "Modules/Clocks/ClocksWindow.qml" : "" }
    LazyLoader { active: (Ui.authenticator) && source !== ""; source: (Ui.authenticator) ? "Modules/Authenticator/AuthenticatorWindow.qml" : "" }
    LazyLoader { active: (Ui.passwords) && source !== ""; source: (Ui.passwords) ? "Modules/Passwords/PasswordsWindow.qml" : "" }
    LazyLoader { active: (Ui.software) && source !== ""; source: (Ui.software) ? "Modules/Software/SoftwareWindow.qml" : "" }
    LazyLoader { active: (Ui.containers) && source !== ""; source: (Ui.containers) ? "Modules/Containers/ContainersWindow.qml" : "" }
    LazyLoader { active: (Calibrate.kind !== "") && source !== ""; source: (Calibrate.kind !== "") ? "Modules/Calibrate/CalibrateOverlay.qml" : "" }
    LazyLoader { active: (Ui.nearby) && source !== ""; source: (Ui.nearby) ? "Modules/Nearby/NearbyWindow.qml" : "" }
    LazyLoader { active: (Ui.converter) && source !== ""; source: (Ui.converter) ? "Modules/Converter/ConverterWindow.qml" : "" }
    LazyLoader { active: (Ui.tasks) && source !== ""; source: (Ui.tasks) ? "Modules/Tasks/TasksWindow.qml" : "" }
    LazyLoader { active: (Ui.contacts) && source !== ""; source: (Ui.contacts) ? "Modules/Contacts/ContactsWindow.qml" : "" }
    LazyLoader { active: (Ui.health) && source !== ""; source: (Ui.health) ? "Modules/Health/HealthWindow.qml" : "" }
    LazyLoader { active: (Ui.backgroundServices) && source !== ""; source: (Ui.backgroundServices) ? "Modules/Background/BackgroundServices.qml" : "" }
    LazyLoader { active: (QuickLook.shown) && source !== ""; source: (QuickLook.shown) ? "Modules/QuickLook/QuickLookSheet.qml" : "" }
    LazyLoader { active: (WritingTools.shown) && source !== ""; source: (WritingTools.shown) ? "Modules/WritingTools/WritingToolsSheet.qml" : "" }
    LazyLoader { active: (Ui.photos) && source !== ""; source: (Ui.photos) ? "Modules/Photos/PhotosWindow.qml" : "" }
    LazyLoader { active: (Ui.translate) && source !== ""; source: (Ui.translate) ? "Modules/Translate/TranslateWindow.qml" : "" }
    LazyLoader { active: (Ui.weather) && source !== ""; source: (Ui.weather) ? "Modules/Weather/WeatherWindow.qml" : "" }
    LazyLoader { active: (Archive.shown) && source !== ""; source: (Archive.shown) ? "Modules/Archives/ArchivesWindow.qml" : "" }
    LazyLoader { active: (Ui.scanner) && source !== ""; source: (Ui.scanner) ? "Modules/Scanner/ScannerPanel.qml" : "" }
    LazyLoader { active: (Ui.kundali) && source !== ""; source: (Ui.kundali) ? "Modules/Kundali/KundaliPanel.qml" : "" }
    LazyLoader { active: (Ui.models) && source !== ""; source: (Ui.models) ? "Modules/Models/ModelsWindow.qml" : "" }
    LazyLoader { active: (Ui.studio) && source !== ""; source: (Ui.studio) ? "Modules/Studio/StudioWindow.qml" : "" }
    LazyLoader { active: (Ui.dictionary) && source !== ""; source: (Ui.dictionary) ? "Modules/Dictionary.qml" : "" }
    LazyLoader { active: (Ui.podcasts) && source !== ""; source: (Ui.podcasts) ? "Modules/MediaPlayer/PodcastWindow.qml" : "" }
    LazyLoader { active: (Ui.teleprompter) && source !== ""; source: (Ui.teleprompter) ? "Modules/Teleprompter.qml" : "" }
    LazyLoader { active: (Ui.netTools) && source !== ""; source: (Ui.netTools) ? "Modules/NetTools.qml" : "" }
    LazyLoader { active: (Ui.databaseBrowser) && source !== ""; source: (Ui.databaseBrowser) ? "Modules/DatabaseBrowser.qml" : "" }
    LazyLoader { active: (Ui.pasteHistory) && source !== ""; source: (Ui.pasteHistory) ? "Modules/PasteHistoryWindow.qml" : "" }
    LazyLoader { active: (Ui.pdfSigner) && source !== ""; source: (Ui.pdfSigner) ? "Modules/PdfSigner/PdfSignerPanel.qml" : "" }
    LazyLoader { active: (Ui.diskUsage) && source !== ""; source: (Ui.diskUsage) ? "Modules/DiskUsage/DiskUsagePanel.qml" : "" }
    LazyLoader { active: (Ui.disks) && source !== ""; source: (Ui.disks) ? "Modules/Disks/DisksWindow.qml" : "" }
    // Files, once opened, is kept: made again at every open, its window took the
    // GUI thread while its first answers (places, stars, the folder) waited
    LazyLoader { active: (Ui.files || filesKeep.made) && source !== ""; source: (Ui.files || filesKeep.made) ? "Modules/Files/FilesPanel.qml" : "" }
    QtObject { id: filesKeep; property bool made: false }
    Connections { target: Ui; function onFilesChanged() { if (Ui.files) filesKeep.made = true; } }
    LazyLoader { active: (Ui.terminalApp) && source !== ""; source: (Ui.terminalApp) ? "Modules/Terminal/TerminalAppWindow.qml" : "" }
    LazyLoader { active: (FilePicker.shown) && source !== ""; source: (FilePicker.shown) ? "Modules/FilePicker/FilePickerPanel.qml" : "" }
    LazyLoader { active: (Ui.videoTrimmer) && source !== ""; source: (Ui.videoTrimmer) ? "Modules/VideoTrimmer/VideoTrimmerPanel.qml" : "" }
    LazyLoader { active: (Ui.characters) && source !== ""; source: (Ui.characters) ? "Modules/Characters/CharactersPanel.qml" : "" }
    LazyLoader { active: (Ui.irc) && source !== ""; source: (Ui.irc) ? "Modules/Irc/IrcWindow.qml" : "" }
    LazyLoader { active: (Settings.data.leftRail) && source !== ""; source: (Settings.data.leftRail) ? "Modules/LeftRail/LeftRail.qml" : "" }
    LazyLoader { active: (Ui.cloudSync) && source !== ""; source: (Ui.cloudSync) ? "Modules/Cloud/CloudPanel.qml" : "" }
    ModemDialog {}
    LazyLoader { active: (Share.file !== "") && source !== ""; source: (Share.file !== "") ? "Modules/Share/ShareSheet.qml" : "" }
    LazyLoader { active: (TvCast.file !== "") && source !== ""; source: (TvCast.file !== "") ? "Modules/TvCast/TvPicker.qml" : "" }
    LockScreen { id: lockScreen }
    ChronoaSurface { id: chronoa }
    // the screen being worked on: the control centre opens there
    Binding { target: Ui; property: "screen"; value: Quickshell.screens.find(s => s.name === Niri.focusedOutput) || Quickshell.screens[0] }
    // the file chooser, for the widgets in Common that ask for a file
    // Super+Alt+S toggles the screen reader in the running session too: setup
    // and the greeter already had it, but once the shell loaded there was no
    // way back for someone who cannot see the Settings button.
    Shortcut {
        sequences: ["Meta+Alt+S"]
        context: Qt.WindowShortcut
        onActivated: Settings.data.screenReader = !Settings.data.screenReader
    }

    Component.onCompleted: { Ui.filePicker = FilePicker; Ui.minimiser = () => { if (Niri.focusedWindow) Niri.minimise(Niri.focusedWindow.id); }; }

    // closeApps() (the IPC's closeAll, a script's "empty desktop"): the apps
    // shown by their services, not by a Ui flag, close with the others
    // "raise" from a media client (the bar's now playing, playerctl): the player's window forward
    Connections {
        target: PlayQueue
        function onRaiseRequested() { Niri.raiseApp("dev.shani.MediaPlayer"); }
    }
    Connections {
        target: Ui
        function onCloseWhiteboardRequested() { if (whiteboardLoader.item) whiteboardLoader.item.requestClose(); }
        function onClosedApps() {
            if (Calculator.shown) Calculator.close();
            if (Viewer.shown) Viewer.close();
            if (PdfViewer.shown) PdfViewer.close();
            if (Camera.open) Camera.closeCamera();
            if (PlayQueue.shown) PlayQueue.close();
            if (Archive.shown) Archive.close();
        }
    }

    // Services that hold no surface still have to be instantiated to run.
    readonly property var _services: [BootInfo, SshKeys, KernelModules, SecurityInfo, SysServices, Link, Devices, Lines, PhoneTools, AndroidTools, Idle, InputPlumber, Ups, Polkit, NightLight, AutoRotate, Appearance, Firewall, Feeds, Mail, Irc, Tablet, Privacy, Updates, Drives, Disks, Displays, Osk, Ime, Focus, ScreenTime, Shelf, Phone, Dictation, FocusTimer, QuickNotes, Weather, Screenshots, GameMode, Backup, Access, Smart, Cast, BtAgent, InputConfig, SoundFx, Camera, Housekeeping, SystemSounds, ObexReceive, Proxy, BtSend, Gpu, Printing, Thunderbolt, Agenda, Calculator, Modem, DynamicLock, Share, Automations, Reopen, Sessions, LockKeys, Mirror, LauncherEntries, AppFilter, Scratchpads, Launch, WallpaperSync, FileActions, AmbientLight, WindowRules, WindowLook, Terminal, TerminalApp, TextMate, Keyring, WindowPreview, SmartReplies, WorldClock, Characters, Viewer, PdfViewer, Location, WebApps, ScreenSaver, KbdBacklight, Hooks, Plugged, GamepadNav, InputKinds, TabletMode, WhatsNew, VoiceRecorder, Downloads, PdfSigner, DiskUsage, WallpaperStyle, VideoTrimmer, Models, AIProviders, Studio, KundaliProfiles, Crashes]

    // The test-only CalDAV hook reads a password from a file: keeping it out of
    // an IPC argument keeps it out of `ps`. Declared at root, not in IpcHandler;
    // reload() is needed when a second test reuses the path with a new password.
    FileView {
        id: accountPwFile
        blockLoading: true
        printErrors: false
        property var pending: null
        onLoaded: {
            if (!pending) return;
            const a = pending; pending = null;
            Agenda.addAccount(a.name, a.url, a.user, String(text()).replace(/\r?\n$/, ""));
        }
        onLoadFailed: {
            if (!pending) return;
            const a = pending; pending = null;
            Agenda.addAccount(a.name, a.url, a.user, "");   // fail with the server's own error
        }
    }

    IpcHandler {
        target: "shani"

        // surfaces
        function toggleLauncher() { Ui.toggleLauncher(); }
        function openLauncher() { if (!Ui.launcher) Ui.toggleLauncher(); }
        function closeLauncher() { Ui.closeAll(); }
        function launcher(query: string) { Ui.closeAll(); Ui.toggleLauncher(query); }
        function toggleControlCenter() { Ui.toggleControlCenter(); }
        function controlCenter(section: string) { Ui.closeAll(); Ui.toggleControlCenter(section); }
        function toggleNotifications() { Ui.toggleControlCenter("notifications"); }
        function closeAll() { Ui.closeAll(); Ui.closeApps(); Ui.settingsOpen = false; }
        // back to a resting desktop: closeAll() closes the panels Ui owns; the
        // overlays below live in their services, and a script photographing one
        // surface after another must not stack them (a render of Settings once
        // carried the ruler banner, the Lens, live captions and old notification
        // cards, all of them opened sections earlier)
        function dismissAll() {
            Ui.closeAll();
            Ui.settingsOpen = false;
            Ui.tour = false;
            Ui.modemDialog = "";
            Lens.close();
            Ruler.close();
            Qr.close();
            Calculator.close();
            Viewer.close();
            PdfViewer.close();
            PdfSigner.close();
            DiskUsage.close();
            FilePicker.cancel();
            VideoTrimmer.close();
            Share.close();
            TvCast.close();
            WallpaperStyle.close();
            Chronoa.open = false;
            // these two are windows of their own, not of Ui, and were the pair
            // dismissAll left up: a render of the wallpaper style came out as a
            // photograph of Quick Look, which was open underneath it
            QuickLook.close();
            WritingTools.close();
            if (Captions.on) Captions.start(Captions.source);   // toggles it off
            Notifs.clearAll();
        }

        // Chronoa
        function openChronoa() { Chronoa.open = true; }
        function closeChronoa() { Chronoa.open = false; }
        function toggleChronoa() { Chronoa.open = !Chronoa.open; }
        function ask(text: string) { Chronoa.ask(text); }
        // Quick Look: a file seen without opening its app (Space in Files)
        function quickLook(path: string) { QuickLook.open(path, []); }
        function quickLookClose() { QuickLook.close(); }
        // writing tools on the selected text (Mod+Shift+W); Chronoa's Agent.Write
        function writingTools() { Ui.closeAll(); WritingTools.open(); }
        function writingToolsChoose(i: string) { WritingTools.choose(Number(i)); }
        function writingToolsTranslate(lang: string) { WritingTools.translate(lang); }
        function writingToolsReplace() { WritingTools.replace(); }
        function writingToolsClose() { WritingTools.close(); }
        function quickLookStep(d: string) { QuickLook.step(Number(d)); }
        // a terminal's output (foot: Ctrl+Shift+A = the last command's, Ctrl+Shift+E = the
        // selection): the panel opens with the question and the end of the text
        function chronoaExplain(text: string) {
            const t = text.replace(/\x1b\[[0-9;?]*[ -\/]*[@-~]/g, "").trim();
            if (!t)
                return;
            Chronoa.open = true;
            Chronoa.ask(Tr.t("What does this terminal output mean? If something went wrong, what should I do?") + "\n\n```\n" + (t.length > 6000 ? "…" + t.slice(-6000) : t) + "\n```");
        }
        // Chronoa surfaces (wiring only, ask-fallback): see Services/Chronoa.openEditor/openDiff
        function openEditor(path: string) { Chronoa.openEditor(path); }
        function openDiff() { Chronoa.openDiff(); }
        function approve(decision: string) {
            if (Chronoa.approval)
                Chronoa.approve(Chronoa.approval.id, decision);
            else
                chronoa.approveLast(decision);
        }
        function action(name: string) { Chronoa.action(name); }

        // session
        function lock() { Lock.lock(); }
        function themeReload() { Matugen.reload(); }
        // WallpaperStyle (Settings > Personalisation): theme extraction + application over Matugen
        function themeFromImage(path: string) { Ui.closeAll(); WallpaperStyle.open(path || ""); }
        function wallpaperStyleOpen(path: string) { Ui.closeAll(); WallpaperStyle.open(path || ""); }
        function wallpaperStyleClose() { WallpaperStyle.close(); }
        function wallpaperStyleExtract() { WallpaperStyle.extract(); }
        function wallpaperStyleApply() { WallpaperStyle.apply(); }
        function wallpaperStyleSaveTheme(name: string) { WallpaperStyle.saveTheme(name); }
        function volumeUp() { Audio.stepKey(true); }
        function volumeDown() { Audio.stepKey(false); }
        function volumeMute() { Audio.toggleMute(); }
        function micMute() { Audio.toggleMic(); }
        function brightnessUp() { Brightness.step(0.05); }
        function audioRepair() { Audio.repair(); }
        function kbdBacklightUp() { KbdBacklight.step(1); }
        function kbdBacklightDown() { KbdBacklight.step(-1); }
        function kbdBacklightToggle() { KbdBacklight.toggle(); }
        function touchpad() { Settings.data.touchpadOff = !Settings.data.touchpadOff; }
        function airplane() { Net.setAirplane(!Net.airplane); }
        function brightnessDown() { Brightness.step(-0.05); }
        function dnd() { Notifs.setDnd(!Notifs.dnd); }
        function caffeine() { Idle.setCaffeine(!Idle.caffeine); }
        function record() { Recorder.toggle(); }
        function recordingToGif(path: string) { Recorder.toGif(path); }
        function recordingShrink(path: string) { Recorder.shrink(path); }
        function ring() { Ui.toggleRing(); }
        function layoutSwitcher() { Ui.toggleLayoutSwitcher(); }
        // every setting a layout owns, as JSON: switching there and back must give it back exactly (dev/shell-parts/layouts.sh)
        function layoutSnapshot(): string {
            const o = {};
            for (const k of Docking.keys) { const v = Settings.data[k]; o[k] = v && typeof v === "object" && v.length !== undefined ? Array.from(v) : v; }
            return JSON.stringify(o);
        }
        function layoutUse(id: string) { Ui.closeAll(); Ui.layoutAsked = id; Ui.layoutSwitcher = true; }
        function switcher() { Ui.switcherRequested(false); }
        function switcherBack() { Ui.switcherRequested(true); }
        function inputMethod() { Ime.toggle(); }
        function osk() { Osk.toggle(); }
        function dictate() { Dictation.toggle(); }
        function timer(minutes: int) { minutes > 0 ? FocusTimer.start(minutes) : FocusTimer.stop(); }
        // one of the shell's app windows, forward (`shani app` asks after opening it)
        function appRaise(id: string) { Niri.raiseApp(id); }
        // opening, not toggling: what a desktop entry (`shani app …`) and a dock pin ask for
        function processesOpen() { Ui.closeAll(); Ui.processes = true; }
        function logsOpen() { Ui.closeAll(); Ui.logs = true; }
        function fontsOpen() { Ui.closeAll(); Ui.fontFile = ""; Ui.fonts = true; }
        // a font file (font-viewer parity): see it in its own type, then install it
        function fontsOpenFile(path: string) { Ui.closeAll(); Ui.fontFile = path.replace(/^file:\/\//, ""); Ui.fonts = true; }
        function charactersOpen() { Ui.closeAll(); Ui.characters = true; }
        function processes() { const was = Ui.processes; Ui.closeAll(); Ui.processes = !was; }
        function toggleLogs() { const was = Ui.logs; Ui.closeAll(); Ui.logs = !was; }
        // the Player panel is Media Player's "Other apps" page now (MPRIS: any app's player)
        function togglePlayer() {
            const was = PlayQueue.shown && PlayQueue.page === "apps";
            if (was) { PlayQueue.shown = false; return; }
            Ui.closeAll(); PlayQueue.page = "apps"; PlayQueue.shown = true;
        }
        function toggleFonts() { const was = Ui.fonts; Ui.closeAll(); Ui.fonts = !was; }
        function toggleCharacters() { const was = Ui.characters; Ui.closeAll(); Ui.characters = !was; }
        // Downloads: open it, add a link (audio "true": the sound only), and control one by id
        // a torrent played while it downloads: a magnet link or a .torrent file
        function torrentStream(source: string) { PlayQueue.openLink(source); }
        function torrentStop() { TorrentStream.stop(); }
        function torrentKeep(on: bool) { TorrentStream.setKeep(on); }
        function mediaOpenLink(url: string) { PlayQueue.openLink(url); }
        // Paint: a new picture or a file; drawing, editing and saving through its commands
        function paintNewIpc() { Paint.newPicture(1280, 800); }
        function paintNew(w: int, h: int) { Paint.newPicture(w, h); }
        function paintOpen(path: string) { Paint.open(path); }
        function paintClose() { Ui.paint = false; }
        // points as "x:y/x:y/..." (qs ipc splits an argument at its commas, so not JSON)
        function paintStroke(tool: string, points: string, colour: string, size: int) {
            Paint.strokeRequested(tool, points.split("/").map(p => ({ x: Number(p.split(":")[0]), y: Number(p.split(":")[1]) })), colour, size);
        }
        function paintFill(x: int, y: int, colour: string) { Paint.fillRequested(x, y, colour); }
        function paintText(x: int, y: int, text: string, colour: string, size: int) { Paint.textRequested(x, y, text, colour, size); }
        function paintCrop(x: int, y: int, w: int, h: int) { Paint.cropRequested(x, y, w, h); }
        function paintRotate(quarterTurns: int) { Paint.rotateRequested(quarterTurns); }
        function paintFlip(horizontal: bool) { Paint.flipRequested(horizontal); }
        function paintResize(w: int, h: int) { Paint.resizeRequested(w, h); }
        function paintUndo() { Paint.undoRequested(); }
        function paintRedo() { Paint.redoRequested(); }
        function paintSave(path: string) { Paint.save(path); }
        // Help: the guide from docs.shani.dev, at a page (its slug) or the start
        function helpOpen() { Help.show(""); }
        function helpPage(slug: string) { Help.show(slug); }
        function helpFollow(href: string) { Help.follow(href); }
        function helpSearch(q: string) { Help.search(q); }
        function helpClose() { Ui.help = false; }
        function downloadsOpen() { Ui.closeAll(); Ui.downloads = true; }
        function downloadsClose() { Ui.downloads = false; }
        function downloadAdd(url: string, audio: string) { Downloads.add(url, { audio: audio === "true" }); }
        function downloadControl(id: string, action: string) {
            if (action === "pause") Downloads.pause(id); else if (action === "resume") Downloads.resume(id);
            else if (action === "cancel") Downloads.cancel(id); else if (action === "remove") Downloads.remove(id);
        }
        function voiceRecorderOpen() { Ui.closeAll(); Ui.voiceRecorder = true; VoiceRecorder.refresh(); }
        function voiceRecorderClose() { Ui.voiceRecorder = false; }
        function voiceRecorderToggle() { const was = Ui.voiceRecorder; Ui.closeAll(); Ui.voiceRecorder = !was; if (Ui.voiceRecorder) VoiceRecorder.refresh(); }
        function notesOpen() { Ui.closeAll(); Ui.notes = true; QuickNotes.refresh(); if (QuickNotes.syncPath) QuickNotes.syncNotes(); if (QuickNotes.current === "") { if (QuickNotes.notes.length > 0) QuickNotes.open(QuickNotes.notes[0].name, QuickNotes.notes[0].notebook); else QuickNotes.create("Untitled", ""); } }
        function notesClose() { Ui.notes = false; }
        function feedsOpen() { Ui.closeAll(); Ui.feeds = true; }
        function feedsClose() { Ui.feeds = false; }
        // the subscription list in and out, and how often it fetches: the same
        // three the reader's buttons call, for a script or a test to drive
        function feedsExport(path: string) { Feeds.exportTo(path); }
        function feedsImport(path: string) { Feeds.run("import", [path]); }
        function feedsInterval(minutes: int) { Feeds.setInterval(minutes); }
        // the tag filter and the next-unread jump are driven by the same service
        // the window uses, so a script or a check picks the same values
        function feedsSetTags(feed: string, tags: string) { Feeds.setTags(feed, tags); }
        function feedsNextUnread() { Feeds.nextUnread(); }
        function mailOpen() { Ui.closeAll(); Ui.mail = true; Mail.state(); Mail.refresh(); }
        function mailSearch(q: string) { Mail.search(q); }
        function mailClose() { Ui.mail = false; }
        // the Calls app: the dial pad and the history. `number` prefills the
        // pad and nothing is dialled until Call is pressed.
        // `number` prefills the pad. Typed on purpose: Quickshell's IPC
        // reflection skips a function whose parameter has no type, and `shani app
        // calls` passes "" - see bin/shani's APPS.
        // a number, or a tel:/callto: link (a desktop entry's %u)
        function callsOpen(number: string) {
            Ui.closeAll();
            Phone.openDial(number);
        }
        function callsClose() { Ui.calls = false; }
        function devicesOpen() { Ui.closeAll(); Ui.devices = true; }
        function devicesClose() { Ui.devices = false; }
        function callAction(id: string, action: string) { Link.callAction(id, action); }
        function servicesOpen() { Ui.closeAll(); Ui.servicesApp = true; }
        function servicesClose() { Ui.servicesApp = false; }
        function servicesUnit(name: string, action: string) { SysServices.unit(name, action); }
        function servicesCronAdd(schedule: string, command: string) { SysServices.cronAdd(schedule, command); }
        function servicesCronRemove(index: string) { SysServices.cronRemove(index); }
        // the zero-argument spellings: Quickshell's IPC reflection skips a
        // function whose parameter has no type, and a typed one cannot have a
        // default, so "open it with nothing" is its own name
        function callsAppOpen() { callsOpen(""); }
        function messagesAppOpen() { messagesOpen(""); }
        // the Messages app, on the conversation with `number` when one is given
        function messagesOpen(number: string) {
            Ui.closeAll();
            // a number, or an sms:/smsto: link (sms:+91987?body=hi -> +91987)
            Ui.messagesNumber = decodeURIComponent(String(number || "").trim().replace(/^(sms|smsto):(\/\/)?/i, "").split(/[?;]/)[0]);
            Ui.messages = true;
        }
        function messagesClose() { Ui.messages = false; }
        function mailToggle() { const was = Ui.mail; Ui.closeAll(); Ui.mail = !was; }
        function feedsToggle() { const was = Ui.feeds; Ui.closeAll(); Ui.feeds = !was; }
        function notesRefresh() { QuickNotes.refresh(); }
        function notesToggle() { const was = Ui.notes; Ui.closeAll(); Ui.notes = !was; if (Ui.notes) { QuickNotes.refresh(); if (QuickNotes.current === "") { if (QuickNotes.notes.length > 0) QuickNotes.open(QuickNotes.notes[0].name, QuickNotes.notes[0].notebook); else QuickNotes.create("Untitled", ""); } } }
        function textEditorClose() { Ui.textEditor = false; }
        function textEditorToggle() { const was = Ui.textEditor; Ui.closeAll(); Ui.textEditor = !was; }
        function tasksOpen() { Ui.closeAll(); Ui.tasks = true; Tasks.refresh(); }
        function tasksAdd(summary: string, due: string) { Tasks.add(summary, parseFloat(due) || 0); }
        function photosOpen() { Ui.closeAll(); Ui.photos = true; }
        function translateOpen() { Ui.closeAll(); Ui.translate = true; }
        // the newer apps: each opens its window, and each can be closed again
        function contactsOpen() { Ui.closeAll(); Ui.contacts = true; }
        function contactsClose() { Ui.contacts = false; }
        function contactsToggle() { const was = Ui.contacts; Ui.closeAll(); Ui.contacts = !was; }
        function healthOpen() { Ui.closeAll(); Ui.health = true; }
        function healthClose() { Ui.health = false; }
        function modelsOpen() { Ui.closeAll(); Ui.models = true; }
        function modelsClose() { Ui.models = false; }
        function modelsToggle() { const was = Ui.models; Ui.closeAll(); Ui.models = !was; }
        function studioOpen() { Ui.closeAll(); Ui.studio = true; }
        function studioClose() { Ui.studio = false; }
        function studioToggle() { const was = Ui.studio; Ui.closeAll(); Ui.studio = !was; }
        function dictionaryOpen() { Ui.closeAll(); Ui.dictionary = true; }
        function dictionaryClose() { Ui.dictionary = false; }
        // Scheduled tasks and the Startup manager are Settings pages now
        function scheduledOpen() { Qt.callLater(() => Ui.openSettings("automations")); }
        function scheduledClose() { if (Ui.settingsCat === "automations") Ui.settingsOpen = false; }
        function podcastsOpen() { Ui.closeAll(); Ui.podcasts = true; }
        function podcastsClose() { Ui.podcasts = false; }
        function teleprompterOpen() { Ui.closeAll(); Ui.teleprompter = true; }
        function teleprompterClose() { Ui.teleprompter = false; }
        function netToolsOpen() { Ui.closeAll(); Ui.netTools = true; }
        function netToolsClose() { Ui.netTools = false; }
        function databaseBrowserOpen() { Ui.closeAll(); Ui.databaseBrowser = true; }
        function databaseBrowserClose() { Ui.databaseBrowser = false; }
        function startupManagerOpen() { Qt.callLater(() => Ui.openSettings("apps")); }
        function startupManagerClose() { if (Ui.settingsCat === "apps") Ui.settingsOpen = false; }
        // Gateway was merged: its peers are Nearby Share's, its VPN list Settings > Network's
        function gatewayOpen() { Ui.closeAll(); Ui.nearby = true; }
        function gatewayClose() { Ui.nearby = false; }
        function pasteHistoryOpen() { Ui.closeAll(); Ui.pasteHistory = true; }
        function pasteHistoryClose() { Ui.pasteHistory = false; }
        function disksOpen() { Ui.closeAll(); Ui.disks = true; }
        function disksClose() { Ui.disks = false; }
        function disksToggle() { const was = Ui.disks; Ui.closeAll(); Ui.disks = !was; }
        function terminalAppOpen() { Ui.closeAll(); Ui.terminalApp = true; }
        function terminalAppClose() { Ui.terminalApp = false; }
        function terminalAppToggle() { const was = Ui.terminalApp; Ui.closeAll(); Ui.terminalApp = !was; }
        function windowLayoutsOpen() { Ui.closeAll(); Ui.windowLayouts = true; }
        function windowLayoutsClose() { Ui.windowLayouts = false; }
        function windowLayoutsToggle() { const was = Ui.windowLayouts; Ui.closeAll(); Ui.windowLayouts = !was; }
        function backgroundOpen() { Ui.closeAll(); Ui.backgroundServices = true; }
        function backgroundClose() { Ui.backgroundServices = false; }
        function backupOpen() { Ui.closeAll(); Ui.backup = true; }
        function backupClose() { Ui.backup = false; }
        function backupTab(tab: string) { Backup.tab = tab; }
        function backupToggle() { const was = Ui.backup; Ui.closeAll(); Ui.backup = !was; }
        function ircOpen() { Ui.closeAll(); Ui.irc = true; }
        function cloudSyncOpen() { Ui.closeAll(); Ui.cloudSync = true; }
        function cloudSyncClose() { Ui.cloudSync = false; }
        function ircClose() { Ui.irc = false; }
        // Converter: files, if any, then the window
        function converterOpen(path: string) { Ui.closeAll(); if (path) Ui.converterFiles = [path]; Ui.converter = true; }
        // Nearby (LocalSend): files to send, if any, then the window
        function nearbyOpen(path: string) { Ui.closeAll(); if (path) Nearby.pending = [path]; Ui.nearby = true; }
        function nearbyVisible(on: string) { Nearby.setVisible(on === "true"); }
        function nearbyAnswer(accept: string) { if (Nearby.offers.length) Nearby.answer(Nearby.offers[0].session, accept === "true"); }
        function nearbySendTo(alias: string) { const d = Nearby.devices.find(x => x.alias === alias); if (d) Nearby.sendTo(d.fingerprint); }
        function authenticatorOpen() { Ui.closeAll(); Ui.authenticator = true; }
        function passwordsOpen() { Ui.closeAll(); Ui.passwords = true; }
        // what a click reaches in an open app window that keys and a controller do not (JSON list)
        function navAuditAll(): string { return JSON.stringify(Ui.navAuditAll()); }
        function navAudit(app: string): string { const r = Ui.navRoots[app]; return r ? JSON.stringify(Ui.navAudit(r)) : "null"; }
        // niri's switch events (InputConfig's switch-events): tablet-on / tablet-off / lid-close / lid-open
        function switchEvent(what: string) { TabletMode.event(what); }
        // calibration: start it, and touch a target (x y in fractions - the tests have no touchscreen)
        function calibrateStart(kind: string) { Calibrate.start(kind); }
        function calibrateTouch(x: real, y: real) { Calibrate.touched(x, y); }
        function calibrateCancel() { Calibrate.cancel("cancelled"); }
        function containersOpen() { Ui.closeAll(); Ui.containers = true; }
        function softwareOpen() { Ui.closeAll(); Ui.software = true; }
        function softwareTab(tab: string) { Ui.openSoftware(tab); }
        function softwareSearch(words: string) { Ui.openSoftware("explore"); Ui.softwareQuery = words; }
        function softwareInstallRef(path: string) { Ui.closeAll(); Ui.software = true; Ui.softwareRef = path; }
        function cleanUpOpen() { Qt.callLater(() => Ui.openSettings("storage")); }
        function weatherOpen() { Ui.closeAll(); Ui.weather = true; }
        function screenTimeOpen() { Qt.callLater(() => Ui.openSettings("screentime")); }
        // the tools that are an action, not a window (their desktop entries start these)
        function screenshotTool() { Ui.closeAll(); Niri.action("screenshot"); }
        function colorPicker() { Ui.closeAll(); Quickshell.execDetached(["sh", "-c", "c=$(niri msg pick-color | sed -n 's/^Hex: //p'); [ -n \"$c\" ] && printf %s \"$c\" | wl-copy && notify-send -a 'Color picker' -i color-select \"$c\" 'Copied'"]); }
        // Clocks (Modules/Clocks): a tab - world | alarms | stopwatch | timer - or "" for the last one
        function clocksOpen(tab: string) { Ui.closeAll(); if (tab) Ui.clocksTab = tab; Ui.clocks = true; }
        function clocksClose() { Ui.clocks = false; }
        // Archives (Modules/Archives, Services/Archive): look inside, extract beside it or into a folder
        function archiveOpen(path: string) { Ui.closeAll(); Archive.open(path); }
        function archiveClose() { Archive.close(); }
        function archiveExtract(where: string) { Archive.extract(where || ""); }
        function archiveExtractOne(entry: string) { Archive.extractOne(entry); }
        function archiveUnlock(password: string) { Archive.unlock(password); }
        // paths one per line (qs ipc turns a JSON list argument into several arguments)
        function archiveCompress(paths: string, ext: string) { const p = paths.split("\n").filter(x => x); Archive.createAsk(p); Archive.create(p, ext || "zip", ""); }
        function archiveCompressWith(paths: string, ext: string, pass: string) { const p = paths.split("\n").filter(x => x); Archive.createAsk(p); Archive.create(p, ext || "zip", "", pass); }
        function archiveAppend(paths: string) { Archive.append(paths.split("\n").filter(x => x)); }
        // Media Player (Modules/MediaPlayer, Services/PlayQueue): videos and music
        // the Library: an album by its title, from its first song
        function mediaLibraryVideos() { MusicLibrary.scanVideos(); }
        function mediaPage(page: string) { if (page === "library" || page === "playing" || page === "radio" || page === "live") PlayQueue.page = page; }
        function mediaPlayAlbum(title: string) { const a = MusicLibrary.albums.find(x => x.title === title); if (a) MusicLibrary.play(a.songs, 0); }
        function mediaOpen(path: string) { Ui.closeAll(); PlayQueue.open(path); }
        function mediaClose() { PlayQueue.close(); }
        function mediaMini(on: string) { PlayQueue.miniRequested(on === "true"); }
        function mediaPlayPause() { PlayQueue.toggleRequested(); }
        function mediaSaveFrame() { PlayQueue.frameRequested(); }
        function radioShow(what: string) { PlayQueue.open(""); PlayQueue.page = "radio"; Radio.show(what); }
        function radioPlay(name: string) { Radio.play(Radio.stations.find(s => s.name === name)); }
        function radioFavourite(name: string) { Radio.toggleFavourite(Radio.stations.find(s => s.name === name)); }
        function liveTvOpen() { Ui.closeAll(); PlayQueue.open(""); PlayQueue.page = "live"; if (!LiveTv.channels.length) { if (LiveTv.source) LiveTv.load(LiveTv.source); else LiveTv.loadDefaults(); } }
        function liveTvLoad(source: string) { Ui.closeAll(); PlayQueue.open(""); PlayQueue.page = "live"; LiveTv.load(source); }
        function liveTvPlay(name: string) { LiveTv.play(LiveTv.channels.find(c => c.name === name)); }
        function liveTvGroup(group: string) { LiveTv.group = group; }
        function mediaPlay() { PlayQueue.playRequested(); }
        function mediaPause() { PlayQueue.pauseRequested(); }
        function mediaSeek(seconds: string) { const v = parseFloat(seconds); if (isFinite(v)) PlayQueue.seekRequested(v); }
        function mediaNext() { PlayQueue.next(); }
        function mediaPrevious() { PlayQueue.previous(); }
        function mediaVolume(level: string) { const v = parseFloat(level); if (isFinite(v)) { PlayQueue.muted = false; PlayQueue.volume = Math.max(0, Math.min(1, v)); } }
        function mediaRate(rate: string) { const v = parseFloat(rate); if (isFinite(v) && v >= 0.25 && v <= 4) PlayQueue.rate = v; }
        // the person's own playlists (Services/PlayQueue, media-playlists.json)
        function mediaPlaylistSave(name: string) { PlayQueue.saveQueueAs(name); }
        function mediaPlaylistOpen(name: string) { PlayQueue.openPlaylist(name); }
        function mediaPlaylistAdd(name: string) { PlayQueue.addPlayingTo(name); }
        function mediaPlaylistDelete(name: string) { PlayQueue.deletePlaylist(name); }
        function scannerOpen() { Ui.closeAll(); Ui.scanner = true; }
        function scannerClose() { Ui.scanner = false; }
        function scannerToggle() { const was = Ui.scanner; Ui.closeAll(); Ui.scanner = !was; }
        // the Password Generator is Passwords and Keys' Generator tab now
        function passwordGeneratorOpen() { Ui.closeAll(); Ui.passwordsTab = "generator"; Ui.passwords = true; }
        function passwordGeneratorClose() { Ui.passwords = false; }
        function passwordGeneratorToggle() { const was = Ui.passwords; Ui.closeAll(); if (!was) { Ui.passwordsTab = "generator"; Ui.passwords = true; } }
        function kundaliOpen() { Ui.closeAll(); Ui.kundali = true; }
        // a birth chart at once: date YYYY-MM-DD, time HH:MM, latitude, longitude,
        // the place's zone (Area/City; "" = this computer's) and its name
        function kundaliChart(date: string, time: string, lat: string, lon: string, zone: string, name: string) {
            Ui.closeAll();
            Ui.kundaliBirth = { date: date, time: time, lat: Number(lat), lon: Number(lon), zone: zone, name: name };
            Ui.kundali = true;
        }
        // save a birth (it gets the notices about the days ahead, unless off)
        function kundaliSave(date: string, time: string, lat: string, lon: string, zone: string, name: string) {
            KundaliProfiles.save({ date: date, time: time, lat: Number(lat), lon: Number(lon), zone: zone, place: name, name: name });
        }
        // the panchang of a day at a place (the same hand-over, as a day)
        function kundaliPanchang(date: string, lat: string, lon: string, zone: string, name: string) {
            Ui.closeAll();
            Ui.kundaliBirth = { mode: "panchang", date: date, time: "12:00", lat: Number(lat), lon: Number(lon), zone: zone, name: name };
            Ui.kundali = true;
        }
        function kundaliClose() { Ui.kundali = false; }
        function kundaliToggle() { const was = Ui.kundali; Ui.closeAll(); Ui.kundali = !was; }
        function voiceRecorderRecord() { VoiceRecorder.start(); }
        function voiceRecorderPause() { VoiceRecorder.togglePause(); }
        function voiceRecorderStop() { VoiceRecorder.stop(); }
        function voiceRecorderPlay(path: string) { VoiceRecorder.play(path); }
        // Signed: sign / fill a PDF (arg or a folder's last PDF)
        function pdfSignerOpen(path: string) { PdfSigner.open(path); }
        function pdfSignerClose() { PdfSigner.close(); }
        function pdfSignerToggle(path: string) { PdfSigner.toggle(path); }
        function pdfSignerSave() { PdfSigner.save(); }
        function pdfSignerSignature(path: string) { PdfSigner.setSignature(path); }
        function pdfSignerPosition(x: string, y: string) { PdfSigner.setPosition(x, y); }
        function pdfSignerScale(scale: string) { PdfSigner.setScale(scale); }
        function pdfSignerText(text: string) { PdfSigner.setFillText(text); }
        function pdfSignerTextPosition(x: string, y: string) { PdfSigner.setTextPosition(x, y); }
        // DiskUsage: disk treemap (default home), walk in, mark, trash
        function diskUsageOpen(path: string) { DiskUsage.open(path); }
        function diskUsageClose() { DiskUsage.close(); }
        function diskUsageToggle() { DiskUsage.toggle(); }
        function diskUsageScan(path: string) { if (path) DiskUsage.scan(path); else DiskUsage.refresh(); }
        function diskUsageEnter(path: string) { DiskUsage.enter(path); }
        function diskUsageBack() { DiskUsage.back(); }
        function diskUsageMark(path: string) { DiskUsage.toggleMark(path); }
        function diskUsageClearMarks() { DiskUsage.clearMarks(); }
        function diskUsageTrashMarked() { DiskUsage.trashMarked(); }
        function diskUsageView(view: string) { DiskUsage.setView(view); }
        function diskUsageMarkExtras() { DiskUsage.markAllExtras(); }
        // Files: the file manager
        function filesOpen(path: string) { Files.show(path); }
        // Tidy and name (Files): sort a folder by kind, undo it; a name from Chronoa
        function filesTidy(path: string) { Files.show(path); Tidy.plan(path); }
        function filesTidyApply() { Tidy.apply(); }
        function filesTidyUndo() { Tidy.undo(); }
        function filesSuggestName(path: string) { Tidy.suggestName(path); }
        function filesHome() { Files.show(""); }
        function filesClose() { Files.hide(); }
        function filesToggle(path: string) { Files.toggle(path); }
        function filesGo(path: string) { Files.open(path); }
        function filesBack() { Files.back(); }
        function filesUp() { Files.up(); }
        function filesSelect(path: string) { Files.select(path, "single"); }
        function filesTrash() { Files.trashEntries([]); }
        function filesMakeFolder(name: string) { Files.makeFolder(name); }
        function filesRename(path: string, name: string) { Files.renameEntry(path, name); }
        // the file chooser: open | save | folder
        function filePickerOpen(mode: string, path: string) { FilePicker.open({ "mode": mode || "open", "startPath": path || "" }); }
        function filePickerHome() { FilePicker.open({ "mode": "open" }); }
        function filePickerClose() { FilePicker.cancel(); }
        function filePickerGo(path: string) { FilePicker.go(path); }
        function filePickerSelect(path: string) { FilePicker.select(path, "single"); }
        function filePickerAccept() { FilePicker.accept(); }
        // the file-chooser portal (bridge/portal.py): a sandboxed app's Open / Save
        // dialog is the shell's own picker. Asked with an id; the answer is fetched
        // with portalResult(id) ("" while the person is still choosing)
        function portalPick(id: string, opts: string) { Portal.pick(id, opts); }
        function portalResult(id: string): string { return Portal.result(id); }
        function portalCancel(id: string) { Portal.cancel(id); }
        function voiceRecorderTrim(path: string, start: string, end: string) {
            const s = parseFloat(start), e = parseFloat(end);
            if (!path || !isFinite(s) || !isFinite(e))
                return;
            VoiceRecorder.openTrim(path);
            VoiceRecorder.setTrimStart(s);
            VoiceRecorder.setTrimEnd(e);
            VideoTrimmer.trimAudio(path, s, e);
        }
        // Video Trimmer: a file, or a folder's last video
        function videoTrimmerOpen(path: string) { Ui.closeAll(); VideoTrimmer.open(path); }
        function videoTrimmerClose() { VideoTrimmer.close(); }
        function videoTrimmerToggle() { const was = Ui.videoTrimmer; Ui.closeAll(); Ui.videoTrimmer = !was; if (Ui.videoTrimmer) VideoTrimmer.open(""); }
        function videoTrimmerCut() { VideoTrimmer.cut(); }
        function playerSeek(sec: string) { const p = Media.current; const v = parseFloat(sec); if (p && p.canSeek && isFinite(v)) p.position = Math.max(0, v); }
        function playerVolume(level: string) { const p = Media.current; const v = parseFloat(level); if (p && p.volumeSupported && p.canControl && isFinite(v)) p.volume = Math.max(0, Math.min(1, v)); }
        function playerShuffle() { const p = Media.current; if (p && p.shuffleSupported && p.canControl) p.shuffle = !p.shuffle; }
        function playerRepeat() {
            const p = Media.current;
            if (!p || !p.loopSupported || !p.canControl) return;
            if (p.loopState === MprisLoopState.None) p.loopState = MprisLoopState.Playlist;
            else if (p.loopState === MprisLoopState.Playlist) p.loopState = MprisLoopState.Track;
            else p.loopState = MprisLoopState.None;
        }
        function playerOpen(path: string) {
            const p = Media.current;
            if (!path) return;
            const uri = path.startsWith("file://") ? path : "file://" + encodeURI(path);
            if (p && p.openUri) p.openUri(uri);
            else Quickshell.execDetached(["xdg-open", path]);
        }
        function fontInstall(path: string) {
            if (!path) return;
            Quickshell.execDetached(["sh", "-c", 'dest="${XDG_DATA_HOME:-$HOME/.local/share}/fonts"; mkdir -p "$dest" && cp -- "$1" "$dest/" && fc-cache -f >/dev/null 2>&1', "sh", path]);
        }
        function fontCopy(family: string) { if (family) Quickshell.clipboardText = family; }
        function weather(city: string) { Settings.data.weatherLat = 0; Settings.data.weatherLon = 0; Settings.data.weatherCity = city; }
        function weatherForecast(): string { return JSON.stringify({ city: Settings.data.weatherCity, forecast: Weather.forecast, hourly: Weather.hourly, summary: Weather.summary }); }
        // Text Editor: the documents are Services/TextDocs's, so they outlive the panel.
        // A file handed over while it is open joins the tabs (nothing else is closed).
        function textEditorOpen(path: string) { Ui.closeAll(); Ui.textEditor = true; TextDocs.open(path); }
        function textEditorNew() { Ui.closeAll(); Ui.textEditor = true; TextDocs.newDoc(); }
        function textEditorSetText(text: string) { TextDocs.setText(text); TextDocs.revision++; }
        function textEditorSave(): string { return TextDocs.save() ? "ok" : "no name yet: use save-as"; }
        function textEditorSaveAs(path: string) { TextDocs.saveAs(path); }
        function textEditorCloseTab() { TextDocs.close(TextDocs.active); }
        // the tests: there is no built-in panel to unplug in a nested niri, so the
        // laptop's desk is driven through here (Services/Docking)
        function dockingTest(state: string) { Docking.forced = state; }
        function setting(key: string, value: string) { Settings.data[key] = value === "true" ? true : value === "false" ? false : value; }
        function snoozeLatest(minutes: int) { if (Notifs.list.length) Notifs.snooze(Notifs.list[0], minutes); }
        function summarize() { Notifs.summarize(); }
        function focus(name: string) { Settings.data.focusMode = name; }
        function hotCorner(action: string) { HotCornerActions.run(action); }
        function windowMenu() { Ui.closeAll(); Ui.windowMenu = true; }
        function windowMenuAction(id: string) { Ui.windowMenuActionRequested(id); }
        // the app's own menus in the window menu (Services/AppMenu): open one, press an item
        function windowMenuOpenApp(index: string) { Ui.windowMenuAppRequested(Number(index)); }
        function appMenuActivate(path: string) { AppMenu.activate(path); }
        // InputPlumber (Settings > Game controllers): what a controller plays as, every controller
        function inputPlumberPlaysAs(path: string, id: string) {
            const d = InputPlumber.devices.find(x => x.path === path);
            InputPlumber.setTargets(path, [id].concat(((d && d.targets) || []).filter(t => ["keyboard", "mouse", "touchpad", "touchscreen"].indexOf(t) >= 0)));
        }
        function inputPlumberManageAll(on: bool) { InputPlumber.setManageAll(on); }
        function upsRefresh() { Ups.refresh(); }
        function bootVerify() { BootInfo.verify(); }
        // the same path a tap takes (tests drive the keyboard with it)
        function oskPress(key: string) { Osk.press(key); }
        // a swipe through these letters, as a finger over the keys reports it
        function oskSwipe(keys: string) { Osk.swipe(keys); }
        function oskPage(page: string) { if (page === "emoji") Characters.loadEmoji(); Osk.page = page; }
        function oskTapMod(name: string) { if (name === "ctrl" || name === "alt") Osk.tapMod(name); }
        function oskLanguage() { Osk.nextLanguage(); }
        function oskPad(action: string) { Osk.pad(action); }
        // a TV remote's own keys (niri binds XF86HomePage, XF86Back, XF86MenuKB,
        // XF86Keyboard here): Home - the launcher, the shell's home; Back - one
        // level back in the shell, or the app's back (Alt+Left) when nothing of
        // the shell is open; Menu - the focused thing's menu; Keyboard - typing
        function remoteHome() {
            if (Lock.locked) return;
            Osk.cancelRemote(); Ui.closeAll();
            // a TV's Home is the TV home; elsewhere the launcher
            if (FormFactor.tenFoot) Ui.tvHome = true;
            else Ui.toggleLauncher("");
        }
        function tvHome(show: bool) { Ui.tvHome = show; }
        function cameraSources(video: string, audio: string) { Camera.videoSource = video; Camera.audioSource = audio; }
        function edgeSwipe(action: string) { EdgeSwipe.run(action); }
        function whiteboard(show: bool) { if (show) Ui.closeAll(); Ui.whiteboard = show; }
        function whiteboardLine(x1: int, y1: int, x2: int, y2: int) { if (whiteboardLoader.item) whiteboardLoader.item.addStroke([{ x: x1, y: y1 }, { x: (x1 + x2) / 2, y: (y1 + y2) / 2 + 20 }, { x: x2, y: y2 }]); }
        function whiteboardNewPage() { if (whiteboardLoader.item) whiteboardLoader.item.newPage(); }
        function whiteboardSave() { if (whiteboardLoader.item) whiteboardLoader.item.save(); }
        function workspaceLayout() { WorkspaceLayout.toggle(); }
        function netPortal(on: bool) { Net.portalForced = on; }
        function netOpenPortal() { Net.openPortal(); }
        function displayDeparted(name: string) { Displays.departed(name); }
        function quickPanel(show: bool) { if (show) Ui.closeAll(); Ui.quickPanel = show; }
        function remoteBack() { Ui.back(); }
        function remoteMenu() { if (!Lock.locked) GamepadNav.act("menu"); }
        function remoteKeyboard() { Osk.remote ? Osk.cancelRemote() : Osk.openRemote(); }
        function whatsNewCheck() { WhatsNew.check(); }
        // answered at once, opened on the next turn of the loop: building the
        // Settings window inside the call held the caller until it was made -
        // over 10 s on a slow machine, and the first-login gate's `qs ipc call`
        // timed out (2026-12-04 niri ISO)
        function settings() { Qt.callLater(() => Ui.openSettings("")); }
        function settingsCategory(cat: string) { Qt.callLater(() => Ui.openSettings(cat)); }
        function settingsAt(cat: string, section: string) { Qt.callLater(() => Ui.openSettings(cat, section)); }
        // Settings > Chronoa: its pages and the engine switch. Both go through
        // the same singleton the switch's click uses, so a live check drives
        // the path a person drives (no second copy of the systemctl call).
        function chronoaSettingsPage(name: string) { Ui.chronoaSettingsPage = name; Qt.callLater(() => Ui.openSettings("chronoa")); }
        function chronoaEngine(on: string) { ChronoaEngine.setEngine(on === "on" || on === "true" || on === "1"); }
        // an API key goes to the engine's own keyring through the same call a
        // person's Connect button makes (never through GSettings)
        function providerKey(id: string, key: string) { AIProviders.syncKeyToChronoa(id, key); }
        // the engine's settings page, driven through the same singleton its
        // controls call (ask first when the engine needs consent, then confirm)
        function chronoaSettingAsk(name: string, value: string) { ChronoaSettings.ask(name, value); }
        function chronoaSettingPreset(name: string) { ChronoaSettings.askPreset(name); }
        function chronoaSettingConfirm() { ChronoaSettings.confirm(); }
        // settings undo: revert one or all changed settings
        function settingsChangedKeys(): string { return JSON.stringify(Settings.changedKeys); }
        function settingsUndo(key: string) { Settings.undo(key); }
        function settingsUndoAll() { Settings.undoAll(); }
        // Files split view: two panes side by side
        function filesSplit() { Files.toggleSplit(); }
        function filesSplitPath(p: string) { Files.openInSplit(p); }
        function filesSplitCopy() { Files.copyToSplit(); }
        // copy / cut / paste, undo, the trash, Properties, batch rename, bookmarks, deep search
        function filesCopy(paths: string) { Files.toClipboard("copy", paths ? paths.split("\n") : []); }
        function filesCut(paths: string) { Files.toClipboard("cut", paths ? paths.split("\n") : []); }
        function filesPaste(dest: string) { Files.pasteHere(dest); }
        function filesCancelJob() { Files.cancelJob(); }
        function filesStar(path: string, on: bool) { Files.setStar([path], on); }
        function filesTerminal(dir: string) { Files.openTerminal(dir); }
        function filesEject(name: string) { Files.ejectDevice(Files.devices.find(d => d.name === name)); }
        function filesConnect(uri: string, user: string, password: string) { Files.connectServer(uri, user, password, ""); }
        // what a drop does (the gesture itself needs a pointer): uris one per line
        function filesDrop(dest: string, uris: string, mode: string): int { return Files.dropUrls(dest, uris.split("\n").filter(x => x), mode || "auto"); }
        function filesUndo() { Files.undo(); }
        function filesPutBack(paths: string) { Files.putBack(paths ? paths.split("\n") : []); }
        function filesEmptyTrash() { Files.emptyTrash(); }
        function filesProps(paths: string) { Files.showProps(paths ? paths.split("\n") : []); }
        function filesCompare(a: string, b: string) { Files.compare(a, b); }
        function filesCompareTake(row: int, toRight: bool) { Files.compareTake(row, toRight); }
        function filesCompareSave(right: bool) { Files.compareSave(right); }
        function filesUsb(mode: string, image: string) { Files.openUsb(mode, image); }
        // the dialog's drive is picked by clicking; these finish what a click starts
        function filesUsbBackupTo(folder: string) { const d = (Files.usb && Files.usb.drives || [])[0]; if (d) Files.usbBackup(d, folder); }
        function filesUsbPassphrase(oldPw: string, newPw: string) { const d = (Files.usb && Files.usb.drives || [])[0]; if (d) Files.usbPassphrase(d, oldPw, newPw); }
        function filesMountImage(path: string) { Files.mountImage(path); }
        function filesUnlock(password: string) { Files.unlockDevice(password); }
        function filesShare(path: string, on: bool) { Files.setShared(path, on); }
        function filesServers() { Files.loadServers(); }
        function filesAskLock(mode: string, path: string) { Files.askLock(mode, path); }
        function filesServe(path: string, upload: bool) { Files.serveFolder(path, upload); }
        function filesOpenAsAdmin(path: string, isDir: bool) { Files.openAsAdmin(path, isDir); }
        function filesConflictAnswer(rule: string) { Files.answerConflict(rule); }
        function filesJobPause() { Files.pauseJob(); }
        function filesRetryFailed() { Files.retryFailed(); }
        function filesVerify(on: bool) { Files.setVerify(on); }
        function filesChecksums(paths: string) { Files.makeChecksums(paths.split("\n")); }
        function filesCheckSums(path: string) { Files.checkChecksums(path); }
        function filesCopyTo(mode: string, paths: string, dest: string) { Files.copyTo = { mode: mode, paths: paths.split("\n") }; Files.sendTo(mode, dest); }
        function filesHistory() { Files.loadCopyHistory(); Files.historyShown = true; }
        function filesWhenDone(what: string) { Files.whenDone = what; }
        function filesRedo() { Files.redo(); }
        function filesRunScript(name: string, paths: string) { const s = Files.scripts.find(x => x.name === name); if (s) Files.runScript(s, paths.split("\n")); }
        function filesLoadScripts() { Files.loadScripts(); }
        function filesDeleteNow(paths: string) { Files.deleteNow(paths.split("\n")); }
        function filesServeStop() { Files.stopServing(); }
        function filesCloudAdd(name: string, kind: string, url: string, user: string, password: string) { Files.addCloud(name, kind, url, user, password); }
        function filesCloudOpen(name: string) { Files.openCloud(Files.clouds.find(c => c.name === name)); }
        function filesLockWith(password: string, extra: string) { if (extra === "gpg") { Files.lockAsZip = false; extra = ""; } Files.doLock(password, extra === "trash" ? true : extra); }
        function filesBatchRename(pattern: string, paths: string) { Files.batchRename(pattern, paths.split("\n")); }
        function filesBookmark(path: string, on: bool) { Files.setBookmark(path, on); }
        function filesSearchDeep(on: bool) { Files.setSearchDeep(on); }
        function filesSearch(words: string) { Files.searchText = words; }
        function filesSplitMove() { Files.moveToSplit(); }
        // the keyboard into the dock or the bar (a key binds these; Escape gives it back)
        function focusDock() { Ui.closeAll(); Ui.dockFocus = true; }
        function focusBar() { Ui.closeAll(); Ui.barFocus = true; }
        function desktopMenu() { Ui.closeAll(); Ui.desktopMenu = true; }
        function askIsland() { Ui.askIsland(); }
        function captions() { Captions.toggle(); }
        function transcribe() { Captions.transcribe(); }
        function btAnswer(ok: bool, value: string) { BtAgent.answer(ok, value); }
        // the sidebar's Bluetooth device menu: open it on one device, and make
        // the same writes its switches and name field make
        function btMenu(address: string) { Ui.btMenuFor = address; Ui.expanded = "bluetooth"; Ui.controlCenter = true; }
        function btDeviceSet(address: string, key: string, value: string) {
            const d = Bluetooth.devices.values.find(x => x.address === address);
            if (!d) return;
            if (key === "name") d.name = value;
            else if (key === "trusted" || key === "blocked" || key === "wakeAllowed") d[key] = value === "true";
        }
        function btRename(name: string) { BtAgent.setAdapterName(name); }
        // set one screen's setting: key = mode | scale | transform | x | y | vrr | off
        function display(name: string, key: string, value: string) {
            const v = key === "scale" || key === "x" || key === "y" ? parseFloat(value) : key === "vrr" || key === "off" ? value === "true" : value;
            const patch = {};
            patch[key] = v;
            Displays.apply(name, patch);
        }
        function displayKeep() { Displays.keep(); }
        function photo() { Camera.photo(); }
        function cameraOpen() { Ui.closeAll(); Camera.openCamera(); }
        function maps() { Ui.closeAll(); Ui.maps = true; }
        function mapsRefresh() { Location.refresh(); }
        function mapsSearch(query: string) { Ui.closeAll(); Ui.maps = true; Ui.mapsQuery = query; }
        function mapsPan(dxdy: string) { Ui.mapsAsked("pan", dxdy); }
        function mapsZoomBy(d: string) { Ui.mapsAsked("zoom", d); }
        function mapsDirections(profile: string) { Ui.mapsAsked("directions", profile); }
        function mapsSave() { Ui.mapsAsked("save", ""); }
        function mapsShare() { Ui.mapsAsked("share", ""); }
        function mapsGoSaved(name: string) { Ui.mapsAsked("go-saved", name); }
        function mapsFrom(place: string) { Ui.mapsAsked("from", place); }
        function cameraClose() { Camera.closeCamera(); }
        function cameraShutter() { Camera.shutter(); }
        function cameraViewfinder() { Camera.openViewfinder(); }
        function cameraRefresh() { Camera.refresh(); }
        function tour() { Ui.closeAll(); Ui.tour = true; }
        function agendaRefresh() { Agenda.refresh(); }
        // which calendars show (the Calendar's chips): a name, and "true" or "false"
        function calendarShow(name: string, on: string) { Agenda.setShown(name, on !== "false"); }
        function dynamicLockAway() { DynamicLock.away(); }
        function share(path: string) { Ui.closeAll(); Share.open(path); }
        // Play on a TV (Services/TvCast) and receiving from phones (Services/TvReceive)
        function tvPick(path: string) { Ui.closeAll(); TvCast.pick(path); }
        function tvScan() { TvCast.scan(); }
        function tvPlayOn(name: string) { const r = TvCast.renderers.find(x => x.name === name || x.id === name); if (r) TvCast.playOn(r.id); }
        function tvControl(action: string, value: string) {
            if (action === "pause") TvCast.pause(); else if (action === "resume") TvCast.resume();
            else if (action === "stop") TvCast.stop(); else if (action === "seek") TvCast.seek(Number(value));
            else if (action === "volume") TvCast.setVolume(Number(value));
        }
        function tvReceive(on: string) { TvReceive.setOn(on !== "false"); }
        function tvReceiveAllow(yes: string) { TvReceive.allow(yes !== "false"); }
        function textMessage(to: string) { Ui.closeAll(); Ui.smsTo = to; Ui.modemDialog = "sms"; }
        // the modem's network type, PUK and USSD, as Settings and the SIM card ask them
        function modemPuk(puk: string, pin: string) { Modem.unlockPuk(puk, pin); }
        function modemModes(allowed: int, preferred: int) { Modem.setModes({ allowed: allowed, preferred: preferred }); }
        function ussd(code: string) { Modem.ussdSend(code); }
        function ussdReply(text: string) { Modem.ussdReply(text); }
        function ussdCancel() { Modem.ussdCancel(); }
        // the phone: callsOpen (the pad and the history) and messagesOpen
        // (the texts) are the apps now, so these are spellings of them.
        function phoneOpen(number: string) { callsOpen(number); }
        function recentCalls() { callsOpen(""); }
        function qr(title: string, text: string) { Ui.closeAll(); Qr.show(title, text); }
        function qrClose() { Qr.close(); }
        function calculator() { const was = Calculator.shown; Ui.closeAll(); if (!was) Calculator.open(); }
        function calculatorOpen(expr: string) { Ui.closeAll(); if (expr) { Calculator.clear(); Calculator.display = expr; } Calculator.open(); }
        function calculatorPress(key: string) { Calculator.press(key); }
        function calculatorEquals() { Calculator.evaluate(); }
        function calculatorClear() { Calculator.clear(); }
        function calculatorCopy() { Calculator.copyResult(); }
        function calculatorConvert(value: string, from: string, to: string): string { const r = Calculator.convertUnit(value, from, to); return r ? r.text : ""; }
        function calculatorFinancial(op: string, a: string, b: string, c: string, d: string): string { const v = Calculator.financial(op, a, b, c, d); return v === null || v === undefined ? "" : String(v); }
        function calculatorProgramming(op: string, a: string, b: string): string { const o = String(op || "").toLowerCase(); if (o === "fromchar" || o === "charfromcode" || o === "codechar") return Calculator.codeToChar(a); if (o === "tobase") return Calculator.toBase(a, b); if (o === "frombase") { const v = Calculator.fromBase(a, b); return v === null ? "" : String(v); } if (o === "twos" || o === "twoscomplement" || o === "twos-complement") { const v = Calculator.twosComplement(a, b); return v === null ? "" : String(v); } if (o === "charcode" || o === "char" || o === "charcodeof") { const v = Calculator.charCode(a); return v === null ? "" : String(v); } const v = Calculator.programming(op, a, b); return v === null || v === undefined ? "" : String(v); }
        function calculatorRecall(idx: int) { Calculator.recallHistory(idx); }
        function calculatorMemory(op: string) { if (op === "mc") Calculator.memoryClear(); else if (op === "mr") Calculator.memoryRecall(); else if (op === "mplus") Calculator.memoryAdd(); else Calculator.memorySubtract(); }
        function calculatorHistoryClear() { Calculator.clearHistory(); }
        function notesCreateNotebook(name: string) { QuickNotes.createNotebook(name); }
        function notesRenameNotebook(oldName: string, newName: string) { QuickNotes.renameNotebook(oldName, newName); }
        function notesCreate(name: string, notebook: string) { QuickNotes.create(name, notebook); }
        function notesOpenNote(name: string, notebook: string) { QuickNotes.open(name, notebook); }
        function notesExportHtml(): string { return QuickNotes.exportHtml(); }
        function notesPrint(): string { return QuickNotes.printNote(); }
        function calendar() { const was = Ui.calendar; Ui.closeAll(); Ui.calendar = !was; }
        function calendarOpen() { Ui.closeAll(); Ui.calendar = true; }
        function calendarImport(path: string) { Ui.closeAll(); Ui.calendar = true; Agenda.importFile(path); }
        function calendarRefresh() { Agenda.refresh(); }
        function calendarSearch(query: string) { Ui.closeAll(); Ui.calendar = true; Agenda.search = query; }
        function calendarAdd(summary: string, startSec: int, endSec: int, location: string, allDay: string) { Agenda.addEvent({ summary: summary, start: startSec, end: endSec, location: location, allDay: (allDay === "true" || allDay === "1") }); }
        function calendarEdit(uid: string, summary: string, startSec: int, endSec: int, location: string, allDay: string) { Agenda.editEvent({ uid: uid, summary: summary, start: startSec, end: endSec, location: location, allDay: (allDay === "true" || allDay === "1") }); }
        function calendarDelete(uid: string) { Agenda.deleteEvent({ uid: uid }); }
        // A password in an IPC argument would show up in `ps` for any user on
        // this machine. Test hooks hand over a file path instead; the real UI
        // calls Agenda.addAccount directly, so no secret goes through IPC.
        function calendarAccountAdd(name: string, url: string, user: string, passwordFile: string) {
            accountPwFile.pending = { name: name, url: url, user: user };
            accountPwFile.path = passwordFile;
            accountPwFile.reload();
        }
        function calendarAccounts() { Agenda.loadAccounts(); }
        // image viewer (Loupe parity) + PDF reader (Papers/Evince parity)
        function openViewer(path: string) { Ui.closeAll(); Viewer.open(path); }
        function closeViewer() { Viewer.close(); }
        function viewerNext() { Viewer.next(); }
        function viewerEdit() { Viewer.startEdit(); }
        function viewerCrop(x: real, y: real, w: real, h: real) { Viewer.setCrop(x, y, w, h); }
        // points as "x y;x y" (qs ipc splits arguments at commas)
        function viewerStroke(color: string, points: string) { Viewer.penColor = color; Viewer.addStroke(points.split(";").map(p => p.trim().split(/\s+/).map(Number))); }
        function viewerSave(mode: string) { Viewer.saveEdit(mode || "copy"); }
        function viewerResize(to: string) { Viewer.resizeTo = to; }
        function viewerTool(tool: string) { Viewer.tool = tool; }
        function viewerText(x: real, y: real, words: string) { Viewer.textAt = [x, y]; Viewer.addText(words); }
        function viewerWallpaper() { Viewer.setWallpaper(); }
        function wallpaperSet(path: string) { Settings.data.wallpaper = path; }
        function viewerPrev() { Viewer.prev(); }
        function viewerGoTo(index: int) { Viewer.goToIndex(index); }
        function viewerZoomIn() { Viewer.zoomIn(); }
        function viewerZoomOut() { Viewer.zoomOut(); }
        function viewerZoomReset() { Viewer.zoomReset(); }
        function viewerZoomFit() { Viewer.zoomFit(); }
        function viewerZoomActual() { Viewer.zoomActual(); }
        function viewerZoom200() { Viewer.zoom200(); }
        function viewerRotate() { Viewer.rotate(); }
        function viewerRotateCCW() { Viewer.rotateCCW(); }
        function viewerFlipH() { Viewer.toggleFlipH(); }
        function viewerFlipV() { Viewer.toggleFlipV(); }
        function viewerSlideshow() { Viewer.toggleSlideshow(); }
        function viewerGrid() { Viewer.toggleGrid(); }
        function viewerThumbs() { Viewer.toggleThumbs(); }
        function viewerCopy() { Viewer.copyPath(); }
        function viewerOpenWith(app: string) { Viewer.openWith(app); }
        function viewerTrash() { Viewer.trash(); }
        function openPdf(path: string) { Ui.closeAll(); PdfViewer.open(path); }
        function pdfUnlock(password: string) { PdfViewer.unlockWith(password); }
        function pdfNight(on: bool) { PdfViewer.setNight(on); }
        function pdfInfo() { PdfViewer.showInfo(); }
        function pdfCopyText(): bool { return PdfViewer.copyPageText(); }
        function closePdf() { PdfViewer.close(); }
        function pdfNext() { PdfViewer.nextPage(); }
        function pdfZoom(z: real) { PdfViewer.setZoom(z); }
        function pdfPrev() { PdfViewer.prevPage(); }
        function pdfGoTo(page: int) { PdfViewer.jumpTo(page); }
        function pdfSearch(text: string) { PdfViewer.search(text); }
        // a form: show it, set a field (text, or "true"/"false" for a box), save a filled copy
        function pdfFormShow() { PdfViewer.formShown = true; }
        function pdfFormSet(name: string, value: string) { PdfViewer.setField(name, value === "true" ? true : value === "false" ? false : value); }
        function pdfFormSave() { PdfViewer.saveForm(); }
        function pdfFindNext() { PdfViewer.findNext(); }
        function pdfFindPrev() { PdfViewer.findPrev(); }
        function pdfClearSearch() { PdfViewer.clearSearch(); }
        function pdfRotate() { PdfViewer.rotate(); }
        function pdfRotateCCW() { PdfViewer.rotateCCW(); }
        function pdfFit(mode: string) { PdfViewer.setFit(mode); }
        function pdfContinuous() { PdfViewer.toggleContinuous(); }
        function pdfSidebar() { PdfViewer.toggleSidebar(); }
        function pdfPrint() { PdfViewer.printFile(); }
        function pdfOutlineGoTo(index: int) { PdfViewer.goToOutline(index); }
        // media keys: the player that is playing, else the first one
        function media(action: string) {
            const p = Media.current;
            if (!p) return;
            if (action === "play-pause") p.togglePlaying();
            else if (action === "next" && p.canGoNext) p.next();
            else if (action === "previous" && p.canGoPrevious) p.previous();
            else if (action === "stop") p.stop();
        }
        function nextPlayer() { Media.cycle(); }
        // the handwriting pad's reader, fed strokes directly (the tests have no pen)
        // a file, not the strokes: `qs ipc call` splits its arguments at commas,
        // so a JSON argument arrived as a dozen pieces and was refused
        function oskWrite(path: string) { Osk.recognizeFile(path); }
        function wallpaperSearch(q: string) { OnlineWalls.search(q); }
        function wallpaperFetch(i: int) { OnlineWalls.fetch(OnlineWalls.results[i]); }
        function renameWorkspace(idx: int, name: string) { Niri.renameWorkspaceAt(idx, name); }
        function video() { Camera.video(); }
        function displayRevert() { Displays.revert(); }
        function readAloud() { Speak.speakSelection(); }
        function speak(text: string) { Speak.speak(text); }
        function stopSpeaking() { Speak.stop(); }
        function magnifier() { Ui.closeAll(); Ui.magnifier = !Ui.magnifier; }
        function annotate() { const was = Ui.annotate; Ui.closeAll(); Ui.annotate = !was; }
        function callRecord() { CallRecorder.toggle(); }
        function cast() { Ui.closeAll(); Cast.open(); }
        function smartTouch() { Settings.data.assistiveTouch = !Settings.data.assistiveTouch; }
        function ringAt(x: int, y: int) { Ui.openRingAt(x, y); }
        function smartCopy(text: string) { Smart.suggestion = Smart.classify(text); }
        function smartRun() { if (Smart.suggestion) Smart.suggestion.run(); }
        function answerCall() { Notifs.answerCall(); }
        function minimise() { if (Niri.focusedWindow) Niri.minimise(Niri.focusedWindow.id); }
        function minimiseWindow(id: int) { Niri.minimise(id); }
        function restoreWindow(id: int) { Niri.restore(id); }
        function showDesktop() { Niri.showDesktop(); }
        function openFilesWith(app: string, file: string) { Ui.openFilesWith(app, [file]); }
        function pinWindow(id: int) { Niri.togglePinned(id); }
        // a screenshot pinned above the windows (Modules/Screenshots/PinCapture),
        // as the capture offer's Pin does; again unpins it
        function screenshotPin(path: string) { Screenshots.togglePin(path); }
        // the tests: what the next sign-in would offer, offered now
        function reopenOffer() { Reopen.offer(Reopen.saved); }
        // named sessions (Settings > Default apps > Sessions), also driven by tests
        function sessionSave(name: string): string { return Sessions.saveCurrent(name) ? "ok" : Sessions.error; }
        function sessionRestore(name: string): string { return Sessions.restore(name) ? "ok" : Sessions.error; }
        function sessionRemove(name: string): string { return Sessions.remove(name) ? "ok" : "no session called " + name; }
        function mirrorPhone(serial: string) { Mirror.mirror(serial, false); }
        function appFilterRefresh() { AppFilter.refresh(); }
        // windows by a loose name (title or app id), for scripts and a phone over SSH:
        //   qs -c shani ipc call shani windowClose steam
        function windowList(): string {
            return JSON.stringify(Niri.mru().map(w => ({ id: w.id, title: w.title, app: w.app_id, workspace: Niri.workspaceLabel(w.workspace_id),
                                                         focused: w.id === Niri.focusedWindowId, minimised: Niri.isMinimised(w) })));
        }
        function windowFocus(match: string): string { const w = Niri.findWindows(match)[0]; if (!w) return "no window matches " + match; Niri.focusWin(w); return "focused " + w.title; }
        function windowClose(match: string): string { const w = Niri.findWindows(match)[0]; if (!w) return "no window matches " + match; Niri.action("close-window", "--id", w.id); return "closed " + w.title; }
        function windowFullscreen(match: string): string { const w = Niri.findWindows(match)[0]; if (!w) return "no window matches " + match; Niri.action("focus-window", "--id", w.id); Niri.action("fullscreen-window", "--id", w.id); return "fullscreen " + w.title; }
        function windowMove(match: string, to: string): string { const w = Niri.findWindows(match)[0]; if (!w) return "no window matches " + match; Niri.moveWindowTo(w, to); return "moved " + w.title + " to " + to; }
        function swapMonitors(): string {
            const px = {};
            for (const o of Displays.outputs) px[o.name] = o.width;
            return Niri.swapMonitors(px) ? "swapped" : "needs two monitors";
        }
        // a drop-down app (Mod+` for the terminal): shown, put away, or started
        function shelfPark(path: string) { Shelf.park([path]); }
        function shelfUnpark(path: string) { Shelf.unpark(path); }
        function scratchpad(name: string) { Scratchpads.toggle(name); }
        function screenSaverPreview() { ScreenSaver.preview = true; }
        function chargingPreview() { Ui.chargingPreview = true; }
        // the tests (and scripts): the card for a file, and one of its actions
        function fileActions(path: string) { FileActions.offer([path]); }
        function fileAction(id: string) { FileActions.run(id); }
        function fileFit(maxKb: int, minKb: int, w: int, h: int) { FileActions.fit({ max: maxKb, min: minKb, w: w, h: h }); }
        function dockMenu(app: string) { Ui.dockMenu = ""; Ui.dockMenu = app; }
        // the tests: type a reply into the notification with this summary
        // the tests: press a notification's action (its identifier) as a click would
        function notificationAct(summary: string, action: string) {
            const n = Notifs.list.find(x => x.summary === summary);
            const a = n ? Array.from(n.actions).find(x => x.identifier === action) : null;
            if (a) a.invoke();
        }
        // one of the suggested replies (SmartReplies), by its place on the card
        function notificationSuggestedReply(summary: string, index: int) {
            const n = Notifs.list.find(x => x.summary === summary);
            const s = n ? SmartReplies.forId(n.id) : [];
            if (n && n.hasInlineReply && s[index]) n.sendInlineReply(s[index]);
        }
        function notificationReply(summary: string, text: string) {
            const n = Notifs.list.find(x => x.summary === summary);
            if (n && n.hasInlineReply) n.sendInlineReply(text);
        }
        function declineCall() { Notifs.declineCall(); }
        // the tests: as if this long at the screen (seconds), and today's total so far
        function wellbeingNow(streak: int, today: int) {
            const d = Object.assign({}, ScreenTime.days);
            d[ScreenTime.today] = Object.assign({}, d[ScreenTime.today] || {}, { "test": today });
            ScreenTime.days = d;
            ScreenTime.streak = streak;
            ScreenTime.wellbeing();
        }
        function playerSink(id: int, sinkName: string) {
            const node = Array.from(Audio.players || []).find(p => p.id == id);
            const sink = Array.from(Audio.sinks || []).find(s => s.name === sinkName || s.id == sinkName);
            if (node && sink && Audio.moveStream) Audio.moveStream(node, sink);
        }
        function storageScan() { if (Drives.scanStorage) Drives.scanStorage(); }
        function locationRefresh() { if (Location.refresh) Location.refresh(); }
        function closeWindow(q: string) { if (Niri.closeWindow) Niri.closeWindow(q); }
        function fullscreenWindow(q: string) { if (Niri.fullscreenWindow) Niri.fullscreenWindow(q); }
        function minimiseWindowByTitle(q: string) { if (Niri.minimiseWindowByTitle) Niri.minimiseWindowByTitle(q); }
        function focusWindowByTitle(q: string) { if (Niri.focusWindowByTitle) Niri.focusWindowByTitle(q); }
        function lens() { Ui.closeAll(); Lens.capture(); }
        function lensRegion(geometry: string) { Ui.closeAll(); Lens.capture(geometry); }
        function ruler() { Ui.closeAll(); Ruler.capture(); }

        function state(): string {
            return JSON.stringify({
                launcher: Ui.launcher,
                controlCenter: Ui.controlCenter,
                expanded: Ui.expanded,
                ring: Ui.ring,
                switcher: Ui.switcher,
                windowMenu: Ui.windowMenu, appMenus: AppMenu.menus.map(m => m.label), appMenuItems: AppMenu.menus.map(m => (m.items || []).filter(i => !i.separator).map(i => i.label + (i.shortcut ? " " + i.shortcut : "") + (i.items ? " >" : ""))), appMenuLoading: AppMenu.loading, appMenuWhy: AppMenu.why, appMenuDid: AppMenu.did, windowMenuLabels: Ui.windowMenuLabels, windowPid: Niri.focusedWindow ? (Niri.focusedWindow.pid || 0) : 0,
                processes: TopProcesses.list.length,
                logs: Ui.logs,
                timerLeft: FocusTimer.left,
                weather: Weather.summary,
                notesLoaded: QuickNotes.loaded, notesCount: QuickNotes.notes.length, notesCurrent: QuickNotes.current, notesLinks: QuickNotes.links(), notesNotebooks: QuickNotes.notebooks.join(" "), notesNotebook: QuickNotes.currentNotebook, notesExported: QuickNotes.lastExported, notesPrinted: QuickNotes.lastPrinted, notesSync: QuickNotes.syncState,
                alarms: WorldClock.alarms.length, stopwatch: WorldClock.swDisplay,
                characters: Ui.characters, characterLast: Characters.last,
                forecast: Weather.forecast, hourly: Weather.hourly,
                accent: String(Theme.accent),
                bg: String(Theme.bg),
                darkFade: Theme.darkT, darkSteps: Theme.darkSteps,
                wallpaperNow: Theme.wallpaper,
                quiet: Notifs.quiet,
                fullscreen: GameMode.fullscreen,
                clipImages: Clipboard.entries.filter(e => e.image).length, smartReplies: Notifs.list.filter(n => SmartReplies.forId(n.id).length).map(n => n.summary + ': ' + SmartReplies.forId(n.id).join(' | ')), clipFromPhone: Clipboard.entries.filter(e => !e.image && Clipboard.originOf(e.text)).map(e => Clipboard.originOf(e.text) + ": " + e.text.slice(0, 40)),
                lastScreenshot: Screenshots.last,
                snoozed: Notifs.snoozed.length,
                tilesShown: Ui.tilesShown, hiddenTiles: Settings.data.hiddenTiles,
                islandActivity: Ui.islandActivity,
                launcherSections: Ui.launcherSections,
                micVolume: Math.round(Audio.micVolume * 100),
                ambientSensor: AmbientLight.available,
                ambientEnabled: AmbientLight.enabled,
                ambientLux: Math.round(AmbientLight.lux),
                ambientTarget: Math.round(AmbientLight.targetBrightness * 100),
                appRules: Array.from(Settings.data.windowRules || []).map(r => r.app),
                worldClocks: WorldClock.clocks,
                locationAvailable: Location.available,
                locationLat: Location.lat,
                locationLon: Location.lon,
                locationAccuracy: Location.accuracy,
                locationError: Location.error,
                fontScale: Theme.fontScale,
                contrast: Theme.contrast,
                sinkName: Audio.sink ? Audio.sink.name : "",
                focus: Focus.active,
                focusScheduled: Focus.scheduled,
                nightLightRunning: NightLight.active || Focus.nightLight,
                nightLightMode: NightLight.mode,
                iconsNeedRestart: Appearance.iconsNeedRestart,
                fx: SoundFx.on, fxRunning: SoundFx.running, fxTarget: SoundFx.target, fxError: SoundFx.error,
                micNoise: SoundFx.micOn, micRunning: SoundFx.micRunning, micError: SoundFx.micError,
                sourceName: Audio.source ? Audio.source.name : "",
                nightLightCommand: NightLight.command.join(" "),
                hotCorner: HotCornerActions.last,
                overview: Niri.overviewOpen,
                screenTimeTotal: ScreenTime.todayTotal,
                screenTimeTop: ScreenTime.top.length ? ScreenTime.top[0].app : "",
                shelf: Shelf.items.length,
                powerProfile: Power.profileName,
                wallpaper: Settings.data.wallpaper,
                dark: Settings.data.darkMode,
                players: Audio.players.length, mprisPlayers: Media.players.map(p => p.identity), mprisCurrent: Media.current ? Media.current.identity : "",
                screenShared: Audio.screenShared,
                updates: Updates.summary,
                whatsNewVersion: WhatsNew.currentVersion, whatsNewShown: WhatsNew.shownVersion,
                drives: Drives.drives.length,
                outputs: Displays.outputs.length,
                displays: Displays.outputs.map(o => o.name + ":" + o.scale + "@" + o.x + "," + o.y).join(" "),
                displayPending: Displays.pending,
                mediaPlaying: Mpris.players.values.some(x => x.isPlaying),
                notifSounds: Notifs.sounds,
                trashEmptied: Housekeeping.emptied,
                systemSoundsPlayed: SystemSounds.played,
                bluetoothReceived: ObexReceive.received,
                qrShown: Qr.shown, qrImage: Qr.image,
                calculatorShown: Calculator.shown, calculatorDisplay: Calculator.display, calculatorResult: Calculator.result, calculatorPreview: Calculator.preview,
                calculatorHistory: Calculator.history.map(h => h.expr + "=" + h.value), calculatorMemory: Calculator.memory,
                calculatorBase: Calculator.base, calculatorWidth: Calculator.width, calculatorFin: Calculator.finResult, calculatorProg: Calculator.progResult, calculatorBin: Calculator.progBin, calculatorOct: Calculator.progOct, calculatorDec: Calculator.progDec, calculatorHex: Calculator.progHex, calculatorTwos: Calculator.twosResult, calculatorChar: Calculator.charResult,
                calendarShown: Ui.calendar, calendarEvents: Agenda.events.length, calendarSearch: Agenda.search,
                fontFile: Ui.fontFile, fontFileFamily: Ui.fontFileFamily, fontFileDetails: Ui.fontFileDetails, fontFileInstalled: Ui.fontFileInstalled, viewerShown: Viewer.shown, viewerLoad: Viewer.loadStatus, viewerEditing: Viewer.editing, viewerSaved: Viewer.saved, viewer: Ui.viewer, viewerFile: Viewer.file, viewerZoom: Viewer.zoom, viewerRotation: Viewer.rotation,
                viewerSlideshow: Viewer.slideshow, viewerGrid: Viewer.gridMode, viewerThumbs: Viewer.showThumbs, viewerCopied: Viewer.lastCopied,
                viewerAction: Viewer.lastAction, viewerFrames: Viewer.frames, wallpaperSetting: Settings.data.wallpaper || "", viewerTrash: Viewer.trashLast, exifOrientation: Viewer.exifOrientation,
                pdfShown: PdfViewer.shown, pdfReader: Ui.pdfReader, pdfFile: PdfViewer.file, pdfPage: PdfViewer.page, pdfZoom: PdfViewer.zoom, pdfDpi: PdfViewer.dpi, pdfLoading: PdfViewer.loading, pdfPages: PdfViewer.pageCount,
                pdfFit: PdfViewer.fitMode, pdfContinuous: PdfViewer.continuous, pdfSidebar: PdfViewer.showSidebar, pdfSearch: PdfViewer.searchText,
                pdfSearchMatches: PdfViewer.searchMatches.length, pdfOutline: PdfViewer.outline.length, pdfError: PdfViewer.error, pdfNeedsPassword: PdfViewer.needsPassword, pdfNightShown: PdfViewer.current.endsWith(".night.png"), pdfInfo: PdfViewer.info ? PdfViewer.info.map(r => r[0] + "=" + r[1]) : [], pdfPasswordError: PdfViewer.passwordError, pdfCopy: PdfViewer.pdf, pdfFormFields: PdfViewer.formFields.length, pdfFormSaved: PdfViewer.formSaved, pdfFormError: PdfViewer.formError, pdfPrint: PdfViewer.printState,
                converted: Recorder.converted, converting: Recorder.converting,
                cpuTemp: SysStats.temp,
                gpus: Gpu.gpus.length,
                agenda: Agenda.events.map(e => e.summary), calendars: Agenda.calendarNames, calendarsHidden: Agenda.hidden,
                modem: Modem.modem ? Modem.modem.state + "/" + (Modem.modem.locked || "unlocked") + "/" + Modem.modem.operator : "",
                modemCall: Modem.call ? Modem.call.state + ":" + Modem.call.number : "",
                modemDialog: Ui.modemDialog, phoneNumber: Ui.phoneNumber,
                tvPicker: TvCast.file, tvRenderers: TvCast.renderers.map(r => r.name), tvScanning: TvCast.scanning, tvError: TvCast.error, tvNow: TvCast.now, tvReceiveOn: TvReceive.on, tvReceiveName: TvReceive.name, tvReceivePending: TvReceive.pending ? TvReceive.pending.from : "", tvReceiveUri: TvReceive.uri, tvReceiveNote: TvReceive.note, playerCurrent: PlayQueue.current,
                modemSummary: Modem.summary, modemMode: Modem.modem && Modem.modem.mode ? Modem.modem.mode.label : "",
                ussdState: Modem.ussd ? Modem.ussd.state : "", ussdText: Modem.ussd ? Modem.ussd.text : "", modemError: Modem.error,
                dynamicLocks: DynamicLock.locks, dynamicLockDevice: DynamicLock.address,
                automationsFired: Automations.fired,
                language: Tr.lang, sampleWord: Tr.t("Notifications"),
                minimised: Niri.minimised.map(w => w.id), visibleWorkspaces: Niri.workspacesOn(Niri.focusedOutput).length,
                backupSummary: Ui.backupSummary, printersSeen: Ui.printersSeen, printersFound: Ui.printersFound, printerOptions: Ui.printerOptions, appPermApps: Ui.appPermApps, appPermShown: Ui.appPermShown,
                backupAvailable: Backup.available, backupTab: Backup.tab, backupDriveSetUp: Backup.driveSetUp, backupRepository: Backup.repository, backupReachable: Backup.reachable,
                backupCount: Backup.backups.length, backupHomeCount: Backup.snapshots.length, backupSnapCount: Backup.btrfsSnapshots.length,
                backupRunning: Backup.running, backupProgress: Backup.progress, backupPeakProgress: Backup.peakProgress, backupBusy: Backup.busyOp, backupNote: Backup.note, backupError: Backup.error,
                backupScheduleOn: Backup.scheduleOn, backupScheduleTime: Backup.scheduleTime, backupPick: Backup.restorePick, backupLastAction: Backup.lastAction, backupLastTarget: Backup.lastTarget,
                backupVersions: Backup.versions, backupLastPath: Backup.lastPath,
                annotate: Ui.annotate, annotateStrokes: Ui.annotateStrokes,
                shareTargets: Share.targets.map(t => t.label), shareDone: Share.done,
                cameras: Camera.cameras.length, cameraPhase: Camera.phase, cameraLast: Camera.last,
                mapsShown: Ui.maps, mapsView: Ui.mapsView, mapsLat: Location.lat, mapsLon: Location.lon,
                wallpaperStyleShown: Ui.settingsOpen && Ui.settingsCat === "personal", terminalList: Terminal.listState, terminalFoot: Terminal.footState, wallpaperStyleImage: WallpaperStyle.image, wallpaperStyleNote: WallpaperStyle.note,
                wallpaperStylePalette: Object.keys(Matugen.previewPalette || {}).length,
                wallpaperStyleThemes: (Settings.data.wallpaperStyleThemes || []).length, wallpaperStyleSaved: WallpaperStyle.lastSaved,
                inputMethod: Ime.current,
                osk: Osk.shown, oskHeight: Osk.height,
                dictation: Dictation.phase,
                dictated: Dictation.last,
                oskLang: Osk.lang,
                oskTyped: Osk.typed, oskEngine: Osk.engineUp, oskPredicted: Osk.predicted, oskCorrection: Osk.correction,
                oskShift: Osk.shift, oskCapsLock: Osk.capsLock, oskPage: Osk.page, emojiGroups: Characters.emojiGroups.length,
                oskCursor: Osk.cursorLabel,
                oskRemote: Osk.remote, oskDraft: Osk.draft, oskCommitted: Osk.lastCommitted,
                launcherSelected: Ui.launcherSelected, launcherText: Ui.launcherText,
                formFactor: FormFactor.focused.profile, barEdge: FormFactor.focusedBarEdge, barNarrow: FormFactor.of(Niri.focusedOutput || "").profile === "phone", barOverlap: Hiding.overlap(Niri.focusedOutput || ""), launcherNarrow: launcherWin.narrow, launcherBottomGap: launcherWin.bottomGap, sidebarShade: sidebarWin.narrow, dockState: Docking.state, dockStarted: Docking.started, rotateSuggest: AutoRotate.suggest, dockSwitches: Docking.switches, dockIcon: Settings.data.dockIconSize, tvHome: Ui.tvHome && FormFactor.tenFoot, tvSelected: Ui.tvSelected, quickPanel: Ui.quickPanel, quickSelected: Ui.quickSelected, edgeLast: EdgeSwipe.last, whiteboard: Ui.whiteboard, whiteboardStrokes: Ui.whiteboardStrokes, whiteboardPage: Ui.whiteboardPage, whiteboardSaved: Ui.whiteboardSaved, edgeStrips: EdgeSwipe.strips, textFocus: Ui.textFocus, netPortal: Net.portal, netLabel: Net.label, portalOpens: Net.portalOpens, floatingWorkspace: WorkspaceLayout.focusedFloating, aiAgent: Scratchpads.agent, panelsRestored: Displays.panelsRestored, uiScale: Theme.ui, formFactors: FormFactor.screens, windowMenuSel: Ui.windowMenuSel, launcherSearchBar: Ui.launcherSearchBar,
                oskLastPad: Osk.lastPad, oskPadDriven: Osk.padDriven, textByKeys: Ui.textByKeys,
                ringDepth: Ui.ringDepth,
                topResult: Ui.topResult, liveWallpaperWhy: LiveWallpaper.why, liveWallpaperPlaying: Ui.liveWallpaperPlaying, launcherFiles: Ui.launcherFiles, launcherMeaning: Ui.launcherMeaning,
                locked: Lock.locked,
                lockSecure: Lock.secure, lockBusy: Ui.lockBusy,
                dnd: Notifs.dnd,
                notifications: Notifs.count, notifApps: Notifs.list.map(n => n.appName),
                notificationSummaries: Notifs.list.map(n => n.summary),
                popupSummaries: Notifs.popups.map(n => n.summary),
                popups: Notifs.popups.length,
                caffeine: Idle.caffeine,
                keptAwakeBy: Idle.keptAwakeBy, idleStagesOn: !Idle.awake,
                niriConfigUndone: NiriConfig.undone, niriConfigPending: Object.keys(NiriConfig.pending).length,
                niriConfigRejected: NiriConfig.rejected,
                dimmed: Idle.dimmed,
                idleLock: Idle.lockIdle,
                lockAfter: Idle.lockAfter,
                volume: Math.round(Audio.volume * 100),
                muted: Audio.muted,
                audioReady: Audio.ready,
                micInUse: Audio.micInUse,
                workspaces: Niri.workspaces.length,
                focusedWorkspace: (Niri.workspaces.find(w => w.is_focused) || {}).idx,
                windows: Object.keys(Niri.windows).length,
                focusedTitle: Niri.focusedWindow ? Niri.focusedTitle : null,
                layout: Niri.layout,
                chronoa: Chronoa.state, chronoaOpen: Chronoa.open, quickLookShown: QuickLook.shown, tidyPlanned: Tidy.planned.length, tidyGroups: Tidy.groups.map(g => g.group + ' ' + g.count), tidyMoved: Tidy.moved, tidyNote: Tidy.note, tidyCanUndo: Tidy.canUndo, nameSuggestion: Tidy.suggestion, nameError: Tidy.namingError, naming: Tidy.naming, writingShown: WritingTools.shown, writingSource: WritingTools.source, writingFrom: WritingTools.from, writingResult: WritingTools.result, writingError: WritingTools.error, writingBusy: WritingTools.busy, quickLookKind: QuickLook.kind, quickLookText: QuickLook.text.length, quickLookPage: QuickLook.page, quickLookError: QuickLook.error, filesCurrent: Files.current, chronoaAsked: Chronoa.lastAsked.slice(0, 400), chronoaReply: Chronoa.lastReply.slice(-600),
                bridge: Bridge.connected,
                approval: Chronoa.approval ? Chronoa.approval.text : null,
                art: Chronoa.art,
                polkit: Polkit.active,
                polkitRegistered: Polkit.agent.isRegistered,
                recording: Recorder.recording,
                lens: Lens.phase,
                captions: Captions.on,
                captionText: Captions.text,
                captionSource: Captions.source,
                transcript: Captions.transcript,
                flashes: Ui.flashes, lastFlash: Ui.lastFlash,
                updatesKnown: Updates.known, updatesAvailable: Updates.available,
                updatesReboot: Updates.rebootNeeded, updatesVersion: Updates.version,
                updatesCandidate: Updates.candidate, updatesChannel: Updates.channel,
                updatesFirmware: Updates.firmware, updatesSummary: Updates.summary,
                bootAvailable: BootInfo.available, bootRows: BootInfo.rows.map(r => r.label + ": " + r.value), bootNote: BootInfo.note,
                bootSecure: BootInfo.secureboot, bootVerify: BootInfo.verifyChecks, bootVerifyNote: BootInfo.verifyNote, bootVerifyBusy: BootInfo.verifyBusy,
                upsPolicy: Ups.policy, updatesAvailability: Updates.availability,
                settingsCat: Ui.settingsCat, settingsOpen: Ui.settingsOpen, settingsCompact: Ui.settingsCompact, settingsShowingPage: Ui.settingsShowingPage,
                chronoaState: Ui.chronoaState, chronoaSettingsPage: Ui.chronoaSettingsPage,
                pinned: Niri.pinned, badges: Notifs.perApp,
                capsLock: LockKeys.caps, numLock: LockKeys.num,
                screenSaver: ScreenSaver.active, screenSaverPreview: ScreenSaver.preview,
                desktopIconsShown: Settings.data.desktopIcons,
                downloads: Ui.downloads, downloadItems: Downloads.summary, paintShown: Ui.paint, paintW: Paint.width, paintH: Paint.height, paintFile: Paint.file, paintSaved: Paint.saved, paintError: Paint.error, paintUndo: Paint.undoCount, paintRedo: Paint.redoCount, helpShown: Ui.help, helpPages: Help.pages.length, helpSlug: Help.slug, helpText: Help.text.slice(0, 200), helpOffline: Help.offline, helpError: Help.error, helpResults: Help.results.map(p => p.slug), downloadError: Downloads.lastError, torrentPhase: TorrentStream.phase, torrentName: TorrentStream.name, torrentBuffered: TorrentStream.buffered, torrentPeers: TorrentStream.peers, torrentComplete: TorrentStream.complete, torrentKept: TorrentStream.kept, torrentError: TorrentStream.error,
                mediaPlayer: Media.current ? Media.current.identity : '', notifEarlier: Notifs.earlier.length, dndUntil: Settings.data.dndUntil, oskWritten: Osk.lastWritten, shortcutsListed: Ui.shortcutsListed, plugGreeted: Plugged.greeted, navFocus: Ui.navFocus, navApps: Object.keys(Ui.navRoots), navAuditWindows: Ui.navAuditWindows, osdLabel: Ui.osdLabel, presenting: Plugged.presenting ? Plugged.presenting.output : '', screenReader: Settings.data.screenReader, iphoneNoteDone: Settings.data.iphoneNoteDone, promptKeyboard: Ui.promptKeyboard, hasKeyboard: InputKinds.keyboard, tabletMode: TabletMode.on, lidClosed: TabletMode.lidClosed, calibrating: Calibrate.kind, calibrateStep: Calibrate.step, calibrateResult: Calibrate.result, touchMatrix: Settings.data.touchMatrix, tabletMatrix: Settings.data.tabletMatrix, gamepadNavRunning: GamepadNav.running, gamepadLast: GamepadNav.lastAction, dockFocus: Ui.dockFocus, dockMenu: Ui.dockMenu, smsTo: Ui.smsTo, rulerShown: Ruler.phase !== "idle", ipRunning: InputPlumber.running, ipManageAll: InputPlumber.manageAll, ipDevices: InputPlumber.devices.map(d => d.name + " " + InputPlumber.playsAs(d) + " " + d.intercept), ipBorrowed: InputPlumber.borrowed !== "", ipLastEvent: InputPlumber.lastEvent, oskCtrl: Osk.ctrl, oskAlt: Osk.alt, upsPresent: Ups.present, upsOnBattery: Ups.onBattery, upsLow: Ups.low, upsCharge: Ups.info.charge === undefined ? -1 : Ups.info.charge, barFocus: Ui.barFocus, controllersListed: Ui.controllersListed, padTestRunning: Ui.padTestRunning, padTestLast: Ui.padTestLast, u2fRegistered: Ui.u2fRegistered, plugLast: Plugged.last, tabletOutput: Settings.data.tabletOutput, sleepVerb: Power.sleepVerb, compassHeading: Compass.heading, onlineWalls: OnlineWalls.results.length, onlineWallSaved: OnlineWalls.lastSaved, lyricsLines: Lyrics.lines.length, trashCount: Ui.trashCount, shotCountdown: Screenshots.countdown, screenshotPinned: Screenshots.pinned, leftRail: Settings.data.leftRail, shelfParked: Shelf.parked, shelfItems: Shelf.items.map(x => x.name),
                layoutSwitcher: Ui.layoutSwitcher, layoutTrying: Ui.layoutTrying, layoutPreset: Settings.data.layoutPreset, dockOn: Settings.data.dock, dockHides: Settings.data.dockVisibility === "hide", dockMode: Settings.data.dockVisibility, barMode: Settings.data.barVisibility, dockShown: Hiding.dockShown[Niri.focusedOutput] !== false, dockFits: Hiding.dockFits[Niri.focusedOutput] !== false, railShown: Hiding.railShown[Niri.focusedOutput] !== false, edgesAttached: Hiding.filled(Niri.focusedOutput || ""), workspaceShots: Object.keys(WorkspaceShots.shots).length, dockInfo: Hiding.dockInfo[Niri.focusedOutput || ""] || {}, lockedApps: AppLocks.ids, barShown: Hiding.barShown[Niri.focusedOutput] !== false, dockHintSeen: Settings.data.dockHintSeen, desktopIconsOn: Settings.data.desktopIcons, winWidth: Settings.data.winDefaultWidth, widgets: Array.from(Settings.data.desktopWidgets),
                fileActions: FileActions.actions.map(x => x.id), fileActionLast: FileActions.last,
                notifLastSound: Notifs.lastSound,
                scratchpad: Scratchpads.last,
                overviewSearch: Niri.overviewOpen && !Ui.launcher, launcherQuery: Ui.launcherQuery,
                lockPhotos: lockScreen.lockPhotos.length,
                appsBlocked: AppFilter.blocked, appCount: AppFilter.blocked.length >= 0 ? DesktopEntries.applications.values.filter(a => !a.noDisplay && AppFilter.allowed(a.id)).length : 0,
                launcherEntries: LauncherEntries.entries, launcherEntryReady: LauncherEntries.ready,
                mirrorDevices: Mirror.devices.map(d => d.name), mirrored: Mirror.last,
                reopenSaved: Reopen.saved, reopenOffered: Reopen.offered, reopenSession: Reopen.session,
                sessionsListed: Sessions.list().map(s => [s.name, s.apps.length, s.paths.length, s.savedAt]),
                sessionLastRestored: Sessions.lastRestored,
                tour: Ui.tour || (Settings.loaded && !Settings.data.tourSeen && !Quickshell.env("SHANI_NO_TOUR")),
                btAsk: BtAgent.ask ? BtAgent.ask.ask + ":" + BtAgent.ask.device : "",
                btDevices: Bluetooth.devices.values.map(d => d.address + "|" + d.name + "|" + (d.paired ? "P" : "") + (d.trusted ? "T" : "") + (d.blocked ? "B" : "") + (d.wakeAllowed ? "W" : "") + (d.connected ? "C" : "")),
                btAdapterName: Bluetooth.defaultAdapter ? Bluetooth.defaultAdapter.name : "", btAdapterError: BtAgent.adapterNameError, btMenuFor: Ui.btMenuFor,
                btShow: BtAgent.show ? BtAgent.show.device : "",
                speaking: Speak.speaking,
                spoken: Speak.last,
                magnifier: Ui.magnifier,
                player: PlayQueue.shown && PlayQueue.page === "apps",
                fonts: Ui.fonts,
                contacts: Ui.contacts,
                modelsShown: Ui.models, studioShown: Ui.studio, disksShown: Ui.disks, terminalAppShown: Ui.terminalApp, backupShown: Ui.backup, windowLayouts: Ui.windowLayouts,
                dictionaryShown: Ui.dictionary, scheduledShown: Ui.settingsOpen && Ui.settingsCat === "automations", podcastsShown: Ui.podcasts, teleprompterShown: Ui.teleprompter,
                netToolsShown: Ui.netTools, databaseBrowserShown: Ui.databaseBrowser, startupManagerShown: Ui.settingsOpen && Ui.settingsCat === "apps",
                gatewayShown: Ui.nearby, pasteHistoryShown: Ui.pasteHistory,
                ircShown: Ui.irc, ircStatus: Irc.status, ircChannels: Irc.channels, ircMessages: Irc.messages.length, ircError: Irc.error,
                cloudSyncShown: Ui.cloudSync,
                playerVolume: Media.current && Media.current.volumeSupported ? Math.round(Media.current.volume * 100) : -1,
                playerShuffle: Media.current ? Media.current.shuffle : false,
                playerLoop: Media.current ? Media.current.loopState : -1,
                playerPosition: Media.current ? Math.round(Media.current.position) : -1,
                playerLength: Media.current ? Math.round(Media.current.length) : -1,
                playerSeekable: Media.current ? Media.current.canSeek : false,
                callRecording: CallRecorder.recording,
                callFile: CallRecorder.file,
                cameraShown: Camera.open, notes: Ui.notes, feedsShown: Ui.feeds, feedsOpenId: Feeds.openId, feedsTags: Feeds.tags, feedsRows: Feeds.feeds.map(f => f.title + ":" + (f.tags || []).join("/")), feedsNote: Feeds.note, mailShown: Ui.mail, textEditor: Ui.textEditor,
                servicesShown: Ui.servicesApp, servicesTab: SysServices.tab,
                servicesCount: SysServices.services.length, timersCount: SysServices.timers.length,
                cronCount: SysServices.cron.length, servicesNote: SysServices.note,
                callsShown: Ui.calls, callsPad: Ui.callsPad, messagesPending: Ui.messagesPending, callsCount: Link.calls.length, callsLines: Link.lines.join(','),
                phoneMusicTitle: PhoneTools.music.title || "", phoneMusicState: PhoneTools.music.state || "", phoneMusicSummary: PhoneTools.music.summary || "",
                phoneFiles: PhoneTools.files.length, phoneFilesReceive: !!PhoneTools.receiveFiles, phoneNote: PhoneTools.note, phoneBusy: PhoneTools.busy,
                phoneRemoteOn: !!PhoneTools.remote.on, phoneRemoteNote: PhoneTools.remote.note || "",
                phoneLinkPaired: !!((AndroidTools.result["state"] || {}).paired), phoneLinkAddress: (AndroidTools.result["state"] || {}).address || (AndroidTools.result["state"] || {}).serial || "", phoneLinkNote: AndroidTools.note || "",
                androidState: AndroidTools.result["state"] || {}, androidBusy: !!AndroidTools.busy, androidNote: AndroidTools.note || "",
                androidBackup: AndroidTools.result["backup"] || {}, androidRestore: AndroidTools.result["restore"] || {},
                androidPhotos: AndroidTools.result["import-photos"] || {}, androidAutoImport: AndroidTools.result["auto-import"] || {},
                androidContacts: AndroidTools.result["contacts"] || {}, androidCopy: AndroidTools.result["copy"] || {},
                androidInstall: AndroidTools.result["install"] || {}, androidTether: AndroidTools.result["tether"] || {},
                androidFind: AndroidTools.result["find"] || {}, androidPair: AndroidTools.result["pair"] || {},
                backgroundShown: Ui.backgroundServices, backgroundSwitches: PhoneTools.switches.length, backgroundOn: PhoneTools.switches.filter(s => s.on).length,
                incoming: Link.incoming.name || Link.incoming.number || "", incomingId: Link.incoming.id || "", incomingLine: Link.incoming.line || "",
                devicesShown: Ui.devices, devicesTab: Ui.devicesTab, devicesCount: new Set(Link.devices.map(d => d.id)
                    .concat(Devices.devices.map(d => d.id || d.serial || d.name),
                            Devices.androidInfo && Devices.androidInfo.serial ? [Devices.androidInfo.serial] : [])).size,
                devicesNote: Devices.note,
                screenState: Devices.screenState, fmState: Devices.fmState, fmFrequency: Devices.fmFrequency,
                nfcText: Devices.nfcText, irCodes: Array.isArray(Devices.irCodes) ? Devices.irCodes.join(',') : "",
                lines: Lines.lines.map(l => l.id + ":" + (l.ready ? "ready" : "not ready")), sipAccounts: Lines.accounts.map(a => a.name || a.username || a.id),
                messagesShown: Ui.messages, messagesCount: Link.messages.length,
                healthShown: Ui.health, healthSteps: Health.stepsToday, healthDevice: Health.device, healthError: Health.error,
                healthModel: Health.deviceModel, healthFirmware: Health.deviceFirmware, healthLastRead: Health.lastRead,
                healthConnected: !!Health.connected, healthBattery: Health.battery, healthDistance: Health.distanceM,
                healthCalories: Health.calories, healthSleepStages: Health.sleepStages.length, healthStressPoints: Health.stressSeries.length,
                systemCat: Ui.settingsCat, systemOpen: Ui.settingsOpen, systemState: Ui.systemState,
                linkPhone: Link.phoneName, linkBackend: Link.backend,
                mailKind: Mail.kind, mailFolders: Mail.folders.length, mailCount: Mail.messages.length,
                mailSubject: Mail.subject, mailFrom: Mail.from, mailBody: Mail.body.slice(0, 80),
                mailHtml: Mail.html.length, mailAttachments: Mail.attachments.map(a => a.name),
                mailShowHtml: Mail.showHtml, mailQuery: Mail.query,
                textEditorFile: TextDocs.current ? TextDocs.current.path : "", textEditorDocs: TextDocs.docs.length, textEditorUnsaved: TextDocs.unsaved, textEditorChars: TextDocs.current ? TextDocs.current.text.length : 0, textEditorSaved: TextDocs.lastSaved, textEditorError: TextDocs.error, textEditorReadOnly: TextDocs.current ? TextDocs.current.readOnly : false,
                calendarAccounts: Agenda.accounts.map(a => a.name + ':' + a.calendars.join('|')), calendarAccountError: Agenda.accountError, calendarImported: Agenda.imported, calendarNames: Agenda.calendarNames, tasksShown: Ui.tasks, tasksOpen: Tasks.open.map(t => t.summary), tasksDone: Tasks.done.map(t => t.summary), tasksAvailable: Tasks.available, contactsShown: Ui.contacts, contactsCount: Contacts.contacts.length, photosShown: Ui.photos, translateShown: Ui.translate, weatherShown: Ui.weather, cleanUpShown: Ui.settingsOpen && Ui.settingsCat === "storage", authenticatorShown: Ui.authenticator, passwordsShown: Ui.passwords, softwareShown: Ui.software, containersShown: Ui.containers, containersList: Ui.containersList, containersImages: Ui.containersImages, containersApps: Ui.containersApps, containersDone: Ui.containersDone, containersEntered: Ui.containersEntered, containersExported: Ui.containersExported, containersPods: Ui.containersPods, containersVolumes: Ui.containersVolumes, containersMachines: Ui.containersMachines, containersMachineImages: Ui.containersMachineImages, containersSearch: Ui.containersSearch, containersTerminal: Ui.containersTerminal, containersStarted: Ui.containersStarted, containersFollow: Ui.containersFollow, containersStats: Ui.containersStats, containersLxd: Ui.containersLxd, containersSif: Ui.containersSif, containersDomains: Ui.containersDomains, containersAndroid: Ui.containersAndroid, containersCompose: Ui.containersCompose, containersService: Ui.containersService, containersDetails: Ui.containersDetails, softwareResults: Ui.softwareResults, softwareInstalled: Ui.softwareInstalled, softwareApp: Ui.softwareApp, softwareDone: Ui.softwareDone, softwareLeftovers: Ui.softwareLeftovers, softwareAppImages: Ui.softwareAppImages, softwareSnaps: Ui.softwareSnaps, softwareTools: Ui.softwareTools, passwordsItems: Ui.passwordsItems, passwordsKeys: Ui.passwordsKeys, passwordsRevealed: Ui.passwordsRevealed, converterShown: Ui.converter, nearbyShown: Ui.nearby, nearbyVisible: Nearby.visible_, nearbyDevices: Nearby.devices.map(d => d.alias), nearbyOffers: Nearby.offers.length, nearbyTransfers: Object.values(Nearby.transfers).map(t => t.direction + ":" + t.state), nearbyNote: Nearby.note, screenTimeShown: Ui.settingsOpen && Ui.settingsCat === "screentime", clocksShown: Ui.clocks, clocksTab: Ui.clocksTab,
                archiveShown: Archive.shown, archiveFile: Archive.file, archiveProtected: !!Archive.wasProtected, archiveEntries: Archive.entries.length, archiveSize: Archive.totalSize, archiveExtractedTo: Archive.extractedTo, archiveError: Archive.error, archiveReading: Archive.reading, archiveExtracting: Archive.extracting, archivePassword: Archive.needsPassword, archiveMade: Archive.made, archiveCreating: Archive.creating,
                archiveCanAppend: Archive.canAppend, archiveAppending: Archive.appending, archiveNames: Archive.entries.map(e => e.path),
                librarySongs: MusicLibrary.songs.length, libraryVideos: MusicLibrary.videos.length, libraryAlbums: MusicLibrary.albums.map(a => a.title), libraryScanning: MusicLibrary.scanning, mediaPage: PlayQueue.page, mediaShown: PlayQueue.shown, radioStations: Radio.stations.map(s => s.name), radioShowing: Radio.showing, radioFavourites: Radio.favourites.map(s => s.name), liveTvChannels: LiveTv.channels.map(c => c.name), liveTvShown: LiveTv.shown.length, liveTvGroups: LiveTv.groups, liveTvSource: LiveTv.source, liveTvLoading: LiveTv.loading, liveTvError: LiveTv.error, mediaName: PlayQueue.name, mediaFrameSaved: Ui.mediaFrameSaved, mediaFile: PlayQueue.current, mediaPlayerPlaying: PlayQueue.playing, mediaMini: PlayQueue.mini, mediaResumedFrom: PlayQueue.resumedFrom, mediaSubtitleFile: PlayQueue.subtitleFile, mediaSubShift: PlayQueue.subtitleShift, mediaCue: PlayQueue.cue, mediaAudioTracks: PlayQueue.audioTrackCount, mediaTagLine: PlayQueue.tagLine, mediaCover: PlayQueue.coverShown, mediaPinned: Niri.pinned.length, mediaPosition: Math.round(PlayQueue.position * 10) / 10, mediaDuration: Math.round(PlayQueue.duration * 10) / 10, mediaHasVideo: PlayQueue.hasVideo, mediaQueue: PlayQueue.queue.length, mediaIndex: PlayQueue.index, mediaError: PlayQueue.error, mediaResolving: PlayQueue.resolving, mediaVolume: PlayQueue.volume, mediaRate: PlayQueue.rate, mediaChapters: PlayQueue.chapters.length, mediaPlaylists: PlayQueue.playlists.map(p => p.name + ":" + p.paths.length),
                scanner: Ui.scanner, passwordGenerator: Ui.passwords, kundali: Ui.kundali, kundaliSaved: KundaliProfiles.profiles.length, kundaliNotices: Notifs.list.filter(n => n.appName === "Kundali").map(n => n.summary),
                pdfSigner: Ui.pdfSigner, pdfSignerFile: PdfSigner.file, pdfSignerName: PdfSigner.name, pdfSignerSignature: PdfSigner.signature, pdfSignerX: PdfSigner.x, pdfSignerY: PdfSigner.y, pdfSignerScale: PdfSigner.scale, pdfSignerText: PdfSigner.fillText, pdfSignerTextX: PdfSigner.textX, pdfSignerTextY: PdfSigner.textY, pdfSignerSaved: PdfSigner.pdfSignerFile, pdfSignerLastSaved: PdfSigner.lastSaved, pdfSignerSaving: PdfSigner.saving,
                disktree: Ui.diskUsage, diskUsageRoot: DiskUsage.scanRoot, diskUsageCurrent: DiskUsage.current, diskUsageEntries: DiskUsage.entries.length, diskUsageMarked: DiskUsage.markedCount, diskUsageTotal: DiskUsage.totalSize, diskUsageScanning: DiskUsage.scanning, diskUsageLast: DiskUsage.last, diskUsageView: DiskUsage.view, diskUsageDupes: DiskUsage.dupes.map(g => g.paths.length), diskUsageBig: DiskUsage.big.length, diskUsageMarkedPaths: DiskUsage.marked,
                filesShown: Ui.files, filesPath: Files.path, filesTabs: Files.tabPaths, filesTabIndex: Files.tabIndex, filesZoom: Files.zoom, filesStarred: Files.starred, filesFree: Files.freeBytes, filesTemplates: Files.templates.map(x => x.name), filesSelectedNames: Files.selected.map(p => p.split("/").pop()), filesThumbs: Object.keys(Files.thumbs).map(p => p.split("/").pop()), filesDevices: Files.devices.map(d => d.name + (d.mounted ? ":open" : ":closed")), filesConnectError: Files.connectError, filesConnectLogin: Files.connectNeedsLogin, filesJobRunning: Files.jobRunning, filesJobTotal: Files.jobTotal, filesJobDone: Files.jobDone, filesSelected: Files.selected.length, filesView: Files.viewMode, filesError: Files.error, filesPlaces: Files.places.length, filesEntries: Files.entryCount, filesNote: Files.note, filesUndo: Files.undoLabel, filesProps: Files.props ? JSON.stringify(Files.props) : "", filesUsbDrives: Files.usb ? (Files.usb.drives || []).map(d => d.name) : [], filesUsbBusy: Files.usbBusy, filesUsbResult: Files.usbResult, filesImageMounted: Files.imageMounted, filesUnlockFor: Files.unlockFor ? Files.unlockFor.name : "", filesUnlockError: Files.unlockError, filesShares: Object.keys(Files.shares), filesServers: Files.servers.map(s => s.name), filesLocker: Files.locker ? Files.locker.mode : "", filesLockError: Files.lockError, filesLockResult: Files.lockResult, filesServedUrl: Files.servedUrl, filesServedGot: Files.servedGot, filesClouds: Files.clouds.map(c => c.name + ":" + c.type), filesCloudError: Files.cloudError, filesAsAdmin: Files.asAdmin, filesConflict: Files.conflictAsk ? Files.conflictAsk.names : [], filesJobPaused: Files.jobPaused, filesJobRate: Files.jobRate, filesJobFailed: Files.jobFailed.map(f => f.path.split("/").pop()), filesJobsWaiting: Files.jobsWaiting, filesLastCheck: Files.lastCheck ? JSON.stringify({ good: Files.lastCheck.good, bad: (Files.lastCheck.bad || []).length, missing: (Files.lastCheck.missing || []).length }) : "", filesCopyHistory: Files.copyHistory.length, filesBurst: Files.lastBurstCount + "/" + Math.round(Files.lastBurstMs), filesRedo: Files.redoLabel, filesScripts: Files.scripts.map(s => s.name), filesCompare: Files.comparison ? JSON.stringify({ kind: Files.comparison.kind || "", changes: Files.comparison.changes || 0, same: !!Files.comparison.same, rows: (Files.comparison.rows || []).length, loading: !!Files.comparison.loading }) : "", filesTrashNames: Object.keys(Files.trashItems), filesBookmarks: Files.places.filter(p => p.bookmark).map(p => p.path), filesNames: Files._paths.map(p => p.split("/").pop()),
                pickerShown: FilePicker.shown, pickerPath: FilePicker.path, pickerPicked: FilePicker.lastPicked.join(" "),
                voiceRecorder: Ui.voiceRecorder, voiceRecording: VoiceRecorder.recording, voicePaused: VoiceRecorder.paused, voiceElapsed: VoiceRecorder.elapsed, voiceFiles: VoiceRecorder.recordings.length, voiceFile: VoiceRecorder.file, voiceLast: VoiceRecorder.last, voiceLevel: Math.round(VoiceRecorder.level * 100), voiceTrimFile: VoiceRecorder.trimFile, voiceTrimStart: VoiceRecorder.trimStart, voiceTrimEnd: VoiceRecorder.trimEnd, voiceTrimmed: VoiceRecorder.trimmedLast,
                videoTrimmer: Ui.videoTrimmer, videoTrimmerInput: VideoTrimmer.input, videoTrimmerStart: VideoTrimmer.start, videoTrimmerEnd: VideoTrimmer.end, videoTrimmerDuration: VideoTrimmer.inputDuration, videoTrimmerResult: VideoTrimmer.result, videoTrimmerCutting: VideoTrimmer.cutting, videoTrimmerError: VideoTrimmer.error, videoTrimmerAvailable: VideoTrimmer.available, videoTrimmerResultDuration: VideoTrimmer.resultDuration,
                smart: Smart.suggestion ? Smart.suggestion.text : "",
                assistiveTouch: Settings.data.assistiveTouch,
                castAvailable: Cast.available,
                lensText: Lens.text,
                lensCodes: Lens.codes,
                settingsLoaded: Settings.loaded,
                cpu: Math.round(SysStats.cpu * 100),
                rx: Math.round(SysStats.rxRate),
                balance: Audio.balance,
                reduceTransparency: Settings.data.reduceTransparency, audioRepair: Audio.repairState, crashLast: Crashes.last ? Crashes.last.app : "", notifCodeCopied: Notifs.codeCopied, lastSleep: Power.lastSleep ? JSON.stringify(Power.lastSleep) : "", brightnessPct: Math.round(Brightness.value * 100), renderer: Rendering.renderer, renderLite: Rendering.lite, lessMotion: Settings.lessMotion, blurWanted: Settings.blurWanted,
                sinks: Array.from(Audio.sinks || []).map(s => s.name),
                streams: Array.from(Audio.players || []).map(p => ({ name: p.name || p.properties?.["application.name"] || "", node: p.id, sink: Audio.streamSink ? (Audio.streamSink(p) ? Audio.streamSink(p).name : "") : "" })),
                storageSizes: Drives.storage || []
            });
        }
        function webappAdd(name: string, url: string, icon: string) { WebApps.addApp(name || url, url, icon || ""); }
        function webappRemove(name: string) { WebApps.removeApp(name); }
    }
}
