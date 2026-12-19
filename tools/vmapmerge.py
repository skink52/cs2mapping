"""Block-level 3-way merge of Hammer 5 .vmap files: keep skink52's Hammer edits when a generator writes a new map (19 Dec 2026).

  python vmapmerge.py <base.vmap | -> <ours.vmap> <theirs.vmap> -o <out.vmap> [--prefer ours|theirs] [--report out.json]
                      [--dry-run] [--force]

  base     the map the generator last wrote or deployed (what skink52 was given); `-` for none (a 2-way union merge)
  ours     skink52's Hammer save of that map
  theirs   the generator's new output
  -o       the merged map (never one of the three inputs; an existing file needs --force; written atomically)
  --prefer settle every conflict for that side; without it a conflict means nothing is written (exit 3)
  --report the JSON report (also printed with --dry-run, which writes no map)

A block is one node of the CMapWorld tree (CMapEntity, CMapMesh, CMapGroup, CMapSmartProp, CMapPath, CMapPrefab, CMapInstance, any
CMap* node in a `children` array), with every element it owns (entity_properties, meshData, transformPin, connectionsData ...).
Blocks are keyed by the node element's GUID, which Hammer keeps across saves (reported by Hammer5Tools; not checked on our maps); the
world is keyed by its role. Each block has a SHA-256 digest of its class, name and attribute values (sorted by name, recursive into the
elements it owns), leaving out every element GUID (sub-element GUIDs change on every save), the `children` array (membership is merged
on its own), randomSeed and nodeID (an editor id this tool renumbers on collision; counting it would make a renumbered node look edited,
and so a conflict, on the next merge). When a side shares no GUID with the map it is compared against (a Save As, or a generator that writes
fresh GUIDs), its nodes are re-paired one-to-one by identical digest, then by class + entity classname + nodeID (class is part of it
because Hammer reuses nodeIDs across node types); a digest or ident that is not unique on both sides pairs nothing and is reported.

Rules per block (o, t, b = ours, theirs, base digest; missing = deleted or never there):
  o == t                      unchanged (or both_same when it differs from base): ours
  t == b, o != b              kept_ours (ours changed, added or deleted it)
  o == b, t != b              taken_theirs (theirs changed, added or deleted it)
  otherwise                   conflict: changed differently on both sides, or deleted on one side and changed on the other
  no base                     a block on one side only is kept; on both sides with different digests is a conflict
Output starts from ours. Each node sits under ours' parent (theirs' parent when only theirs moved it, or the node is theirs' alone),
children in ours' order, then theirs' additions. A node whose parent is gone (a group deleted on one side, a child added on the other)
moves to the world root and is listed under orphans. nodeID collisions are renumbered to max+1. CVisibilityMgr nodes / hiddenFlags
(kept parallel) and rootSelectionSet selectedObjects drop entries for removed nodes; theirs' visibility entries come with its new nodes.
Elements nothing reaches any more are pruned (vmapedit.Map.prune). The prefix block (asset references, thumbnail) is ours'.

Exit 0 merged (or a clean dry run), 3 conflicts left and no --prefer (nothing written), 2 bad arguments or an unreadable map.
Level: Unit tested (synthetic vmaps, tools/tests/test_vmapmerge.py, 19 Dec 2026); a merged map has not been opened in Hammer or
compiled. Docs: docs/creation/vmapmerge.md.

The approach is reimplemented from VmapMerger.cs in Hammer5Tools by dertwist (github.com/dertwist/Hammer5Tools, MIT): same block
keys, GUID and children digest exclusions, 3-way table, re-pairing and membership rebuild; fresh code on this repo's DMX codec. Leaving randomSeed
and nodeID out of the digest, visibility / selection pruning, theirs-side parent moves and the nodeID collision report are ours.
Python 3.9+, standard library plus tools/dmx.py and tools/vmapedit.py.
"""
import argparse, hashlib, json, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dmx
import vmapedit as V
from dmx import T_ELEM, T_INT, T_STR, T_BIN, ARR

LEVEL = 'Unit tested'
WORLD = 'world'
SKIP_ATTRS = (b'children', b'randomSeed', b'nodeID')
MAX_DEPTH = 64


