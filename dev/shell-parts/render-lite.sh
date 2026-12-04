# sourced by dev/shell-test.sh (or alone: sh dev/check.sh shell=render-lite)
# ---- no graphics driver: effects down for the session, back on when asked ----
# Common/Rendering asks bridge/render.py which renderer Mesa gives this session;
# a software one (llvmpipe: most VMs, a failed driver) turns motion, blur and
# shadows down. The suite runs as on a GPU, so this restarts the shell as llvmpipe.
waitfor "d['renderer'] != '' and not d['renderLite']" 5 \
    && result render-gpu-keeps-effects PASS "$(q "['renderer']")" \
    || result render-gpu-keeps-effects FAIL "$(q "['renderer'], d['renderLite'], d['lessMotion']")"
restart_as() {
    stopshell "$(pgrep -o -x qs)"
    SHANI_RENDERER="$1" QS_ICON_THEME=$QS_ICON_THEME QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1 qs -p /work/shani >>/work/out/logs/qs.log 2>&1 &
    i=0; until st >/dev/null 2>&1 || [ $i -ge 300 ]; do sleep 0.05; i=$((i+1)); done
}
restart_as "llvmpipe (LLVM 21.1.0, 256 bits)"
waitfor "d['renderLite'] and d['lessMotion'] and not d['blurWanted']" 5 \
    && result render-software-turns-effects-down PASS \
    || result render-software-turns-effects-down FAIL "$(q "['renderer'], d['renderLite'], d['lessMotion'], d['blurWanted']")"
# the person asked for them anyway: remembered, and the session follows
settings '{"effectsWithoutGpu": true}'
waitfor "not d['renderLite'] and not d['lessMotion']" 4 \
    && result render-effects-back-when-asked PASS \
    || result render-effects-back-when-asked FAIL "$(q "['renderLite'], d['lessMotion']")"
settings '{"effectsWithoutGpu": false}'
restart_as "${SHANI_RENDERER:-Test GPU (harness)}"
