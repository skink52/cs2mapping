#!/bin/bash
# Workspace for running mg_monsoon's generator and checks on Linux (AI-generated, Claude, for skink52).  design/mapgen_cloud/NEEDS.md
#
#   [MAPGEN_WS=<workspace, default ~/mapgen>] source projects/monsoon-cs2/tools/cloud_setup.sh
#   python -u make_map.py ../out/template.vmap ../out/addon/maps/mg_monsoon.vmap ../out/addon
#
# The generator expects the layout of the cs2mapping checkout (../../../create and ../../../tools). Those shared modules are public, so
# they are cloned read-only; the workspace links them and this repo's tools together and has its own out/, so the tracked json stay clean.
[ "$(uname -s)" = Linux ] || { echo "cloud_setup.sh is for the Linux cloud machine"; return 1 2>/dev/null || exit 1; }
_here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; _proj="$(dirname "$_here")"
MAPGEN_WS="${MAPGEN_WS:-$HOME/mapgen}"; CS2MAPPING="${CS2MAPPING:-/home/user/skink52/cs2mapping}"
if [ ! -d "$CS2MAPPING/create" ]; then
  mkdir -p "$(dirname "$CS2MAPPING")"
  GIT_LFS_SKIP_SMUDGE=1 git clone -q --depth 1 --filter=blob:none --sparse https://github.com/skink52/cs2mapping "$CS2MAPPING" &&
    git -C "$CS2MAPPING" sparse-checkout set create tools projects/space-racer-cs2/ref
fi
python3 -c 'import numpy, scipy, PIL' 2>/dev/null || pip install -q numpy scipy pillow
python3 -c 'import moderngl' 2>/dev/null || pip install -q moderngl
# software OpenGL for check_world 11 / 12, check_spawn and mv_shots (tools/gl_ctx.py)
ldconfig -p | grep -q libEGL.so.1 || { apt-get update -qq; apt-get install -y -qq --no-install-recommends libegl1 libgl1 libegl-mesa0 libgl1-mesa-dri; } >/dev/null 2>&1
mkdir -p "$MAPGEN_WS/projects/monsoon-cs2/out/addon/maps"
for d in create tools; do ln -sfn "$CS2MAPPING/$d" "$MAPGEN_WS/$d"; done
# bind mounts, not links: python and `..` resolve a link to the real folder, whose ../../../create is not the shared one (needs root; the
# mounts are gone after a restart of the container: source this again)
for d in tools src docs test; do
  m="$MAPGEN_WS/projects/monsoon-cs2/$d"; [ -L "$m" ] && rm "$m"; mkdir -p "$m"; mountpoint -q "$m" || mount --bind "$_proj/$d" "$m"
done
for f in "$_proj"/out/*.json; do [ -e "$MAPGEN_WS/projects/monsoon-cs2/out/${f##*/}" ] || cp "$f" "$MAPGEN_WS/projects/monsoon-cs2/out/"; done
# Hammer's empty addon template (entities the generator clones). The PC's out/template.vmap wins when someone puts it there
[ -e "$MAPGEN_WS/projects/monsoon-cs2/out/template.vmap" ] || cp "$CS2MAPPING/projects/space-racer-cs2/ref/hammer_template.vmap" "$MAPGEN_WS/projects/monsoon-cs2/out/template.vmap"
# the PC's numbers when they are here, else made-up ones; stand-in files from them (tools/cloud_data.py)
_data="$(cd "$_proj/../.." && pwd)/design/mapgen_cloud/cloud_data.json"; [ -e "$_data" ] || _data="$MAPGEN_WS/standin.json"
[ -e "$_data" ] || python3 "$MAPGEN_WS/projects/monsoon-cs2/tools/cloud_data.py" standin "$_data"
export MV_CLOUD_DATA="$_data"
if [ ! -e "$MAPGEN_WS/.written" ] || [ "$_data" -nt "$MAPGEN_WS/.written" ]; then
  rm -f "$_here"/data/{detail,splat_*,density_*}.png                      # stand-ins from an earlier data file (git-ignored)
  (cd "$MAPGEN_WS/projects/monsoon-cs2/out" && rm -rf addon/models addon/materials sky_cache vpk_index scratch_ov5 cache stock_lods.json banyan_lods.json gmod_models.json)
  python3 "$MAPGEN_WS/projects/monsoon-cs2/tools/cloud_data.py" write "$_data" "$MAPGEN_WS/projects/monsoon-cs2/out" &&
    python3 "$MAPGEN_WS/projects/monsoon-cs2/tools/mv_waterfall.py" materials "$MAPGEN_WS/projects/monsoon-cs2/out/addon" >/dev/null && touch "$MAPGEN_WS/.written"
fi
export MAPGEN_BASE="$(cd "$_proj/../.." && pwd)/design/mapgen_cloud/base"      # design_run.py compares with it
export MAPGEN_WS CS2MAPPING MV_STONE_TINT_SWAP=1
cd "$MAPGEN_WS/projects/monsoon-cs2/tools"