def _guid():
    return bytes(random.getrandbits(8) for _ in range(16))


def _text(v):
    return v.decode('utf-8', 'replace') if isinstance(v, bytes) else str(v)


class Side:
    """One map: its tree nodes as blocks with keys, parents, child order, digests and idents."""

    def __init__(self, label, path=None, data=None):
        self.label = label
        self.map = V.Map(path, data=data)
        self.doc, self.E = self.map.doc, self.map.E
        self.world = self.map.world
        self.walk()
        self.digest = {k: self._digest(i) for k, i in self.nodes.items()}

    def walk(self):
        """nodes {key: element index}, parent {key: parent key}, kids {key: [child keys]} from the world down"""
        self.key_of, self.nodes, self.dupes = {self.world: WORLD}, {WORLD: self.world}, []
        order, seen, stack = [], {self.world}, [self.world]
        self.parent_idx = {}
        while stack:
            p = stack.pop()
            for c in dmx.get(self.E[p], b'children') or []:
                if not isinstance(c, int) or c < 0 or c in seen: continue
                seen.add(c); self.parent_idx[c] = p; order.append(c); stack.append(c)
        for i in order:
            k = self.E[i]['guid'].hex()
            if k in self.nodes:                      # a duplicated GUID inside one file: keep it apart, and say so
                n = 2
                while '%s#%d' % (k, n) in self.nodes: n += 1
                self.dupes.append(self.describe(i)); k = '%s#%d' % (k, n)
            self.key_of[i] = k; self.nodes[k] = i
        self._links()

    def _links(self):
        self.parent = {self.key_of[c]: self.key_of[p] for c, p in self.parent_idx.items()}
        self.kids = {}
        for k, i in self.nodes.items():
            self.kids[k] = [self.key_of[c] for c in (dmx.get(self.E[i], b'children') or []) if c in self.key_of and self.parent_idx.get(c) == i]

    def rekey(self, mapping):
        """rename keys (old -> new) after re-pairing"""
        self.key_of = {i: mapping.get(k, k) for i, k in self.key_of.items()}
        self.nodes = {k: i for i, k in self.key_of.items()}
        self.digest = {mapping.get(k, k): d for k, d in self.digest.items()}
        self._links()

    # ---------- identity ----------
    def classname(self, i):
        pi = dmx.get(self.E[i], b'entity_properties')
        if isinstance(pi, int) and pi >= 0:
            return _text(dmx.get(self.E[pi], b'classname', b''))
        return ''

    def ident(self, k):
        i = self.nodes[k]
        nid = dmx.get(self.E[i], b'nodeID')
        if not isinstance(nid, int): return None
        return (_text(self.E[i]['type']), self.classname(i), nid)

    def describe(self, i):
        e = self.E[i]; t = _text(e['type']); nid = dmx.get(e, b'nodeID')
        cls = self.classname(i)
        if cls:
            pi = dmx.get(e, b'entity_properties')
            name = _text(dmx.get(self.E[pi], b'targetname', b''))
            s = '%s %s' % (t, cls) + (" '%s'" % name if name else '')
        else:
            s = t + (" '%s'" % _text(e['name']) if e['name'] else '')
        return s + (' #%s' % nid if isinstance(nid, int) else '')

    # ---------- digest ----------
    def _digest(self, i):
        h = hashlib.sha256()
        self._feed(h, i, set(), 0, top=True)
        return h.hexdigest()

    def _feed(self, h, i, seen, depth, top=False):
        if i in seen or depth > MAX_DEPTH:
            h.update(b'<seen>'); return
        seen.add(i)
        e = self.E[i]
        h.update(b'<el ' + e['type'] + b'|' + e['name'] + b'>')
        for name, t, v in sorted(e['attrs'], key=lambda a: a[0]):
            if name in SKIP_ATTRS: continue
            h.update(b'[' + name + b':%d]' % t)
            if t == T_ELEM: self._feed_ref(h, v, seen, depth)
            elif t == ARR + T_ELEM:
                h.update(b'(%d' % len(v))
                for x in v: self._feed_ref(h, x, seen, depth)
                h.update(b')')
            elif t == T_BIN: h.update(hashlib.sha256(v).digest())
            elif t == T_STR: h.update(v + b'\0')
            else: h.update(repr(v).encode())
        h.update(b'</el>')

    def _feed_ref(self, h, v, seen, depth):
        if isinstance(v, tuple): h.update(b'<ext ' + v[1] + b'>')
        elif not isinstance(v, int) or v < 0: h.update(b'<null>')
        elif v in self.key_of:                       # a reference to another tree node: by what it is, not by its GUID
            e = self.E[v]; h.update(b'<node ' + e['type'] + b' %r>' % dmx.get(e, b'nodeID'))
        else: self._feed(h, v, seen, depth + 1)


