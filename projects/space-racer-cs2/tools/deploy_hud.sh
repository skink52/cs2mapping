#!/bin/sh
# Script + HUD only, for one title: full build into out/addon (each title has its own tracks / music data baked into the script),
# then the script, the HUD styles and (when they changed) the HUD layout and the loading screens go into the content addon, backed up first, and are compiled
# in place. The map itself is not touched (no Hammer build needed for a script / HUD change).
# usage: SPR_THEME=space|neon|depth sh tools/deploy_hud.sh      (needs python3 on the path: see README)
set -e
cd "$(dirname "$0")/.."
THEME=${SPR_THEME:-space}
case "$THEME" in neon) NAME=neon_racer ;; depth) NAME=depth_racer ;; *) NAME=space_racer ;; esac
ADDON=mg_$NAME
C="/c/source1/links/content_addons/$ADDON"; G="/c/source1/links/game_addons/$ADDON"
[ -d "$C" ] || { echo "no content addon $C"; exit 2; }
# CS2 in tools mode on this addon would hot-reload the script mid-round
if tasklist //V //FI "IMAGENAME eq cs2.exe" //FO CSV 2>/dev/null | grep -i -q -- "-tools"; then echo "HELD: cs2 -tools is open"; exit 3; fi
SPR_THEME=$THEME sh tools/build_all.sh > "build/build_$THEME.log" 2>&1 || { tail -5 "build/build_$THEME.log"; exit 1; }
STAMP=$(date +%Y%m%d_%H%M%S); BK="backups/hud_$ADDON.$STAMP"; mkdir -p "$BK"
FILES="maps/scripts/$NAME.js panorama/styles/custom_game/$NAME.css"
cmp -s "out/addon/panorama/layout/custom_game/$NAME.xml" "$C/panorama/layout/custom_game/$NAME.xml" || FILES="$FILES panorama/layout/custom_game/$NAME.xml"
for f in $FILES; do
  [ -f "$C/$f" ] && { mkdir -p "$BK/$(dirname "$f")"; cp -p "$C/$f" "$BK/$f"; }
  cp "out/addon/$f" "$C/$f"; echo "copied $f"
done
# the HUD's pictures (tools/hud.py): l whole lines, p pieces of text, q fixed texts, and the single ones; compiled as the styles' references
IM=panorama/images/custom_game/spr
for d in l p q; do
  [ -d "out/addon/$IM/$d" ] || continue
  mkdir -p "$C/$IM/$d"; cp -p -r "$C/$IM/$d" "$BK/${d}_old" 2>/dev/null || true
  rm -f "$C/$IM/$d/"*.png; cp "out/addon/$IM/$d/"*.png "$C/$IM/$d/"
  echo "copied $(ls "out/addon/$IM/$d" | wc -l) pictures ($d)"
done
for p in "out/addon/$IM/"*.png; do cmp -s "$p" "$C/$IM/$(basename "$p")" || { cp "$p" "$C/$IM/"; echo "copied $(basename "$p")"; }; done
# the loading screens (tools/loading.py, 14 Dec 2026), when they changed
LS=panorama/images/map_icons/screenshots/1080p
for p in out/addon/$LS/$ADDON*.png; do
  [ -f "$p" ] || continue
  f="$LS/$(basename "$p")"
  cmp -s "$p" "$C/$f" && continue
  [ -f "$C/$f" ] && { mkdir -p "$BK/$LS"; cp -p "$C/$f" "$BK/$f"; }
  mkdir -p "$C/$LS"; cp "$p" "$C/$f"; FILES="$FILES $f"; echo "copied $f"
done
# (a loading screen is not compiled on its own, "Failed to find compiler": the styles, always in FILES, reference it and rebuild it)
ARGS=""; for f in $FILES; do case "$f" in *.png) continue ;; esac; ARGS="$ARGS $C/$f"; done
python ../../tools/rcompile.py asset --force --log "build/compile_hud_$ADDON.log" $ARGS
bad=0
for f in $FILES; do
  case "$f" in *.js) o="${f%.js}.vjs_c" ;; *.css) o="${f%.css}.vcss_c" ;; *.xml) o="${f%.xml}.vxml_c" ;; *.png) o="${f%.png}_png.vtex_c" ;; esac
  if [ ! -f "$G/$o" ] || [ "$C/$f" -nt "$G/$o" ]; then echo "STALE: $G/$o"; bad=1; else echo "ok: $o"; fi
done
echo "backup: $BK"
exit $bad
