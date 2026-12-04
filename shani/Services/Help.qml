pragma Singleton
// Help: the Shani OS guide, read from docs.shani.dev - shani-docs is the one
// place it is written, so nothing of it ships with the shell. The page list is
// the site's own manifest.json, each page its Markdown (docs/<slug>.md). What
// has been read is kept in the cache, so a page opened once still opens with no
// connection (said, with the date it was saved). Search: every page's title and
// description at once, and the text of the pages read before.
import Quickshell
import Quickshell.Io
import QtQuick
import qs.Common

Singleton {
    id: root
    readonly property string base: (Quickshell.env("SHANI_HELP_URL") || "https://docs.shani.dev/docs").replace(/\/$/, "")
    // the cache: flat files beside the shell's others (help-manifest.json, help-page-<slug>.md)
    function cached(name) { return Quickshell.cachePath("help-" + name.replace(/\//g, "__")); }
    property var pages: []                // [{ slug, title, section, description }] (drafts left out)
    readonly property var sections: {
        const out = [];
        for (const p of root.pages) if (out.indexOf(p.section) < 0) out.push(p.section);
        return out;
    }
    property string slug: ""              // the page shown
    property string text: ""              // its Markdown, front matter removed
    property bool loading: false
    property bool offline: false          // what is shown is the saved copy
    property string error: ""
    property string query: ""
    property var found: []                // slugs of read pages whose text matched
    readonly property var current: root.pages.find(p => p.slug === root.slug) || null

    function show(slug) {
        Ui.closeAll();
        Ui.help = true;
        if (root.pages.length === 0) root.loadList();
        if (slug) root.open(slug);
        else if (root.slug === "" && root.pages.length) root.open(root.first());
    }
    function first() {
        const o = root.pages.find(p => p.slug === "overview") || root.pages.find(p => /^intro\//.test(p.slug));
        return o ? o.slug : root.pages[0].slug;
    }
    function clean(slug) {
        return String(slug || "").replace(/^\/+|\/+$|\.md$/g, "").replace(/^docs?\//, "");
    }
    function open(slug) {
        const s = root.clean(slug);
        if (!root.pages.some(p => p.slug === s)) return false;
        root.slug = s;
        root.fetch(root.base + "/" + s + ".md", "page-" + s + ".md", (body, saved) => {
            root.text = body.replace(/^---\n[\s\S]*?\n---\n/, "");      // the site's front matter
            root.offline = saved;
        });
        return true;
    }
    // a link in a page: another page of the guide (relative, /docs/..., the
    // site's own address) opens here; anything else in the browser
    function follow(href) {
        const h = String(href || "");
        const site = /^https?:\/\/docs\.shani\.dev\/(?:docs?\/|#\/?|\?doc=)?(.*?)\/?$/i.exec(h);
        let target = site ? site[1] : (!/^[a-z]+:/i.test(h) ? h : "");
        if (target !== "") {
            target = target.split("#")[0];
            if (!site && !target.startsWith("/")) {
                const parts = root.slug.split("/").slice(0, -1);
                for (const part of target.split("/")) {
                    if (part === "..") parts.pop(); else if (part !== "." && part !== "") parts.push(part);
                }
                target = parts.join("/");
            }
            if (root.open(target)) return;
        }
        if (/^https?:/i.test(h)) Qt.openUrlExternally(h);
    }
    function search(q) {
        root.query = String(q || "").trim();
        root.found = [];
        if (root.query.length < 3) return;
        grep.running = false;
        const dir = root.cached("x").replace(/\/[^\/]*$/, "");
        grep.command = ["sh", "-c", 'cd "$1" 2>/dev/null && grep -ilF -- "$2" help-page-*.md', "sh", dir, root.query];
        grep.running = true;
    }
    readonly property var results: {
        const q = root.query.toLowerCase();
        if (q === "") return [];
        const head = root.pages.filter(p => (p.title + " " + p.description + " " + p.section).toLowerCase().indexOf(q) >= 0);
        return head.concat(root.pages.filter(p => head.indexOf(p) < 0 && root.found.indexOf(p.slug) >= 0));
    }

    function loadList() {
        root.fetch(root.base + "/manifest.json", "manifest.json", (body, saved) => {
            try {
                root.pages = JSON.parse(body).filter(p => !p.draft && p.slug).map(p => ({ slug: p.slug, title: p.title || p.slug,
                    section: p.section || Tr.t("Guide"), description: p.description || "" }));
                if (Ui.help && root.slug === "" && root.pages.length) root.open(root.first());
            } catch (e) { root.error = Tr.t("The guide's page list could not be read"); }
        });
    }
    // from the site, kept in the cache; with no connection, the cached copy
    function fetch(url, name, done) {
        root.loading = true;
        root.error = "";
        const x = new XMLHttpRequest();
        x.onreadystatechange = () => {
            if (x.readyState !== XMLHttpRequest.DONE) return;
            root.loading = false;
            if (x.status === 200 && x.responseText !== "") {
                store.save(name, x.responseText);
                done(x.responseText, false);
            } else
                store.read(name, done, x.status === 404 ? Tr.t("That page is not in the guide any more")
                                                         : Tr.t("The guide is online at docs.shani.dev, and there is no connection"));
        };
        x.open("GET", url);
        x.send();
    }
    QtObject {
        id: store
        function save(name, body) {
            const f = writerComp.createObject(root, { path: root.cached(name) });
            f.setText(body);
        }
        function read(name, done, why) {
            reader.done = done;
            reader.why = why;
            reader.path = root.cached(name);
            reader.reload();
        }
    }
    property Component writerComp: Component {
        FileView {
            printErrors: false
            onSaved: destroy()
            onSaveFailed: destroy()
        }
    }
    FileView {
        id: reader
        property var done: null
        property string why: ""
        printErrors: false
        onLoaded: if (done) done(text(), true)
        onLoadFailed: root.error = why
    }
    Process {
        id: grep
        stdout: StdioCollector {
            onStreamFinished: {
                root.found = text.split("\n").filter(l => /^help-page-.*\.md$/.test(l))
                    .map(l => l.slice("help-page-".length, -3).replace(/__/g, "/"));
            }
        }
    }
}