def realign(side, ref, report):
    """Pair a side's nodes with the reference map's when they share no GUID: one-to-one by digest, then by ident."""
    s_keys = [k for k in side.nodes if k != WORLD]; r_keys = [k for k in ref.nodes if k != WORLD]
    if not s_keys or not r_keys or set(s_keys) & set(r_keys): return 0
    mapping, used, ambiguous = {}, set(), {}
    for how, fs, fr in (('digest', side.digest.get, ref.digest.get), ('class+nodeID', side.ident, ref.ident)):
        gs, gr = {}, {}
        for k in s_keys:
            if k not in mapping:
                v = fs(k)
                if v is not None: gs.setdefault(v, []).append(k)
        for k in r_keys:
            if k not in used:
                v = fr(k)
                if v is not None: gr.setdefault(v, []).append(k)
        for v, ks in gs.items():
            kr = gr.get(v)
            if not kr: continue
            if len(ks) == 1 and len(kr) == 1:
                mapping[ks[0]] = kr[0]; used.add(kr[0])
            else:
                for k in ks: ambiguous.setdefault(k, (how, len(ks), len(kr)))
    side.rekey(mapping)
    for k, (how, ns, nr) in ambiguous.items():
        if k in mapping: continue
        report['ambiguous'].append({'side': side.label, 'against': ref.label, 'by': how, 'label': side.describe(side.nodes[k]),
                                    'count_here': ns, 'count_there': nr})
    report['repaired'].append({'side': side.label, 'against': ref.label, 'paired': len(mapping), 'nodes': len(s_keys)})
    return len(mapping)


def decide(o, t, b, has_base):
    """(category, side) for one block's digests; side is 'ours', 'theirs' or None for a conflict"""
    if o == t: return ('unchanged' if (not has_base or o == b) else 'both_same'), 'ours'
    if not has_base:
        if t is None: return 'kept_ours', 'ours'
        if o is None: return 'taken_theirs', 'theirs'
        return 'conflict', None
    if t == b: return 'kept_ours', 'ours'
    if o == b: return 'taken_theirs', 'theirs'
    return 'conflict', None


def _conflict_kind(o, t, b, has_base=True):
    if not has_base: return 'differs between the two maps (no base)'
    if o is None: return 'deleted in ours, changed in theirs'
    if t is None: return 'changed in ours, deleted in theirs'
    if b is None: return 'added on both sides, different'
    return 'changed differently on both sides'


