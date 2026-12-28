"""Does everything a map uses still exist? Follows references from a .vmap to the last texture and lists the files CS2 no longer ships.

  python create/refcheck.py <map.vmap> [more.vmap ...] [--addon <game addon folder>] [--ext vmdl,vmat] [--json out.json]

A stock model can be in pak01 while a texture of its material is gone (the Inferno water wheel, Dec 2026): it shows the error texture, and the map compiler
only says "Failed loading resource" in its log. This walks model -> material -> texture through the compiled files' reference lists (RERL block), looking in the
addon's compiled files first (--addon, loose files), then in pak01 of csgo and core. It only reads.
A .vmap keeps names of assets it no longer places: check that a model on the list is still in the map.
Exit 1 when something is missing. AI-generated (Claude) for skink52."""
import argparse, json, os, re, sys
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), 's2')]
import vpkdir
from kv3bin import rerl
CS2 = os.environ.get('CS2_ROOT', 'C:/Program Files (x86)/Steam/steamapps/common/Counter-Strike Global Offensive').replace('\\', '/')


class Files:
    def __init__(self, addon=None):
        self.addon = addon; self.pak = {}; self.seen = {}
        for k in ('core', 'csgo'):
            d = '%s/game/%s/pak01_dir.vpk' % (CS2, k)
            for p, e in vpkdir.read_dir(d).items(): self.pak[p.lower()] = (d, e)

    def read(self, p):
        """bytes of the compiled file, or None when nobody has it"""
        q = p.lower().replace('\\', '/') + '_c'
        if self.addon and os.path.isfile(os.path.join(self.addon, q)):
            with open(os.path.join(self.addon, q), 'rb') as f: return f.read()
        if q not in self.pak: return None
        d, (arc, off, ln, pre, base) = self.pak[q]; src, at = (d, base + off) if arc == 0x7fff else (d.replace('_dir', '_%03d' % arc), off)
        with open(src, 'rb') as f: f.seek(at); return pre + f.read(ln)

    def refs(self, p):
        """what the file refers to; None = the file is missing"""
        if p not in self.seen: b = self.read(p); self.seen[p] = None if b is None else [r.lower() for _, r in rerl(b)]
        return self.seen[p]


def broken(F, p, up=(), done=None):
    """[(chain of files down to the missing one)] below p"""
    done = set() if done is None else done
    if p in done: return []
    done.add(p); r = F.refs(p)
    if r is None: return [(*up, p)]
    return [c for q in r if '.' in q for c in broken(F, q, (*up, p), done)]


def used(vmap, ext):
    """paths named in a .vmap (text or binary), lower case"""
    with open(vmap, 'rb') as f: b = f.read()
    return {m.decode().lower() for m in re.findall(rb'(?<![\w/.\-])[A-Za-z_][\w/.\-]*/[\w/.\-]*\.(?:%s)(?![\w])' % '|'.join(ext).encode(), b)}


def main():
    sys.stdout.reconfigure(encoding='utf8', errors='replace')
    a = argparse.ArgumentParser(); a.add_argument('vmap', nargs='+'); a.add_argument('--addon'); a.add_argument('--ext', default='vmdl,vmat'); a.add_argument('--json'); o = a.parse_args()
    F = Files(o.addon); all_ = set()
    for v in o.vmap: all_ |= used(v, o.ext.split(','))
    if not all_: raise SystemExit('no %s named in %s: is it a .vmap?' % (o.ext, ', '.join(o.vmap)))
    out = {p: c for p in sorted(all_) if (c := broken(F, p))}
    for p, cs in out.items():
        print('BROKEN', p, '' if len(cs[0]) > 1 else '(the file itself is in neither the addon nor pak01)')
        for c in cs:
            if len(c) > 1: print('   ' + ' -> '.join(c[1:]))
    print('%d models and materials looked up, %d files read, %d broken' % (len(all_), len(F.seen), len(out)))
    if o.json:
        with open(o.json, 'w', encoding='utf8') as f: json.dump(out, f, indent=1)
    return bool(out)


if __name__ == '__main__': sys.exit(main())
