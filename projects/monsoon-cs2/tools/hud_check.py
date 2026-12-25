"""hud_check.py: a small stand-in for CS2's Panorama, enough to check a custom_hud_layout before CS2 sees it.

It reads the layout xml and its css, lays the panels out the way Panorama would for a static HUD (fixed sizes,
pinned from the top and from the left / centre / right, rows that flow right or down, translate transforms, opacity)
and draws them with the real HUD pictures. Then it checks:
  - the layout rules learned in CS2: every Panel has a fixed width and height (no fit-children), no margin-bottom,
    no vertical-align other than top, no negative margins outside flow rows, nothing hanging off its parent;
  - only the panel types a custom HUD supports (Panel, Label, Image, Button), no duplicate ids, no id on the
    top panel (CS2's CustomHud validation refuses it);
  - CS2's own HUD zones: nothing of ours under the kill feed, the team counter, the money / health row or the chat
    (CS2 draws those on top of a custom HUD, except the kill feed: an opaque custom panel hides it, cs2mapTTT 30 Oct 2026). See cs2_zones().
    A child is clipped to its parents (Panorama does, unless overflow: noclip) for the zones and the pictures.
  - the stylesheet (css_lint, 16 Dec 2026): only properties HUDs that load clean in CS2 use (CSS_PROPS), animation-name a bare name
    with a single-quoted @keyframes of that name in the file, no quoted values outside font-family / url(), known enum values,
    transform functions and colours, balanced braces. Panorama only reports css errors in the client console, never at compile time.
It prints every problem as "LAYOUT: ..." (css ones as "LAYOUT: CSS: ...") and exits 1 if there is any, so a build script can stop on it.

usage:
  hud_check.py <layout.xml> [options]
  hud_check.py --addon <addon content root> --name <layout name> [options]
options:
  --css PATH          stylesheet (default: the layout's <include>, else <layout>.css next to the xml)
  --images DIR        what file://{images}/ means (default: the panorama/images folder above the layout)
  --states FILE.json  states to draw and check (see below); default: one state, the layout as written
  --out PREFIX        pictures: PREFIX_<state>.png (1920 wide), PREFIX_<state>_<W>.png, PREFIX_cs2.png (zones marked)
  --bg PNG            picture behind the HUD (default: a grey gradient)
  --check-widths 1920,2333     screen widths to check (Panorama scales every screen to 1080 high)
  --picture-widths 1920,2333,1440
  --allow-outside CLS / --allow-nosize CLS / --allow-valign   relax a rule for panels with class CLS (repeatable)
  --glyph-class g%d   class pattern the "glyphs" state key sets on each character panel
  --css-allow PROP    a css property seen to load in CS2 that the lint does not list yet (repeatable); --no-css-lint skips the lint
  --text-fit          also fail a shown Label whose state text is wider than its box (letter-spacing counted) or whose font is
                      taller than the box: Panorama cuts such a line off (mg_monsoon's class card, playtest 16 Dec 2026). Measured in
                      the --label-font for its family, else the bold stand-in (Arial Bold / DejaVu Sans Condensed Bold), which runs
                      wider than Stratum2, so a pass here has some room in game. TEXT_FIT_SLACK px of overhang is allowed.
  --label-font "Family=file.ttf"   draw Labels whose font-family starts with Family in that font (repeatable); without it a bold sans
                      stands in, so a Label preview shows the layout, not the look. Labels are drawn upper-cased when the css says so,
                      with their text-shadow as a glow, and clipped to their own box like Panorama clips them.

States JSON: {"state name": {"panelId": {"add": [classes], "remove": [classes], "text": "label text",
                                          "glyphs": "TEXT"}, "_extends": "other state", "_chat_top": 800}}
  "glyphs" sets glyph_class % ord(char) on the panel's children in order (one image panel per character, as
  panorama.py's pixel-text rows are built); "_chat_top" is where CS2's chat box starts in that state (600 while
  someone types, ~800 for only the last chat lines; default 600).
  "_no_overlap": [["idA", "idB"], ...]   two panels that must not overlap where both show in that state, checked at every
                      --overlap-widths screen width (4:3, 16:10, 16:9, 21:9 by default; mg_monsoon playtest 17 Dec 2026: the
                      "ROUND 1" announcement lay over the briefing card on spawn).
  "_max_words": {"labelId": n, ...}      the state text of that Label may hold at most n words (a word: a run of letters or
                      digits; a lone key token such as "E" or "MOUSE1" at the start of a prompt is counted too, so give the limit
                      with the key included).

From space-racer-cs2/preview/hud_render.py (MIT), made project-neutral.
"""
import os, re, sys, json, math, argparse
import xml.etree.ElementTree as ET
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops

H = 1080                                    # Panorama lays every screen out 1080 high
SUPPORTED = ('Panel', 'Label', 'Image', 'Button')
SKIP_TAGS = ('styles', 'scripts', 'snippets')
FONT_CANDIDATES = ['/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf',
                   '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
                   '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf',
                   'C:/Windows/Fonts/arialbd.ttf', '/Library/Fonts/Arial Bold.ttf']
_fonts = {}


LABEL_FONTS = {}       # font-family (lower case) -> ttf path (--label-font)


def label_font(family, size):
    """the font for a Label: the --label-font file of the first family its css names, else the stand-in sans"""
    first = (family or '').split(',')[0].strip().strip('"\'').lower()
    path = LABEL_FONTS.get(first)
    if not path: return font(size)
    k = (path, size)
    if k not in _fonts: _fonts[k] = ImageFont.truetype(path, size)
    return _fonts[k]


def font(size):
    """a bold sans font at `size` px; Pillow's built-in font if none of the usual ones is installed"""
    if size not in _fonts:
        f = None
        for p in FONT_CANDIDATES:
            if os.path.exists(p):
                f = ImageFont.truetype(p, size); break
        if f is None:
            try: f = ImageFont.load_default(size)
            except TypeError: f = ImageFont.load_default()
        _fonts[size] = f
    return _fonts[size]