def merge(base, ours, theirs, prefer=None):
    """Merge three maps (paths or bytes; base may be None). Returns (report, merged bytes or None while conflicts remain)."""
    def side(label, src):
        if src is None: return None
        return Side(label, data=src) if isinstance(src, (bytes, bytearray)) else Side(label, path=src)
    B, O, T = side('base', base), side('ours', ours), side('theirs', theirs)
    report = {'tool': 'vmapmerge', 'level': LEVEL, 'prefer': prefer, 'counts': {}, 'conflicts': [], 'orphans': [], 'renumbered': [],
              'reparented': [], 'ambiguous': [], 'repaired': [], 'duplicate_guids': [], 'taken_theirs': [], 'deleted': []}
    for s in (B, O, T):
        if s: report['duplicate_guids'] += [{'side': s.label, 'label': d} for d in s.dupes]
    ref = B or O
    for s in (O, T):
        if s is not ref: realign(s, ref, report)
    if B and T and O:                            # both re-paired to base still need nothing else; a theirs with no base link pairs to ours
        if not (set(T.nodes) & set(O.nodes)) - {WORLD}: realign(T, O, report)

    # ---------- per-block decisions ----------
    keys = list(O.nodes) + [k for k in T.nodes if k not in O.nodes] + [k for k in (B.nodes if B else {}) if k not in O.nodes and k not in T.nodes]
    counts = dict.fromkeys(('unchanged', 'kept_ours', 'taken_theirs', 'both_same', 'conflicts'), 0)
    source = {}
    for k in keys:
        o, t, b = O.digest.get(k), T.digest.get(k), (B.digest.get(k) if B else None)
        cat, who = decide(o, t, b, B is not None)
        if k == WORLD and who == 'theirs' and t is None: who = 'ours'
        if cat == 'conflict':
            counts['conflicts'] += 1
            s, i = (O, O.nodes[k]) if k in O.nodes else (T, T.nodes[k]) if k in T.nodes else (B, B.nodes[k])
            report['conflicts'].append({'key': k, 'label': s.describe(i), 'kind': _conflict_kind(o, t, b, B is not None), 'resolved': prefer})
            who = prefer
        else:
            counts[cat] += 1
            if cat == 'taken_theirs':
                s, i = (T, T.nodes[k]) if k in T.nodes else (O, O.nodes[k]) if k in O.nodes else (B, B.nodes[k])
                report['taken_theirs'].append({'label': s.describe(i), 'change': 'added' if k not in O.nodes and k not in (B.nodes if B else {})
                                               else 'removed' if k not in T.nodes else 'changed'})
        source[k] = who
    report['counts'] = counts
    unresolved = [c for c in report['conflicts'] if not c['resolved']]
    if unresolved:
        report['counts'].update(orphans=0, renumbered=0)
        return report, None

    alive = {k for k, who in source.items() if who == 'ours' and k in O.nodes or who == 'theirs' and k in T.nodes}
    alive.add(WORLD)
    E = O.E
    used_guids = {e['guid'] for e in E}

    # ---------- blocks: ours in place, theirs imported ----------
    out_idx = {k: O.nodes[k] for k in alive if k in O.nodes}
    known = set(O.nodes) | set(T.nodes) | (set(B.nodes) if B else set())
    stale = {}                                   # ours' elements for tree nodes it no longer has in its tree (still in the file)
    for i, e in enumerate(E):
        if i not in O.key_of and e['guid'].hex() in known: stale.setdefault(e['guid'].hex(), i)
    take = [k for k in alive if source[k] == 'theirs' and k in T.nodes]
    for k in take:
        if k not in out_idx and k in stale: out_idx[k] = stale.pop(k)
        elif k not in out_idx:
            g = T.E[T.nodes[k]]['guid']
            if g in used_guids: g = _guid()
            used_guids.add(g)
            E.append({'type': b'', 'name': b'', 'guid': g, 'attrs': []}); out_idx[k] = len(E) - 1
    memo = {}
    def imp(ti):                                 # copy theirs' sub-element ti (and what it owns) into ours' element list
        if ti in memo: return memo[ti]
        src = T.E[ti]; g = src['guid']
        if g in used_guids: g = _guid()
        used_guids.add(g)
        E.append({'type': src['type'], 'name': src['name'], 'guid': g, 'attrs': []}); j = memo[ti] = len(E) - 1
        E[j]['attrs'] = copy_attrs(src)
        return j
    def ref(v):
        if not isinstance(v, int) or v < 0: return v
        if v in T.key_of: return out_idx.get(T.key_of[v])     # None: that node is not in the merged map
        return imp(v)
    def copy_attrs(src):
        out = []
        for name, t, v in src['attrs']:
            if name == b'children' and t == ARR + T_ELEM: v = []
            elif t == T_ELEM:
                v = ref(v)
                if v is None: v = -1
            elif t == ARR + T_ELEM: v = [x for x in (ref(x) for x in v) if x is not None]
            elif isinstance(v, list): v = list(v)
            out.append([name, t, v])
        return out
    for k in take:
        src = T.E[T.nodes[k]]; j = out_idx[k]
        E[j]['type'], E[j]['name'] = src['type'], src['name']
        E[j]['attrs'] = copy_attrs(src)
    removed = {O.nodes[k] for k in O.nodes if k not in alive} | set(stale.values())
    for k in O.nodes:
        if k not in alive: report['deleted'].append(O.describe(O.nodes[k]))

    # ---------- membership ----------
    def label(k):
        s = O if (k in O.nodes and source.get(k) != 'theirs') else T if k in T.nodes else O
        return s.describe(s.nodes[k])
    parent = {}
    for k in alive:
        if k == WORLD: continue
        po, pt, pb = O.parent.get(k), T.parent.get(k), (B.parent.get(k) if B else None)
        if k in O.nodes and k in T.nodes and B and k in B.nodes and po == pb and pt != pb: cand = [pt, po]
        elif k in O.nodes: cand = [po, pt]
        else: cand = [pt]
        p = next((c for c in cand if c in alive), None)
        if p is None:
            lost = next((c for c in cand if c), None)
            lost_s = next((s for s in (O, T, B) if s and lost in s.nodes), None)
            report['orphans'].append({'label': label(k), 'lost_parent': lost_s.describe(lost_s.nodes[lost]) if lost_s else None})
            p = WORLD
        elif p == pt and p != po and k in O.nodes:
            report['reparented'].append({'label': label(k), 'to': label(p)})
        parent[k] = p
    for k in list(parent):                       # a parent loop (ours puts A in B, theirs B in A) goes to the world root
        seen, c = set(), k
        while c != WORLD and c not in seen: seen.add(c); c = parent[c]
        if c != WORLD:
            report['orphans'].append({'label': label(k), 'lost_parent': 'parent loop'}); parent[k] = WORLD
    kids = {k: [] for k in alive}
    placed = set()
    for k in alive:
        for c in O.kids.get(k, []) + T.kids.get(k, []):
            if c in parent and parent[c] == k and c not in placed: kids[k].append(c); placed.add(c)
    pos = {k: n for n, k in enumerate(keys)}
    for k in sorted(parent, key=lambda c: (c not in O.nodes, pos[c])):
        if k not in placed: kids[parent[k]].append(k); placed.add(k)
    for k in alive:
        el = E[out_idx[k]]; lst = [out_idx[c] for c in kids[k]]
        if dmx.geta(el, b'children') is not None or lst: dmx.set_(el, b'children', ARR + T_ELEM, lst)

    # ---------- visibility, selection and other references to removed nodes ----------
    vis = dmx.get(E[O.map.root], b'visbility')
    vis_t = dmx.get(T.E[T.map.root], b'visbility')
    if isinstance(vis, int) and vis >= 0:
        nodes = dmx.geta(E[vis], b'nodes'); flags = dmx.geta(E[vis], b'hiddenFlags')
        if nodes is not None:
            parallel = flags is not None and len(flags[2]) == len(nodes[2])
            if not parallel and flags is not None: report.setdefault('warnings', []).append('ours CVisibilityMgr nodes / hiddenFlags differ in length')
            keep = [n not in removed for n in nodes[2]]
            if parallel: flags[2] = [f for f, ok in zip(flags[2], keep) if ok]
            nodes[2] = [n for n, ok in zip(nodes[2], keep) if ok]
            if parallel and isinstance(vis_t, int) and vis_t >= 0:
                tn, tf = dmx.get(T.E[vis_t], b'nodes') or [], dmx.get(T.E[vis_t], b'hiddenFlags') or []
                if len(tn) == len(tf):
                    have = set(nodes[2])
                    for n, f in zip(tn, tf):
                        k = T.key_of.get(n)
                        if k in out_idx and k not in O.nodes and out_idx[k] not in have:
                            nodes[2].append(out_idx[k]); flags[2].append(f); have.add(out_idx[k])
    dropped = 0
    for i, el in enumerate(E):
        if i == vis or i in removed: continue
        for a in el['attrs']:
            if a[0] == b'children': continue
            if a[1] == T_ELEM and a[2] in removed: a[2] = -1; dropped += 1
            elif a[1] == ARR + T_ELEM:
                n = len(a[2]); a[2] = [x for x in a[2] if x not in removed]; dropped += n - len(a[2])
    report['stale_refs_dropped'] = dropped

    # ---------- nodeIDs ----------
    live_nodes = sorted(out_idx[k] for k in alive)
    allids = [dmx.get(e, b'nodeID') for i, e in enumerate(E) if i not in removed]
    top = max([v for v in allids if isinstance(v, int)] + [0])
    claimed = set()
    others = [i for i, e in enumerate(E) if i not in removed and i not in set(live_nodes) and isinstance(dmx.get(e, b'nodeID'), int)]
    rev = {v: k for k, v in out_idx.items()}
    for i in others + live_nodes:              # nodes outside the tree (the visibility manager, templates) keep theirs first
        v = dmx.get(E[i], b'nodeID')
        if not isinstance(v, int) or v <= 0: continue
        if v in claimed:
            top += 1; dmx.set_(E[i], b'nodeID', T_INT, top)
            k = rev.get(i)
            report['renumbered'].append({'label': label(k) if k else _text(E[i]['type']), 'from': v, 'to': top})
            claimed.add(top)
        else: claimed.add(v)
    counts['orphans'] = len(report['orphans']); counts['renumbered'] = len(report['renumbered'])

    m = V.Map(data=dmx.dumps(O.doc))
    report['pruned_elements'] = m.prune()
    return report, m.dumps()


