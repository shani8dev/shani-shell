"""Static checks for the three missing-app files and the Podcasts window wiring.

QML is compiled by the render harness, so these read the files as text — no QML
runtime is needed. Each file gets one test: the service must own the data and
the bridge calls, each window must read and write the services it wraps, and
the new Podcast window must be a registered AppWindow that drives Podcasts.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


PODCASTS = read("shani/Services/Podcasts.qml")
DICTIONARY = read("shani/Modules/Dictionary.qml")
SCHEDULED = read("shani/Modules/Settings/SettingsAutomations.qml")   # Scheduled tasks, merged
PODCAST_WINDOW = read("shani/Modules/MediaPlayer/PodcastWindow.qml")


def test_podcasts_service_owns_feeds_playback_and_downloads():
    assert "pragma Singleton" in PODCASTS
    assert "Singleton {" in PODCASTS
    assert 'Quickshell.env("SHANI_FEEDS_TOOL")' in PODCASTS
    assert 'Quickshell.statePath("podcast-state.json")' in PODCASTS
    assert "function toggleFavourite(url, id)" in PODCASTS
    assert "function lastFor(url, id)" in PODCASTS
    assert "function run(what, args)" in PODCASTS
    assert "root.pending = { what: what, args: args };" in PODCASTS
    assert "function episodesFor(url)" in PODCASTS
    assert 'root.sortOrder === "newest" ? list.reverse() : list;' in PODCASTS
    assert "PlayQueue.validStreamUrl(enc)" in PODCASTS
    assert "PlayQueue.playStream(enc" in PODCASTS
    assert "PlayQueue.open(enc)" in PODCASTS
    # episodes go through the shell's one download queue (Services/Downloads)
    assert 'Downloads.add(url, { dir: root.downloadDir().replace(' in PODCASTS
    assert 'owner: "podcasts"' in PODCASTS
    assert '"curl"' not in PODCASTS
    assert 'root.run("list", []); }' in PODCASTS


def test_dictionary_is_an_offline_window_over_its_bundled_entries():
    assert "AppWindow {" in DICTIONARY
    assert 'appName: "Dictionary"' in DICTIONARY
    assert "visible: Ui.dictionary" in DICTIONARY
    assert "readonly property var entries: [" in DICTIONARY
    for field in ("definitions:", "synonyms:", "antonyms:"):
        assert field in DICTIONARY
    assert "readonly property var results: win.entries.filter" in DICTIONARY
    assert "win.history = win.history.slice(0, 20);" in DICTIONARY
    assert "function recall(w)" in DICTIONARY
    assert "Quickshell.clipboardText" in DICTIONARY
    assert "AppWindow {" in DICTIONARY  # Escape/Ctrl+W now central in AppWindow
    assert 'Tr.t("Clear"); kind: "plain"; onClicked: win.history = []' in DICTIONARY


def test_scheduled_tasks_window_reads_and_writes_the_services():
    # merged into Settings > Automations: rules, run now, hooks and the firings
    assert "model: page.d.automations" in SCHEDULED
    assert "function setRules(list)" in SCHEDULED and "function rulesCopy()" in SCHEDULED
    assert "onClicked: Automations.act(modelData)" in SCHEDULED          # Run now
    assert "model: Automations.fired" in SCHEDULED                       # Recent firings
    assert "Settings.data.hooks" in SCHEDULED
    tools = read("shani/Common/Tools.js")
    assert 'op: "scheduledOpen", settings: "automations"' in tools


def test_podcast_window_is_registered_and_drives_the_podcasts_service():
    assert "AppWindow {" in PODCAST_WINDOW
    assert 'appName: "Podcasts"' in PODCAST_WINDOW  # AppWindow self-registers by title
    assert "import qs.Services" in PODCAST_WINDOW
    assert "Podcasts.episodes" in PODCAST_WINDOW
    assert "Podcasts.error || Podcasts.note" in PODCAST_WINDOW
    assert "Podcasts.addFeed(" in PODCAST_WINDOW
    assert "Podcasts.searchFeeds(" in PODCAST_WINDOW
    assert "Podcasts.play(modelData.url, modelData.id)" in PODCAST_WINDOW
    assert "Podcasts.toggleFavourite(" in PODCAST_WINDOW
    assert "Podcasts.download(" in PODCAST_WINDOW