# ---------------------------------------------------------------- css
def parse_css(text):
    """css text -> list of rules {sel, parts, spec, order, props}. Comments and @keyframes blocks are skipped.
    parts = [(compound, combinator)] where combinator is ' ' (descendant) or '>' (child) to the NEXT part."""
    text = re.sub(r'/\*.*?\*/', '', text, flags=re.S)
    rules, order, i = [], 0, 0
    while True:
        j = text.find('{', i)
        if j < 0: break
        sel = text[i:j].strip()
        depth, k = 1, j + 1
        while k < len(text) and depth:
            depth += {'{': 1, '}': -1}.get(text[k], 0); k += 1
        body = text[j + 1:k - 1]
        i = k
        if sel.startswith('@') or not sel: continue
        props = {}
        for decl in body.split(';'):
            if ':' not in decl: continue
            a, b = decl.split(':', 1)
            props[a.strip().lower()] = b.replace('!important', '').strip()
        for s in sel.split(','):
            s = s.strip()
            if not s: continue
            toks = re.findall(r'>|[^\s>]+', s)
            parts, comb = [], ' '
            for t in toks:
                if t == '>': comb = '>'; continue
                parts.append([compound(t), ' '])
                if len(parts) > 1: parts[-2][1] = comb
                comb = ' '
            spec = (sum(len(p[0]['ids']) for p in parts), sum(len(p[0]['cls']) for p in parts),
                    sum(1 for p in parts if p[0]['tag']))
            rules.append(dict(sel=s, parts=parts, spec=spec, order=order, props=props))
            order += 1
    return rules


# ---------------------------------------------------------------- css lint
# Panorama parses a custom HUD's css on the client at map load; resourcecompiler says "1 compiled" whatever is in it, so a bad property
# or value only shows as an error in the client console. The lint keeps a stylesheet to what HUDs that load clean in CS2 use
# (mg_trenchwarfare, Hellmatch freedm, cs16, cs2mapTTT, Space Racer; surveyed 16 Dec 2026). A property outside the list is a problem
# until it has been seen to load in game (then add it here, or pass --css-allow).
CSS_PROPS = {
    'width', 'height', 'margin-left', 'margin-right', 'margin-top', 'padding', 'horizontal-align', 'vertical-align', 'flow-children',
    'overflow', 'opacity', 'visibility', 'color', 'background-color', 'background-image', 'background-size', 'background-position',
    'background-repeat', 'border', 'border-bottom', 'border-radius', 'font-family', 'font-size', 'font-weight', 'letter-spacing',
    'text-align', 'text-shadow', 'text-transform', 'transform', 'transform-origin', 'transition-property', 'transition-duration',
    'transition-timing-function', 'animation-name', 'animation-duration', 'animation-iteration-count', 'animation-timing-function',
    'animation-delay'}
CSS_ENUMS = {
    'overflow': {'noclip', 'clip', 'squish', 'scroll'}, 'horizontal-align': {'left', 'center', 'right'},
    'vertical-align': {'top', 'center', 'bottom'}, 'flow-children': {'none', 'right', 'down', 'right-wrap', 'down-wrap', 'left', 'up'},
    'visibility': {'visible', 'collapse'}, 'background-repeat': {'repeat', 'no-repeat', 'repeat-x', 'repeat-y'},
    'text-align': {'left', 'center', 'right'}, 'text-transform': {'none', 'uppercase', 'lowercase'},
    'font-weight': {'normal', 'bold', 'thin', 'light', 'medium', 'black', 'semi-bold'},
    'transition-timing-function': {'linear', 'ease', 'ease-in', 'ease-out', 'ease-in-out'},
    'animation-timing-function': {'linear', 'ease', 'ease-in', 'ease-out', 'ease-in-out'}}
CSS_TRANSFORMS = {'translatex', 'translatey', 'translate3d', 'rotatez', 'scale3d'}
CSS_QUOTES_OK = {'font-family', 'background-image'}        # the only properties whose values may carry quotes