def main(argv=None):
    ap = argparse.ArgumentParser(description='Block-level 3-way merge of .vmap files (base, ours = Hammer save, theirs = new generator output)')
    ap.add_argument('base', help="the last generated / deployed map, or - for none")
    ap.add_argument('ours', help="skink52's Hammer save")
    ap.add_argument('theirs', help='the new generator output')
    ap.add_argument('-o', '--out', help='merged map to write')
    ap.add_argument('--prefer', choices=('ours', 'theirs'), help='settle every conflict for this side')
    ap.add_argument('--report', help='write the JSON report here')
    ap.add_argument('--dry-run', action='store_true', help='print the report, write no map')
    ap.add_argument('--force', action='store_true', help='overwrite an existing --out file')
    a = ap.parse_args(argv)
    base = None if a.base in ('-', 'none') else a.base
    ins = [p for p in (base, a.ours, a.theirs) if p]
    for p in ins:
        if not os.path.isfile(p): print('vmapmerge: no such map: %s' % p, file=sys.stderr); return 2
    if not a.dry_run:
        if not a.out: print('vmapmerge: -o OUT is required (or --dry-run)', file=sys.stderr); return 2
        if any(os.path.abspath(a.out).lower() == os.path.abspath(p).lower() for p in ins):
            print('vmapmerge: -o must not be one of the input maps', file=sys.stderr); return 2
        if os.path.exists(a.out) and not a.force:
            print('vmapmerge: %s exists (back it up, then --force)' % a.out, file=sys.stderr); return 2
    for r in (a.report,):
        if r and r.lower().endswith('.vmap'): print('vmapmerge: --report is JSON, not a .vmap', file=sys.stderr); return 2
    try:
        report, data = merge(base, a.ours, a.theirs, prefer=a.prefer)
    except (ValueError, KeyError, IndexError, StopIteration) as e:
        print('vmapmerge: could not read a map: %r' % (e,), file=sys.stderr); return 2
    report.update(base=base, ours=a.ours, theirs=a.theirs, out=None if a.dry_run else a.out)
    if data is not None and not a.dry_run:
        m = V.Map(data=data); m.save(a.out)
    elif data is None:
        report['out'] = None
    text = json.dumps(report, indent=1)
    if a.report:
        with open(a.report, 'w', encoding='utf-8') as f: f.write(text + '\n')
    if a.dry_run: print(text)
    c = report['counts']
    print('vmapmerge: %s; %d conflict(s)%s' % (', '.join('%s %d' % (k, v) for k, v in c.items() if k != 'conflicts'), c['conflicts'],
          ' settled for %s' % a.prefer if a.prefer and c['conflicts'] else ''), file=sys.stderr)
    if data is None:
        for x in report['conflicts']: print('  conflict: %s (%s)' % (x['label'], x['kind']), file=sys.stderr)
        print('vmapmerge: nothing written; re-run with --prefer ours|theirs or settle them in Hammer', file=sys.stderr)
        return 3
    return 0


if __name__ == '__main__':
    sys.exit(main())
