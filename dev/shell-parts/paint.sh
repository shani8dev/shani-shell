# sourced by dev/shell-test.sh (or alone: sh dev/check.sh shell=paint)
# ---- Paint: a picture drawn and edited, checked in the pixels it saves --------------
# Every action goes through the window's own canvas (Services/Paint's commands);
# the proof is the file written, read back by ImageMagick, not the shell's word.
px() {   # px FILE X Y -> "r,g,b"
    magick "$1" -format "%[fx:int(255*p{$2,$3}.r+0.5)],%[fx:int(255*p{$2,$3}.g+0.5)],%[fx:int(255*p{$2,$3}.b+0.5)]" info: 2>/dev/null
}
size() { magick identify -format "%wx%h" "$1" 2>/dev/null; }
P=/tmp/paint-test; rm -rf $P; mkdir -p $P

ipc paintNew 200 100
waitfor "d['paintShown'] and d['paintW'] == 200 and d['paintH'] == 100" 8 \
    && result paint-new-picture PASS || result paint-new-picture FAIL "$(qq "d['paintShown'], d['paintW'], d['paintH']")"
ipc paintFill 10 10 "#0000ff"
ipc paintSave $P/fill.png
waitfor "d['paintSaved'] == '$P/fill.png'" 6
[ "$(px $P/fill.png 150 80)" = "0,0,255" ] && [ "$(size $P/fill.png)" = 200x100 ] \
    && result paint-fill-and-save PASS || result paint-fill-and-save FAIL "$(px $P/fill.png 150 80) $(size $P/fill.png)"
ipc paintStroke pen '[{"x":20,"y":50},{"x":180,"y":50}]' "#ff0000" 10
ipc paintSave $P/line.png; sleep 0.8
[ "$(px $P/line.png 100 50)" = "255,0,0" ] && [ "$(px $P/line.png 100 10)" = "0,0,255" ] \
    && result paint-pen-stroke PASS || result paint-pen-stroke FAIL "on $(px $P/line.png 100 50) off $(px $P/line.png 100 10)"
ipc paintUndo
ipc paintSave $P/undo.png; sleep 0.8
[ "$(px $P/undo.png 100 50)" = "0,0,255" ] && result paint-undo PASS || result paint-undo FAIL "$(px $P/undo.png 100 50)"
ipc paintRedo
ipc paintSave $P/redo.png; sleep 0.8
[ "$(px $P/redo.png 100 50)" = "255,0,0" ] && result paint-redo PASS || result paint-redo FAIL "$(px $P/redo.png 100 50)"
ipc paintCrop 0 0 50 40
waitfor "d['paintW'] == 50 and d['paintH'] == 40" 5
ipc paintSave $P/crop.png; sleep 0.8
[ "$(size $P/crop.png)" = 50x40 ] && result paint-crop PASS || result paint-crop FAIL "$(size $P/crop.png)"
ipc paintRotate 1
waitfor "d['paintW'] == 40 and d['paintH'] == 50" 5
ipc paintSave $P/turn.png; sleep 0.8
[ "$(size $P/turn.png)" = 40x50 ] && result paint-rotate PASS || result paint-rotate FAIL "$(size $P/turn.png)"
ipc paintResize 80 100
waitfor "d['paintW'] == 80 and d['paintH'] == 100" 5
ipc paintSave $P/big.png; sleep 0.8
[ "$(size $P/big.png)" = 80x100 ] && [ "$(px $P/big.png 70 90)" = "0,0,255" ] \
    && result paint-resize PASS || result paint-resize FAIL "$(size $P/big.png) $(px $P/big.png 70 90)"
# a picture from disk: opened at its own size, edited, saved as JPEG beside it
magick -size 64x32 xc:'#00ff00' $P/green.png
ipc paintOpen $P/green.png
waitfor "d['paintW'] == 64 and d['paintH'] == 32 and d['paintFile'] == '$P/green.png'" 8 \
    && result paint-opens-a-picture PASS || result paint-opens-a-picture FAIL "$(qq "d['paintW'], d['paintH'], d['paintFile'], d['paintError']")"
ipc paintText 4 4 "Hi" "#000000" 4
ipc paintSave $P/green-edited.jpg; sleep 0.8
python3 -c "import sys; r,g,b=map(int,sys.argv[1].split(',')); sys.exit(0 if g > 200 and r < 60 else 1)" "$(px $P/green-edited.jpg 60 28)" \
    && [ "$(size $P/green-edited.jpg)" = 64x32 ] && [ "$(px $P/green-edited.jpg 60 28)" != "$(px $P/green-edited.jpg 6 8)" ] \
    && result paint-text-and-jpeg PASS || result paint-text-and-jpeg FAIL "$(px $P/green-edited.jpg 60 28) / $(px $P/green-edited.jpg 6 8) $(size $P/green-edited.jpg)"
# a format it cannot write: said, nothing written
ipc paintSave $P/picture.gif
waitfor "d['paintError'] != ''" 4 && [ ! -e $P/picture.gif ] \
    && result paint-refuses-other-formats PASS || result paint-refuses-other-formats FAIL "$(qq "d['paintError']")"
sleep 0.5; shot app-paint 0.3
ipc paintClose