def css_lint(text, xml_text=None, allow=()):
    """problems (list of str) and notes in a Panorama stylesheet: unknown properties, quoted or undefined animation names, @keyframes
    names not single-quoted, values outside the known sets, bad colours, unbalanced braces; with the layout xml also classes the layout
    uses that no rule names (a note: Panorama does not mind)"""
    ok = CSS_PROPS | set(allow)
    prob, notes = [], []
    t = re.sub(r'/\*.*?\*/', '', text, flags=re.S)
    if t.count('{') != t.count('}'): prob.append('css braces do not balance: %d { against %d }' % (t.count('{'), t.count('}')))
    frames, anims, i, rules = set(), [], 0, []
    while True:                                             # top-level blocks: selector or @keyframes
        j = t.find('{', i)
        if j < 0: break
        head = t[i:j].strip(); depth, k = 1, j + 1
        while k < len(t) and depth:
            depth += {'{': 1, '}': -1}.get(t[k], 0); k += 1
        inner = t[j + 1:k - 1]; i = k
        if head.startswith('@keyframes'):
            name = head[len('@keyframes'):].strip()
            m = re.match(r"^'([A-Za-z_][\w-]*)'$", name)
            if not m: prob.append('@keyframes %s: write the name in single quotes (@keyframes \'name\'), as every HUD that loads clean does' % name)
            frames.add(m.group(1) if m else name.strip('"\''))
            for blk in re.finditer(r'([^{}]+)\{([^{}]*)\}', inner):
                if not re.match(r'^\s*(from|to|\d+(\.\d+)?%)\s*$', blk.group(1)): prob.append('@keyframes %s: odd step "%s"' % (name, blk.group(1).strip()))
                rules.append(('@keyframes %s %s' % (name, blk.group(1).strip()), blk.group(2)))
        elif head.startswith('@'): prob.append('at-rule not used by any HUD known to load: ' + head[:40])
        else: rules.append((head, inner))
    for sel, body in rules:
        for decl in body.split(';'):
            if not decl.strip(): continue
            if ':' not in decl: prob.append('%s: "%s" is not a property: value pair' % (sel[:60], decl.strip()[:40])); continue
            a, v = decl.split(':', 1); a = a.strip().lower(); v = v.replace('!important', '').strip()
            where = '%s { %s }' % (sel[:60], a)
            if a not in ok: prob.append('%s: property not used by any HUD known to load clean in CS2' % where); continue
            if not v: prob.append(where + ': empty value'); continue
            if ('"' in v or "'" in v) and a not in CSS_QUOTES_OK: prob.append('%s: quoted value %s (only font-family / url() take quotes)' % (where, v)); continue
            if a == 'animation-name':
                if not re.match(r'^[A-Za-z_][\w-]*$', v): prob.append('%s: %s is not a bare name' % (where, v))
                else: anims.append((where, v))
            if a in CSS_ENUMS:
                bad = [w for w in v.replace(',', ' ').split() if w.lower() not in CSS_ENUMS[a]]
                if bad or len(v.split()) > 2: prob.append('%s: value "%s" not one of %s' % (where, v, '/'.join(sorted(CSS_ENUMS[a]))))
            if a == 'transform':
                for fn in re.findall(r'([A-Za-z]+\d?d?)\s*\(', v):
                    if fn.lower() not in CSS_TRANSFORMS: prob.append('%s: transform function %s() not used by a HUD known to load' % (where, fn))
            if a == 'transition-property':
                for w in [w.strip() for w in v.split(',')]:
                    if w not in ok: prob.append('%s: transition of unknown property %s' % (where, w))
            if a == 'animation-iteration-count' and not re.match(r'^(infinite|\d+(\.\d+)?)$', v): prob.append('%s: %s' % (where, v))
            for c in re.findall(r'#[0-9A-Za-z]+', v):
                if a in CSS_QUOTES_OK: break
                if not re.match(r'^#([0-9a-fA-F]{3}|[0-9a-fA-F]{4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$', c): prob.append('%s: bad colour %s' % (where, c))
            if a in ('width', 'height', 'margin-left', 'margin-right', 'margin-top', 'font-size', 'letter-spacing') and \
                    not re.match(r'^-?[\d.]+(px|%)$|^fit-children$|^fill-parent-flow\([\d.]+\)$|^height-percentage\([\d.]+%\)$|^width-percentage\([\d.]+%\)$', v):
                prob.append('%s: value %s (px or %%)' % (where, v))
            if a in ('transition-duration', 'animation-duration', 'animation-delay') and not re.match(r'^[\d.]+s(\s*,\s*[\d.]+s)*$', v): prob.append('%s: duration %s' % (where, v))
    for where, v in anims:
        if v not in frames: prob.append('%s: animation %s has no @keyframes \'%s\' in this file' % (where, v, v))
    if xml_text is not None:
        have = set(re.findall(r'\.([A-Za-z_][\w-]*)', t))
        used = set(c for cl in re.findall(r'class="([^"]*)"', xml_text) for c in cl.split())
        miss = sorted(c for c in used if c not in have)
        if miss: notes.append('layout classes with no css rule (harmless): ' + ' '.join(miss[:20]) + (' ...' if len(miss) > 20 else ''))
    return prob, notes


def pad_right(st):
    """a label's right padding (Panorama keeps a right-aligned text inside it); 'a b c d' or 'a b' or 'a'"""
    v = (st.get('padding') or '0px').split(); return float((v[1] if len(v) > 1 else v[0]).replace('px', '') or 0)


def compound(s):
    tag = re.match(r'^[A-Za-z]\w*', s)
    return dict(tag=tag.group(0) if tag else None, ids=re.findall(r'#([\w-]+)', s), cls=re.findall(r'\.([\w-]+)', s),
                pseudo=':' in s)      # :hover etc. never match a hittest-off HUD


def matches(c, node):
    if c['pseudo']: return False
    if c['tag'] and c['tag'] != node.tag: return False
    if c['ids'] and node.id not in c['ids']: return False
    return all(k in node.cls for k in c['cls'])


def rule_matches(r, node):
    """does css rule r apply to node (descendant ' ' and child '>' combinators)"""
    parts = r['parts']
    if not matches(parts[-1][0], node): return False
    a = node.parent
    for c, comb in reversed(parts[:-1]):
        if comb == '>':
            if a is None or not matches(c, a): return False
        else:
            while a is not None and not matches(c, a): a = a.parent
            if a is None: return False
        a = a.parent
    return True


def pxv(v, ref):
    """'12px' -> 12, '50%' of ref; anything else (fit-children, auto...) -> None"""
    if v is None: return None
    v = v.strip()
    try:
        if v.endswith('px'): return float(v[:-2])
        if v.endswith('%'): return float(v[:-1]) / 100 * ref
        if re.match(r'^-?[\d.]+$', v): return float(v)
    except ValueError: pass
    return None


def color(v):
    v = (v or '').strip().lower()
    if v.startswith('#'):
        h = v[1:]
        if len(h) in (3, 4): h = ''.join(c * 2 for c in h)
        if len(h) == 6: return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (255,)
        if len(h) == 8: return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4, 6))
    m = re.match(r'rgba?\(([^)]*)\)', v)
    if m:
        p = [float(t) for t in m.group(1).replace('/', ',').split(',') if t.strip()]
        a = p[3] if len(p) > 3 else 1.0
        return tuple(int(c) for c in p[:3]) + (int(a * 255 if a <= 1 else a),)
    if v == 'white': return (255, 255, 255, 255)
    if v == 'black': return (0, 0, 0, 255)
    return None


