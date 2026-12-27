# the present map of the addon -> the look pass -> stage/
cd /d/work/terrortrain; A="/c/source1/links/content_addons/ttt_terrortrain/maps/ttt_terrortrain.vmap"
[ -e out/base.vmap ] || cp "$A" out/base.vmap
mkdir -p stage/maps; python tools/look.py out/base.vmap stage/maps/ttt_terrortrain.vmap 2>&1 | grep -v "vmesh: [0-9]* face" | tail -4 | cut -c1-1800
python -c "
import hashlib,json; s=lambda f:hashlib.sha256(open(f,'rb').read()).hexdigest(); json.dump({'from':s('out/base.vmap'),'to':s('stage/maps/ttt_terrortrain.vmap')},open('out/src.json','w'))"
