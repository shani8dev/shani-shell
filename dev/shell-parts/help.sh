# sourced by dev/shell-test.sh (or alone: sh dev/check.sh shell=help)
# ---- Help: the guide read from its site, links between pages, search, offline --------
# A small guide in the site's own shape (docs/manifest.json + docs/<slug>.md, as
# docs.shani.dev serves them) on the address session.sh gives Help; the suite
# never reaches the internet.
H=/tmp/help-site; rm -rf $H; mkdir -p $H/docs/security $H/docs/updates
cat > $H/docs/manifest.json <<'JSON'
[{"slug": "overview", "title": "Overview", "section": "Introduction", "description": "What Shani OS is", "draft": false},
 {"slug": "security/keyring", "title": "The keyring", "section": "Security", "description": "Signing keys", "draft": false},
 {"slug": "updates/channels", "title": "Update channels", "section": "Updates", "description": "Stable and latest", "draft": false},
 {"slug": "notes/wip", "title": "Work in progress", "section": "Notes", "description": "", "draft": true}]
JSON
printf -- '---\ntitle: Overview\n---\n# Shani OS\n\nRead about [the keyring](security/keyring.md).\n' > $H/docs/overview.md
printf -- '# The keyring\n\nThe zanzibar-signing key, and [update channels](../updates/channels.md).\n' > $H/docs/security/keyring.md
printf -- '# Update channels\n\nStable, and latest.\n' > $H/docs/updates/channels.md
python3 -m http.server 53380 --bind 127.0.0.1 --directory $H >/tmp/help-site.log 2>&1 &
HELP_SITE=$!
retry 20 sh -c 'curl -sf http://127.0.0.1:53380/docs/manifest.json >/dev/null'
rm -f "${XDG_CACHE_HOME:-/root/.cache}"/quickshell/*/help-* 2>/dev/null

ipc helpOpen
waitfor "d['helpShown'] and d['helpPages'] == 3 and d['helpSlug'] == 'overview' and 'Shani OS' in d['helpText']" 10 \
    && result help-opens-the-guide PASS || result help-opens-the-guide FAIL "$(qq "d['helpPages'], d['helpSlug'], d['helpError'], d['helpText'][:60]")"
qq "d['helpText']" | grep -q 'title: Overview' && result help-hides-front-matter FAIL || result help-hides-front-matter PASS
ipc helpFollow "security/keyring.md"
waitfor "d['helpSlug'] == 'security/keyring' and 'zanzibar' in d['helpText']" 8 \
    && result help-follows-a-link PASS || result help-follows-a-link FAIL "$(qq "d['helpSlug'], d['helpError']")"
ipc helpFollow "../updates/channels.md"
waitfor "d['helpSlug'] == 'updates/channels'" 8 && result help-follows-a-relative-link PASS || result help-follows-a-relative-link FAIL "$(qq "d['helpSlug']")"
ipc helpSearch zanzibar
waitfor "d['helpResults'] == ['security/keyring']" 6 && result help-search-finds-text PASS || result help-search-finds-text FAIL "$(qq "d['helpResults']")"
sleep 0.5; shot help-page 0.3
# no connection: a page read before still opens, said as the saved copy; one never read says why
kill $HELP_SITE; wait $HELP_SITE 2>/dev/null
ipc helpPage overview
waitfor "d['helpSlug'] == 'overview' and d['helpOffline'] and 'Shani OS' in d['helpText']" 8 \
    && result help-offline-shows-the-saved-copy PASS || result help-offline-shows-the-saved-copy FAIL "$(qq "d['helpOffline'], d['helpError']")"
ipc helpClose