# ---------------------------------------------------------------- xml
class Node:
    def __init__(self, el, parent):
        self.tag = el.tag; self.id = el.get('id'); self.base = set((el.get('class') or '').split())
        self.cls = set(self.base); self.parent = parent; self.st = {}
        self.xml_text = el.get('text') or ''; self.src = el.get('src')
        self.text = '' if '{' in self.xml_text else self.xml_text      # dialog variables start empty
        self.kids = [Node(c, self) for c in el if c.tag not in SKIP_TAGS and isinstance(c.tag, str)]

    def walk(self):
        yield self
        for k in self.kids: yield from k.walk()


class Hud:
    """one layout + stylesheet. apply() a state, layout() it at a screen width, render() / check() it."""

    def __init__(self, xml_path, css_path=None, images=None, opts=None):
        self.opts = dict(allow_outside=[], allow_nosize=[], allow_valign=False, glyph_class='g%d', screen_class='Screen')
        self.opts.update(opts or {})
        self.problems, self.notes = [], []
        tree = ET.parse(xml_path).getroot()
        tops = [c for c in tree if c.tag not in SKIP_TAGS]
        if not tops: raise SystemExit('no panel in ' + xml_path)
        self.root = Node(tops[0], None)
        if self.root.id: self.problems.append('the top panel has an id (%s): CS2 refuses that; wrap it in a plain panel' % self.root.id)
        pan = self._panorama_dir(xml_path)
        if css_path is None:
            css_path = os.path.splitext(xml_path)[0] + '.css'
            for inc in tree.iter('include'):
                s = inc.get('src', '')
                if s.endswith('.css') and pan and os.path.exists(os.path.join(pan, s.split('{resources}/')[-1])):
                    css_path = os.path.join(pan, s.split('{resources}/')[-1]); break
        self.css_path = css_path
        self.rules = parse_css(open(css_path, encoding='utf-8').read())
        self.images = images or (os.path.join(pan, 'images') if pan else os.path.dirname(xml_path))
        self.byid = {}
        # CS2's CustomHud validation rejects the whole layout for a Button with a hittest attribute (IRONFRAME, 9 Nov 2026)
        for b in tree.iter('Button'):
            if 'hittest' in b.attrib: self.problems.append('<Button id=%s> has a hittest attribute: CS2 rejects the whole layout ("disallowed attribute hittest")' % b.get('id', '?'))
        for n in self.root.walk():
            if n.tag not in SUPPORTED: self.problems.append('panel type <%s> is not supported by custom_hud_layout (%s)' % (n.tag, n.id or '?'))
            if n.id:
                if n.id in self.byid: self.problems.append('duplicate panel id: ' + n.id)
                self.byid[n.id] = n
        self._img = {}

    @staticmethod
    def _panorama_dir(path):
        p = os.path.abspath(path)
        while p and os.path.basename(p) != 'panorama':
            q = os.path.dirname(p)
            if q == p: return None
            p = q
        return p

    # ------------------------------------------------ state
    def reset(self):
        for n in self.root.walk():
            n.cls = set(n.base)
            n.text = '' if '{' in n.xml_text else n.xml_text

    def apply(self, state, states=None):
        """state: {panelId: {add, remove, text, glyphs}}; '_extends' names a state in `states` applied first"""
        if state.get('_extends') and states: self.apply(states[state['_extends']], states)
        for pid, ch in state.items():
            if pid.startswith('_'): continue
            n = self.byid.get(pid)
            if n is None: self.problems.append('state names a panel that is not in the layout: ' + pid); continue
            for c in ch.get('remove', []): n.cls.discard(c)
            for c in ch.get('add', []): n.cls.add(c)
            if 'text' in ch: n.text = ch['text']
            if 'glyphs' in ch: self.glyphs(n, ch['glyphs'], ch.get('align', 'left'))

    def glyphs(self, n, text, align='left'):
        cells = [c for c in n.kids if 'Sp' not in c.base]      # a leading spacer panel (proportional rows) is not a character cell
        t = text[:len(cells)]
        if align == 'center': t = ' ' * ((len(cells) - len(t)) // 2) + t
        elif align == 'right': t = t.rjust(len(cells))
        pat = self.opts['glyph_class']
        rx = re.compile('^' + re.escape(pat).replace('%d', r'\d+') + '$')
        for k, cell in enumerate(cells):
            cell.cls = set(c for c in cell.cls if not rx.match(c))
            ch = t[k] if k < len(t) else ' '
            if ch != ' ' or (self.opts.get('glyph_space') and t[:k].strip() and t[k:].strip()): cell.cls.add(pat % ord(ch.upper()))      # glyph_space: proportional type, inner spaces are cells with their own width

    # ------------------------------------------------ style + layout
    def style(self, node):
        st = {}
        if not hasattr(self, '_ridx'):          # rules indexed by one class of their last compound: only those can match a node with that class
            self._ridx, self._rnone = {}, []
            freq = {}
            for r in self.rules:
                for c in r['parts'][-1][0]['cls']: freq[c] = freq.get(c, 0) + 1
            for r in self.rules:
                cl = r['parts'][-1][0]['cls']
                if cl: self._ridx.setdefault(min(cl, key=lambda c: freq[c]), []).append(r)
                else: self._rnone.append(r)
        cand = list(self._rnone)
        for c in node.cls: cand.extend(self._ridx.get(c, ()))
        for r in sorted((r for r in cand if rule_matches(r, node)), key=lambda r: (r['spec'], r['order'])):
            st.update(r['props'])
        return st

    def _has(self, k, names):
        return any(c in k.cls for c in names)

    def layout(self, W):
        """lays the whole HUD out on a W x 1080 screen; returns draw items (node, x, y, w, h, border, opacity, style)"""
        self.root.st = self.style(self.root)
        items = []
        self.clip = {}                          # id(node) -> (x0, y0, x1, y1): what of it can show (Panorama clips a child to its parent)
        self._layout(self.root, 0, 0, W, H, float(self.root.st.get('opacity', '1') or 1), items, W, '', (0, 0, W, H))
        return items

    def _layout(self, node, x, y, w, h, op, out, W, path, clip=None):
        flow = node.st.get('flow-children', 'none')
        cx, cy = x, y
        for k in node.kids:
            st = k.st = self.style(k)
            p = path + '/' + (k.id or '.'.join(sorted(k.base))[:24] or k.tag)
            if st.get('visibility') == 'collapse': continue
            bw = 0.0
            if 'border' in st: bw = pxv(st['border'].split()[0], 0) or 0.0
            kw, kh = pxv(st.get('width'), w), pxv(st.get('height'), h)
            if k.tag == 'Image' and k.src and (kw is None or kh is None):
                pic = self.picture(k.src)
                if pic is not None: kw = pic.width if kw is None else kw; kh = pic.height if kh is None else kh
            if kw is None or kh is None:
                if k.tag == 'Panel' and not self._has(k, self.opts['allow_nosize']):
                    self.problems.append('no fixed size (width %s, height %s): %s' % (st.get('width'), st.get('height'), p))
                kw = kw or 0; kh = kh or 0
            ml, mt, mr = (pxv(st.get(s), w) or 0 for s in ('margin-left', 'margin-top', 'margin-right'))
            mb = pxv(st.get('margin-bottom'), h) or 0
            if 'margin-bottom' in st: self.problems.append('margin-bottom used: ' + p)
            va = st.get('vertical-align', 'top')
            if va != 'top' and not self.opts['allow_valign']: self.problems.append('vertical-align %s: %s' % (va, p))
            if mt < 0 or (ml < 0 and flow == 'none') or (mr < 0 and flow == 'none'): self.problems.append('negative margin: ' + p)
            ow, oh = kw + 2 * bw, kh + 2 * bw
            if flow == 'right':
                kx = cx + ml; ky = y + mt; cx = kx + ow + mr
            elif flow == 'down':
                ky = cy + mt; cy = ky + oh + mb
                al = st.get('horizontal-align', 'left')
                kx = x + ml if al == 'left' else x + (w - ow) / 2 + ml - mr if al == 'center' else x + w - ow - mr
            else:
                al = st.get('horizontal-align', 'left')
                kx = x + ml if al == 'left' else x + (w - ow) / 2 + ml - mr if al == 'center' else x + w - ow - mr
                ky = y + mt if va == 'top' else y + (h - oh) / 2 + mt - mb if va == 'center' else y + h - oh - mb
                narrow = W < 1900 and self.opts['screen_class'] in node.cls      # 4:3: the screen panel is cut, not wrong
                if node.parent is not None and not narrow and not self._has(k, self.opts['allow_outside']) and \
                        (kx < x - 0.5 or kx + ow > x + w + 0.5 or ky < y - 0.5 or ky + oh > y + h + 0.5):
                    self.problems.append('outside parent (%dx%d at %d,%d in %dx%d): %s' % (ow, oh, kx - x, ky - y, w, h, p))
            tr = st.get('transform', '')
            tx = sum(float(v) for v in re.findall(r'translatex\(\s*(-?[\d.]+)px', tr, re.I))
            ty = sum(float(v) for v in re.findall(r'translatey\(\s*(-?[\d.]+)px', tr, re.I))
            m3 = re.search(r'translate3d\(\s*(-?[\d.]+)px\s*,\s*(-?[\d.]+)px', tr)
            if m3: tx += float(m3.group(1)); ty += float(m3.group(2))
            try: o = op * float(st.get('opacity', '1'))
            except ValueError: o = op
            out.append((k, kx + tx, ky + ty, ow, oh, bw, o, st))
            c = clip or (0, 0, W, H)
            self.clip[id(k)] = c
            kc = c if 'noclip' in st.get('overflow', '') else \
                (max(c[0], kx + tx), max(c[1], ky + ty), min(c[2], kx + tx + ow), min(c[3], ky + ty + oh))
            self._layout(k, kx + bw + tx, ky + bw + ty, kw, kh, o, out, W, p, kc)

    # ------------------------------------------------ pictures
    def picture(self, url):
        """file://{images}/x.png, s2r://panorama/images/x_png.vtex or a plain path -> RGBA image (None if missing)"""
        m = re.search(r'\{images\}/([^"\')]+)', url) or re.search(r'panorama/images/([^"\')]+)', url)
        rel = m.group(1) if m else url.strip('"\' ')
        rel = re.sub(r'_(png|psd|tga|jpg)\.vtex(_c)?$', r'.\1', rel)
        p = os.path.join(self.images, rel)
        if p not in self._img:
            self._img[p] = Image.open(p).convert('RGBA') if os.path.exists(p) else None
            if self._img[p] is None: self.notes.append('missing image (drawn as a placeholder): ' + rel)
        return self._img[p]

    def _bgurl(self, st):
        m = re.search(r'url\(\s*["\']?([^"\')]+)', st.get('background-image', ''))
        return m.group(1) if m else None

    def drawn(self, item, W):
        """does this item put anything on screen (full-screen layers like flashes or overlays don't count)"""
        k, x, y, w, h, bw, op, st = item
        if op <= 0.01 or w <= 0 or h <= 0 or 'Full' in k.cls: return False
        if w >= 0.9 * W and h >= 0.9 * H: return False
        bg = color(st.get('background-color'))
        return bool((bg and bg[3]) or self._bgurl(st) or 'border' in st or (k.tag == 'Label' and k.text) or
                    (k.tag == 'Image' and k.src))

    def draw(self, items, img):
        for (k, x, y, w, h, bw, op, st) in items:
            if op <= 0.01 or w < 1 or h < 1: continue
            layer = Image.new('RGBA', (int(w) + 2, int(h) + 2), (0, 0, 0, 0))
            d = ImageDraw.Draw(layer)
            bg = color(st.get('background-color'))
            if bg and bg[3]: d.rectangle([0, 0, w - 1, h - 1], fill=bg)
            url = self._bgurl(st) or (k.src if k.tag == 'Image' else None)
            if url:
                cw, ch = w - 2 * bw, h - 2 * bw
                pic = self.picture(url)
                if pic is None:
                    d.rectangle([bw, bw, w - 1 - bw, h - 1 - bw], outline=(255, 0, 255, 200), width=2)
                    d.line([bw, bw, w - 1 - bw, h - 1 - bw], fill=(255, 0, 255, 120), width=1)
                else:
                    bs = st.get('background-size', '100% 100%' if k.tag == 'Image' else 'auto')
                    if bs.startswith('100% 100%'): sw, sh = cw, ch
                    elif bs == 'contain' or bs == 'cover':
                        s = (min if bs == 'contain' else max)(cw / pic.width, ch / pic.height); sw, sh = pic.width * s, pic.height * s
                    elif len(bs.split()) == 2: sw, sh = (pxv(t, r) or r for t, r in zip(bs.split(), (cw, ch)))
                    else: sw, sh = pic.size
                    tile = pic.resize((max(1, int(round(sw))), max(1, int(round(sh)))), Image.NEAREST)
                    if st.get('background-repeat') == 'repeat':
                        for ty_ in range(0, max(1, int(ch)), max(1, int(sh))):
                            for tx_ in range(0, max(1, int(cw)), max(1, int(sw))):
                                layer.alpha_composite(tile.crop((0, 0, min(tile.width, int(cw) - tx_), min(tile.height, int(ch) - ty_))), (int(bw + tx_), int(bw + ty_)))
                    else:
                        layer.alpha_composite(tile.crop((0, 0, int(cw), int(ch))), (int(bw), int(bw)))
            if bw:
                bc = color(st['border'].split()[-1]) or (255, 255, 255, 255)
                for t in range(int(bw)): d.rectangle([t, t, w - 1 - t, h - 1 - t], outline=bc)
            if k.tag == 'Label' and k.text:
                f = label_font(st.get('font-family'), int(pxv(st.get('font-size', '18px'), 0) or 18))
                col = color(st.get('color', '#ffffff')) or (255, 255, 255, 255)
                s = k.text.upper() if st.get('text-transform') == 'uppercase' else k.text
                tx0 = bw
                if st.get('text-align') == 'right': tx0 = w - bw - pad_right(st) - d.textlength(s, font=f)
                elif st.get('text-align') == 'center': tx0 = (w - d.textlength(s, font=f)) / 2
                sh = re.match(r'\s*(-?[\d.]+)px\s+(-?[\d.]+)px\s+([\d.]+)px(?:\s+([\d.]+))?\s+(#[0-9a-fA-F]{3,8})', st.get('text-shadow', ''))
                if sh:
                    ox, oy, blur, strength, scol = float(sh.group(1)), float(sh.group(2)), float(sh.group(3)), float(sh.group(4) or 1), color(sh.group(5)) or (0, 0, 0, 255)
                    g = Image.new('RGBA', layer.size, (0, 0, 0, 0))
                    ImageDraw.Draw(g).text((tx0 + ox, bw + oy), s, font=f, fill=scol)
                    if blur > 0: g = g.filter(ImageFilter.GaussianBlur(blur / 2))
                    for _ in range(max(1, int(round(strength)))): layer.alpha_composite(g)
                    d = ImageDraw.Draw(layer)
                else:
                    d.text((tx0 + 2, bw + 2), s, font=f, fill=(0, 0, 0, 255))
                d.text((tx0, bw), s, font=f, fill=col)
            if op < 1:
                layer.putalpha(layer.getchannel('A').point(lambda v: int(v * op)))
            c = getattr(self, 'clip', {}).get(id(k))
            if c:                                   # what the parents clip away is not drawn
                m = Image.new('L', layer.size, 0)
                ImageDraw.Draw(m).rectangle([c[0] - round(x), c[1] - round(y), c[2] - round(x) - 1, c[3] - round(y) - 1], fill=255)
                layer.putalpha(ImageChops.multiply(layer.getchannel('A'), m))
            img.alpha_composite(layer, (int(round(x)), int(round(y))))

    def render(self, W, bg=None):
        """the HUD drawn on a W x 1080 picture (over bg, a path or None for a grey gradient)"""
        if bg:
            b = Image.open(bg).convert('RGBA')
            sc = max(W / b.width, H / b.height)
            b = b.resize((int(b.width * sc + 1), int(b.height * sc + 1)), Image.BILINEAR)
            img = b.crop(((b.width - W) // 2, (b.height - H) // 2, (b.width - W) // 2 + W, (b.height - H) // 2 + H))
        else:
            img = Image.linear_gradient('L').resize((W, H)).point(lambda v: 40 + v // 3).convert('RGBA')
        self.draw(self.layout(W), img)
        return img

    def check(self, W, state_name='', chat_top=600):
        """layout rules (collected while laying out), CS2's own HUD zones, and with --text-fit the Labels' text against their boxes"""
        items = self.layout(W)
        zone_check(self, items, W, state_name, chat_top)
        if self.opts.get('text_fit'): text_fit(self, items, state_name)


# ---------------------------------------------------------------- CS2's own HUD: ours keeps out of its places
TEXT_FIT_SLACK = 2


def text_fit(hud, items, state=''):
    """shown Labels whose text is wider than their box, or whose font is taller than it (--text-fit)"""
    for (k, x, y, w, h, bw, op, st) in items:
        if k.tag != 'Label' or not k.text or op <= 0.01: continue
        size = int(pxv(st.get('font-size', '18px'), 0) or 18)
        f = label_font(st.get('font-family'), size)
        s = k.text.upper() if st.get('text-transform') == 'uppercase' else k.text
        ls = pxv(st.get('letter-spacing', '0px'), 0) or 0
        tw = f.getlength(s) + ls * max(0, len(s) - 1)
        nm = k.id or '.'.join(sorted(k.base))
        room = w - 2 * bw - pad_right(st)
        if tw > room + TEXT_FIT_SLACK:
            hud.problems.append('%s: Label %s is cut off: "%s" needs %d px, its box is %d' % (state or 'layout', nm, s, tw, room))
        if size > h - 2 * bw + TEXT_FIT_SLACK:
            hud.problems.append('%s: Label %s: a %d px font in a %d px high box' % (state or 'layout', nm, size, h - 2 * bw))


def overlap_check(hud, items, pairs, W, state=''):
    """pairs of panel ids that must not overlap where both are shown (opacity > 0)"""
    rect = {}
    for (k, x, y, w, h, bw, op, st) in items:
        if k.id and op > 0.01 and w > 0 and h > 0: rect[k.id] = (x, y, x + w, y + h)
    for a, b in pairs:
        ra, rb = rect.get(a), rect.get(b)
        if not ra or not rb: continue
        if ra[0] < rb[2] and rb[0] < ra[2] and ra[1] < rb[3] and rb[1] < ra[3]:
            hud.problems.append('%s at %d wide: %s (%d,%d-%d,%d) overlaps %s (%d,%d-%d,%d)' % (state or 'layout', W, a, ra[0], ra[1], ra[2], ra[3],
                                                                                         b, rb[0], rb[1], rb[2], rb[3]))


def centre_check(hud, items, W, r, state=''):
    """"_clear_centre": r = no plate, picture or text of the state may stand within r px of the crosshair (the sight itself lies on the
    SightLayer, which is not looked at): a man on foot must see what he aims at"""
    seen = set()
    for it in items:
        if not hud.drawn(it, W): continue
        k, x, y, w, h = it[:5]; t = top_of(hud, k)
        if 'SightLayer' in t.cls or w <= 0 or h <= 0: continue
        dx, dy = max(x - W / 2, 0, W / 2 - x - w), max(y - 540, 0, 540 - y - h)
        if dx * dx + dy * dy < r * r and (t.id or t.tag) not in seen:
            seen.add(t.id or t.tag); hud.problems.append('%s at %d wide: %s stands %d px from the crosshair (at least %d)' % (state or 'layout', W, t.id or t.tag, math.hypot(dx, dy), r))


def word_count(text):
    return len(re.findall(r"[A-Za-z0-9!%+][A-Za-z0-9!%+'./-]*", text or ''))


def words_check(hud, limits, state=''):
    """state texts longer than their word limit ("_max_words")"""
    for k in hud.root.walk():
        if k.id in limits and k.text and word_count(k.text) > limits[k.id]:
            hud.problems.append('%s: %s says "%s": %d words, at most %d' % (state or 'layout', k.id, k.text, word_count(k.text), limits[k.id]))


def cs2_zones(W, chat_top=600):
    """CS2 draws chat, the team counter and the money / health row on top of a custom HUD; the kill feed is drawn under it
    (an opaque panel there hides it: cs2mapTTT, verified 30 Oct 2026), so cover it on purpose or keep clear of it (numbers from
    CS2's hudchat / huddeathnotice / hud styles, 1080 high). Checked at 16:9 and wider; on 4:3 the chat is 40% of the
    screen's width, so long centre lines can reach it there.
    Chat: box x 18-571 (text 28-561); its last few lines always show (up from ~y 934), the whole box (from y 609)
    while someone types: chat_top 600 = typing, 800 = a state where only the last lines matter (e.g. a lobby)."""
    return [('CS2 KILL FEED', W - 430, 72, W, 190),                  # right, margin-top 72, ~36 px a line (3 lines)
            ('CS2 TEAM COUNTER', W / 2 - 360, 0, W / 2 + 360, 66),    # avatars, round time, scores
            ('CS2 MONEY / HEALTH', 0, 1000, W, H),
            ('CS2 CHAT', 0, chat_top, 576, 1010)]


def top_of(hud, k):
    """the HUD piece a panel belongs to: its ancestor straight under the screen panel (or under the top panel)"""
    sc = hud.opts['screen_class']
    has_screen = any(sc in n.cls for n in hud.root.walk())
    while k.parent is not None and k.parent.parent is not None and \
            not (sc in k.parent.cls if has_screen else k.parent is hud.root): k = k.parent
    return k


def zone_check(hud, items, W, state='', chat_top=600):
    rect = {id(it[0]): it[1:5] for it in items}
    for (zn, x0, y0, x1, y1) in cs2_zones(W, chat_top):
        hit = []
        for it in items:
            if not hud.drawn(it, W): continue
            k, x, y, w, h = it[:5]
            c = getattr(hud, 'clip', {}).get(id(k))
            if c: x, y, w, h = max(x, c[0]), max(y, c[1]), min(x + w, c[2]) - max(x, c[0]), min(y + h, c[3]) - max(y, c[1])
            if w <= 0 or h <= 0: continue
            if x < x1 and x + w > x0 and y < y1 and y + h > y0:
                t = top_of(hud, k)
                if t.id and (zn.replace('CS2 ', '').replace(' ', '-').lower(), t.id) in hud.opts.get('covers', ()): continue      # (--covers)
                if t not in hit: hit.append(t)
        for t in hit:
            x, y, w, h = rect.get(id(t), (0, 0, 0, 0))
            nm = t.id or '.'.join(sorted(c for c in t.base if not re.match(r'^L\d+$', c))) or t.tag
            (hud.notes if zn == 'CS2 CHAT' and W < hud.opts.get('chat_note_below', 0) else hud.problems).append('%s at %d wide: %s (%d,%d %dx%d) is under %s' % (state or 'layout', W, nm, x, y, w, h, zn))


def zones_picture(img, W, name, chat_top=600):
    """the picture with CS2's own HUD places marked"""
    im = img.convert('RGB')
    d = ImageDraw.Draw(im, 'RGBA')
    for (zn, x0, y0, x1, y1) in cs2_zones(W, chat_top):
        d.rectangle([x0, y0, x1 - 1, y1 - 1], fill=(255, 255, 255, 46), outline=(255, 255, 255, 220), width=3)
        d.text((x0 + 10, y0 + 6), zn, font=font(22), fill=(255, 255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0, 255))
    im.save(name)


def main(argv=None):
    ap = argparse.ArgumentParser(description='Panorama custom HUD layout check (see the docstring at the top).')
    ap.add_argument('layout', nargs='?')
    ap.add_argument('--addon'); ap.add_argument('--name')
    ap.add_argument('--css'); ap.add_argument('--images'); ap.add_argument('--states'); ap.add_argument('--out')
    ap.add_argument('--bg')
    ap.add_argument('--check-widths', default='1920,2333'); ap.add_argument('--picture-widths', default='1920,2333,1440')
    ap.add_argument('--allow-outside', action='append', default=[]); ap.add_argument('--allow-nosize', action='append', default=[])
    ap.add_argument('--allow-valign', action='store_true')
    ap.add_argument('--label-font', action='append', default=[], help='"Family=file.ttf": the font Labels of that font-family are drawn in')
    ap.add_argument('--glyph-class', default='g%d'); ap.add_argument('--glyph-space', action='store_true'); ap.add_argument('--screen-class', default='Screen')
    ap.add_argument('--css-allow', action='append', default=[], help='a css property seen to load in CS2 that the lint does not know yet')
    ap.add_argument('--no-css-lint', action='store_true')
    ap.add_argument('--text-fit', action='store_true', help='fail a shown Label whose text does not fit its box')
    ap.add_argument('--covers', action='append', default=[], metavar='ZONE=ID', help='a panel that stands over one of CS2\'s own places on purpose, e.g. team-counter=mv_obj '
                    '(opaque, seen in CS2 on 24 Dec 2026: a custom HUD is drawn over the round clock)')
    ap.add_argument('--chat-note-below', type=int, default=0, help='screens narrower than this: a panel under the chat is a NOTE (on 4:3 the chat is 40 %% of the width)')
    ap.add_argument('--overlap-widths', default='1440,1728,1920,2333', help='screen widths for the "_no_overlap" pairs (4:3, 16:10, 16:9, 21:9)')
    a = ap.parse_args(argv)
    if a.addon:
        if not a.name: ap.error('--addon needs --name')
        xml = os.path.join(a.addon, 'panorama/layout/custom_game', a.name + '.xml')
        css = a.css or os.path.join(a.addon, 'panorama/styles/custom_game', a.name + '.css')
        images = a.images or os.path.join(a.addon, 'panorama/images')
    elif a.layout:
        xml, css, images = a.layout, a.css, a.images
    else:
        ap.error('give a layout xml or --addon/--name')
    for lf in a.label_font:
        fam, _, path = lf.partition('=')
        if os.path.exists(path): LABEL_FONTS[fam.strip().lower()] = path
        else: print('hud_check: --label-font file not found, using the stand-in font: ' + path)
    hud = Hud(xml, css, images, dict(allow_outside=a.allow_outside, allow_nosize=a.allow_nosize, allow_valign=a.allow_valign, glyph_space=a.glyph_space,
                                     glyph_class=a.glyph_class, screen_class=a.screen_class, chat_note_below=a.chat_note_below, text_fit=a.text_fit, covers=[tuple(c.split('=')) for c in a.covers]))
    if not a.no_css_lint:
        lp, ln = css_lint(open(hud.css_path, encoding='utf-8').read(), open(xml, encoding='utf-8').read(), a.css_allow)
        hud.problems += ['CSS: ' + p for p in lp]; hud.notes += ln
    states = json.load(open(a.states, encoding='utf-8')) if a.states else {'default': {}}
    cw = [int(v) for v in a.check_widths.split(',') if v]
    pw = [int(v) for v in a.picture_widths.split(',') if v] if a.out else []
    first = True
    for name, st in states.items():
        if name.startswith('_'): continue
        chat = st.get('_chat_top', 600)
        for W in cw:
            hud.reset(); hud.apply(st, states); hud.check(W, name, chat)
        if st.get('_no_overlap'):
            for W in [int(v) for v in a.overlap_widths.split(',') if v]:
                hud.reset(); hud.apply(st, states); overlap_check(hud, hud.layout(W), st['_no_overlap'], W, name)
        if st.get('_clear_centre'):
            for W in cw: hud.reset(); hud.apply(st, states); centre_check(hud, hud.layout(W), W, st['_clear_centre'], name)
        if st.get('_max_words'):
            hud.reset(); hud.apply(st, states); words_check(hud, st['_max_words'], name)
        for W in pw:
            hud.reset(); hud.apply(st, states)
            img = hud.render(W, a.bg)
            img.convert('RGB').save('%s_%s%s.png' % (a.out, name, '' if W == 1920 else '_%d' % W))
            if first and W == pw[0]:
                zones_picture(img, W, a.out + '_cs2.png', chat); first = False
    seen = []
    for p in hud.problems:
        if p not in seen: seen.append(p); print('LAYOUT:', p)
    for n in sorted(set(hud.notes)): print('NOTE:', n)
    print('hud check: %s, %d state(s), %d problem(s)%s' % (os.path.basename(xml), len([s for s in states if not s.startswith('_')]),
                                                        len(seen), (' -> %s_*.png' % a.out) if a.out else ''))
    return 1 if seen else 0


if __name__ == '__main__':
    sys.exit(main())
