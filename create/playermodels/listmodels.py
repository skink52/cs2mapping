"""The list of every converted model: catalog entries with chosen=true + their reports -> MODELS.md.

usage: python3 -I listmodels.py <catalog.json> [out.md]      (default: MODELS.md next to the catalog)

One row per model: a picture in CS2's pose, CS2 model path (what SetModel takes), name, batch, source workshop item and author,
triangles, compile result, warnings. Re-run after every batch.

Pictures: img/<slug>.jpg next to the catalog (front and three-quarter view, ~8 KB), cut from the converter's
<work>/preview/<slug>_posed.png; made again when the preview is newer. A model without a preview keeps the picture it has.

Also writes GALLERY.md (the browsing page: a picture grid, A-Z with a letter bar, fun skins first) and img/poses/<slug>.jpg
(the front view in each still pose, cut from <work>/preview/<slug>_poses.png; a gallery picture links to it), with the model's own
first-person arms under them when fpview.py has drawn them (<work>/preview/<slug>_fp.png).
"""
import html, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fetch, relink

PIC_H = 220           # picture height (pixels)
POSE_H = 260          # pose strip height
POSE_NAMES = ('shooting', 'run', 'crouch', 'arms up', 'knife', 'twist')   # poses.pose_sheet's tile order (3 tiles a row, 2 views a tile)
CAP = 16              # caption height
FP_NAMES = ('rifle', 'pistol', 'knife')     # fpview.py's tiles
GALLERY_COLS = 5
PACK_COLS = 3              # PACKGALLERY: a franchise's cards in at most 3 columns (skink52 19 Dec 2026)
PAGE_BYTES = 400000        # GitHub renders a markdown file only up to a few hundred KB
STOCK = {l.strip() for l in open(os.path.join(HERE, 'stock_arms.txt'), encoding='utf-8') if l.strip() and not l.startswith('#')}   # models on CS2's own first-person arms


def link(it):
    """the source page: the Workshop item, or a catalog item's own url (an FBX import)"""
    if it.get('url'): return it['url']
    return '' if str(it['id']) == '0' else 'https://steamcommunity.com/sharedfiles/filedetails/?id=%s' % it['id']   # id 0: an export with no page


def picture(slug, previews, img_dir):
    """img/<slug>.jpg from the posed preview (3 views side by side on a flat background, a caption line on top): the front and
    three-quarter views, each cropped to the model, side by side. Returns the path relative to MODELS.md, or ''."""
    out = os.path.join(img_dir, slug + '.jpg')
    src = os.path.join(previews, slug + '_posed.png')
    if os.path.exists(src) and (not os.path.exists(out) or os.path.getmtime(src) > os.path.getmtime(out)):
        from PIL import Image, ImageChops
        im = Image.open(src).convert('RGB')
        w, h = im.size
        bg = im.getpixel((w - 2, h - 2))
        panels = []
        for k in (0, 2):                                     # front, three-quarter
            p = im.crop((k * w // 3, 24, (k + 1) * w // 3, h))
            box = ImageChops.difference(p, Image.new('RGB', p.size, bg)).convert('L').point(lambda v: 255 if v > 12 else 0).getbbox()
            if box: p = p.crop((max(0, box[0] - 6), max(0, box[1] - 6), min(p.width, box[2] + 6), min(p.height, box[3] + 6)))
            panels.append(p.resize((max(1, round(p.width * PIC_H / p.height)), PIC_H), Image.LANCZOS))
        pic = Image.new('RGB', (sum(p.width for p in panels) + 4, PIC_H), bg)
        x = 0
        for p in panels: pic.paste(p, (x, 0)); x += p.width + 4
        os.makedirs(img_dir, exist_ok=True)
        pic.save(out, quality=80, optimize=True)
    return 'img/%s.jpg' % slug if os.path.exists(out) else ''


def pose_strip(slug, previews, img_dir):
    """img/poses/<slug>.jpg: the front view of every pose in the pose sheet, side by side, captioned. Returns the path or ''."""
    out = os.path.join(img_dir, 'poses', slug + '.jpg')
    src = os.path.join(previews, slug + '_poses.png')
    if os.path.exists(src) and (not os.path.exists(out) or os.path.getmtime(src) > os.path.getmtime(out)):
        from PIL import Image, ImageChops, ImageDraw
        im = Image.open(src).convert('RGB')
        tw, th = im.width // 3, 520                          # a tile: two views, the front one on the left, label on top
        vw = tw // 2
        views = [im.crop(((k % 3) * tw, (k // 3) * th + 22, (k % 3) * tw + vw, (k // 3 + 1) * th)) for k in range(len(POSE_NAMES))]
        bg = views[0].getpixel((vw - 2, 2))
        box = None
        for v in views:                                      # one crop for all poses, so they line up
            b = ImageChops.difference(v, Image.new('RGB', v.size, bg)).convert('L').point(lambda x: 255 if x > 12 else 0).getbbox()
            if b: box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3]))
        box = box or (0, 0, vw, th - 22)
        box = (max(0, box[0] - 6), max(0, box[1] - 6), min(vw, box[2] + 6), min(th - 22, box[3] + 6))
        cap = CAP
        k = POSE_H / (box[3] - box[1])
        pw = max(1, round((box[2] - box[0]) * k))
        strip = Image.new('RGB', (pw * len(views) + 4 * (len(views) - 1), POSE_H + cap), bg)
        d = ImageDraw.Draw(strip)
        for i, (v, n) in enumerate(zip(views, POSE_NAMES)):
            x = i * (pw + 4)
            strip.paste(v.crop(box).resize((pw, POSE_H), Image.LANCZOS), (x, cap))
            d.text((x + 4, 2), n, fill=(220, 220, 220))
        os.makedirs(os.path.dirname(out), exist_ok=True)
        strip.save(out, quality=78, optimize=True)
    first_person(os.path.join(previews, slug + '_fp.png'), out, slug in STOCK)
    return 'img/poses/%s.jpg' % slug if os.path.exists(out) else ''


SITE = os.environ.get('PM_SITE', r'C:\source1\playermodels\compare\site\shadow')    # cs2view CS2VIEW_SITE=1 + fpview output (the shipped build)


def site_pic(slug, img_dir):
    """img/<slug>.gif: the shipped build running (cs2view's <slug>_run.gif), the gallery grid's picture (skink52 16 Dec 2026: "running
    gifs as the preview"). '' when cs2view has not drawn it."""
    import shutil
    src, out = os.path.join(SITE, slug + '_run.gif'), os.path.join(img_dir, slug + '.gif')
    if not os.path.exists(src): return ''
    if not os.path.exists(out) or os.path.getmtime(src) > os.path.getmtime(out):
        os.makedirs(img_dir, exist_ok=True); shutil.copyfile(src, out)
    return 'img/%s.gif' % slug


def still(gif):
    """img/<slug>.jpg: the first frame of the running GIF, the gallery's picture (skink52 19 Dec 2026: the page was too heavy for some
    PCs: every running GIF stays decoded in memory; the gallery shows stills and a click plays the GIF). '' without a GIF."""
    from PIL import Image
    if not gif: return ''
    src = os.path.join(os.path.dirname(os.path.abspath(__file__)), gif); out = src[:-4] + '.jpg'
    if not os.path.exists(out) or os.path.getmtime(src) > os.path.getmtime(out):
        im = Image.open(src); im.seek(0); im = im.convert('RGB'); im.thumbnail((10000, 130)); im.save(out, quality=82, optimize=True)
    return gif[:-4] + '.jpg'


def site_poses(slug, img_dir):
    """img/poses/<slug>.jpg: the shipped build in CS2's poses (cs2view's <slug>_strip.jpg) with its first-person row under it"""
    from PIL import Image
    src, out = os.path.join(SITE, slug + '_strip.jpg'), os.path.join(img_dir, 'poses', slug + '.jpg')
    if not os.path.exists(src): return ''
    if not os.path.exists(out) or os.path.getmtime(src) > os.path.getmtime(out):
        im = Image.open(src).convert('RGB')
        im = im.resize((round(im.width * POSE_H / im.height), POSE_H), Image.LANCZOS)
        strip = Image.new('RGB', (im.width, POSE_H + CAP), im.getpixel((1, 1))); strip.paste(im, (0, CAP))
        os.makedirs(os.path.dirname(out), exist_ok=True); strip.save(out, quality=80, optimize=True)
    first_person(os.path.join(SITE, slug + '_fp.png'), out, slug in STOCK)
    return 'img/poses/%s.jpg' % slug


def first_person(src, out, stock=False):
    """adds the first-person row under a pose strip (the strip's own height is fixed, so a newer row replaces the old one)"""
    if not (os.path.exists(src) and os.path.exists(out)): return
    from PIL import Image, ImageDraw
    strip = Image.open(out)
    if strip.height > POSE_H + CAP and os.path.getmtime(src) <= os.path.getmtime(out): return
    strip, fp = strip.convert('RGB').crop((0, 0, strip.width, POSE_H + CAP)), Image.open(src).convert('RGB')
    new = Image.new('RGB', (max(strip.width, fp.width), strip.height + 4 + CAP + fp.height), (46, 50, 58))
    new.paste(strip, (0, 0)); new.paste(fp, (0, strip.height + 4 + CAP))
    d = ImageDraw.Draw(new); d.line((0, strip.height + 1, new.width, strip.height + 1), fill=(90, 95, 105))
    for i, n in enumerate(FP_NAMES): d.text((i * (fp.width + 4) // len(FP_NAMES) + 4, strip.height + 6), ('first person, CS2 arms: ' if stock else 'first person: ') + n, fill=(220, 220, 220))
    new.save(out, quality=82, optimize=True)


def gallery_all(out_dir, pages):
    """GitHub truncates even a 205 KB page with 5101 individual img tags.
    Group the existing JPEGs in self-contained SVG sheets. Each sheet links
    back to the exact section of the numbered gallery it came from."""
    import base64
    from pathlib import Path
    root = Path(out_dir)
    sheets = root / 'img' / 'gallery'
    sheets.mkdir(parents=True, exist_ok=True)
    seen, used, sections = set(), set(), {}
    for file, headings in pages:
        text = (root / 'pages' / file).read_text(encoding='utf-8')
        for heading, anchor in headings:
            section = text.split('<h2 id="%s">' % anchor, 1)[1].split('<h2 ', 1)[0]
            models = []
            for src, slug in re.findall(r'<img src="../(img/[^"]+)" height="130" alt="([^"]+)">', section):
                if slug in seen: continue  # fun skins also appear in A-Z
                seen.add(slug)
                models.append((src, slug))
            if not models: continue
            name = heading.split(' (part ')[0]
            sections.setdefault(name, []).append(('pages/%s#%s' % (file, anchor), models))

    jump = lambda name: name.lower().replace(' ', '-')
    lines = ['# All player models', '',
             '**[Open the searchable gallery with full cards](https://1vork.github.io/cs2mapping/)** (hosted by 1VORK). Click a picture there to visit its Workshop page or original source.', '',
             'Browse %s models on one page. Fun skins appear first and are listed once. '
             'Click a group to open its [full cards](GALLERY.md) with running previews, poses, arms and Workshop links.' % format(len(seen), ','),
             '', ' · '.join('[%s](#%s)' % (h, jump(h)) for h in sections), '']
    cols, width, height = 5, 86, 164
    for name, parts in sections.items():
        lines += ['## ' + name, '', '%d models · [Back to top](#all-player-models)' % sum(len(cs) for _, cs in parts), '']
        for link, models in parts:
            for start in range(0, len(models), cols * 12):
                batch = models[start:start + cols * 12]
                w, h = cols * width, ((len(batch) + cols - 1) // cols) * height
                svg = ['<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
                       'width="%d" height="%d" viewBox="0 0 %d %d">' % (w, h, w, h),
                       '<rect width="100%" height="100%" fill="#161b22"/>',
                       '<g fill="#c9d1d9" font-family="sans-serif" font-size="10" text-anchor="middle">']
                for i, (src, slug) in enumerate(batch):
                    x, y = i % cols * width, i // cols * height
                    data = base64.b64encode((root / src).read_bytes()).decode('ascii')
                    svg.append('<image x="%d" y="%d" width="%d" height="130" preserveAspectRatio="xMidYMid meet" '
                               'xlink:href="data:image/jpeg;base64,%s"/>' % (x + 2, y + 3, width - 4, data))
                    labels = [slug] if len(slug) <= 16 else [slug[:len(slug)//2], slug[len(slug)//2:]]
                    for j, label in enumerate(labels):
                        svg.append('<text x="%d" y="%d" textLength="%d" lengthAdjust="spacingAndGlyphs">%s</text>' %
                                   (x + width // 2, y + 146 + j * 11, min(len(label) * 5, width - 6), html.escape(label)))
                svg += ['</g>', '</svg>', '']
                sheet = sheets / ('%s-%02d.svg' % (link.split('#')[1], start // (cols * 12) + 1))
                sheet.write_text('\n'.join(svg), encoding='utf-8', newline='\n')
                used.add(sheet)
                lines.append('[![%s](img/gallery/%s)](%s)' % (', '.join(s for _, s in batch), sheet.name, link))
        lines.append('')
    (root / 'GALLERYALL.md').write_text('\n'.join(lines), encoding='utf-8', newline='\n')
    for old in sheets.glob('*.svg'):
        if old not in used and re.fullmatch(r'(?:fun-skins|other|[a-z])(?:-\d+)?-\d+\.svg', old.name): old.unlink()


def gallery(cards, out_dir, n_models):
    """GALLERY.md: a picture grid to browse by eye. cards: dicts with name, slug, id, pic, poses, fun, warn, dupes"""
    def letter(c):
        ch = next((x for x in c['name'].upper() if x.isalnum()), '#')
        return ch if 'A' <= ch <= 'Z' else '#'

    def grid(cs, cols=GALLERY_COLS):
        rows = ['<table>']
        for i in range(0, len(cs), cols):
            rows.append('<tr>')
            for c in cs[i:i + cols]:
                st = still(c['pic']) if c['pic'].endswith('.gif') else c['pic']
                img = '<a href="%s" title="play: the model running"><img src="%s" height="130" alt="%s"></a>' % (c['pic'], st, c['slug']) if c['pic'] else '(no picture)'
                if c['poses']: img += '<br><sub><a href="%s">poses and arms</a></sub>' % c['poses']
                tags = []
                if c['fun']: tags.append('fun')
                if c['dupes']: tags.append('similar: ' + ', '.join(c['dupes']))
                elif c['warn']: tags.append('fit warning')
                nm = '<a href="%s"><b>%s</b></a>' % (c['url'], html.escape(c['name'])) if c['url'] else '<b>%s</b>' % html.escape(c['name'])
                rows.append('<td align="center" valign="bottom">%s<br>%s<br><sub>by %s<br><code>%s</code>%s</sub></td>' % (
                    img, nm, html.escape(c['author']), c['slug'], ('<br>' + html.escape('; '.join(tags))) if tags else ''))
            rows.append('</tr>')
        return rows + ['</table>', '']

    for c in cards: c['name'] = re.sub(r'^\[[^\]]*\]\s*', '', c['name'])   # an author's tag ("[K] Deadpool") is not part of the name
    cards = sorted(cards, key=lambda c: (c['name'].lower(), c['slug']))

    # GitHub stops rendering a markdown file past a few hundred KB (skink52 19 Dec 2026: GALLERY.md at 2.8 MB showed nothing), so each
    # gallery is an index page plus numbered pages of at most PAGE_BYTES; a section too big for one page is cut into parts.
    def card_units(cs, cols=GALLERY_COLS):
        """cards -> grid chunks small enough to share a page (~600 bytes a card), each a whole number of rows"""
        per = max(cols, (PAGE_BYTES - 40000) // 600 // cols * cols)
        return [grid(cs[i:i + per], cols) for i in range(0, len(cs), per)] or [grid([], cols)]

    def write_pages(stem, title, intro, sections, index_extra, index=True):
        """sections: (heading, anchor, extra lines, units: lists of lines kept whole, or (list entry, lines) to be listed under the heading). Writes pages/<stem>1.md.. and, with index, <stem>.md.
        A section too big for one page is cut between units into parts. Returns [(file, [(heading, anchor)])]."""
        size_of = lambda ls: sum(len(l.encode('utf-8')) + 1 for l in ls)
        pieces = []
        for head, anc, extra, units in sections:
            chunks, cur, n = [], [], size_of(extra) + 300
            for u in units:
                u = u if isinstance(u, tuple) else (None, u)
                if cur and n + size_of(u[1]) > PAGE_BYTES - 30000: chunks.append(cur); cur, n = [], 300
                cur.append(u); n += size_of(u[1]) + (len(u[0]) + 1 if u[0] else 0)
            chunks.append(cur)
            for j, ch in enumerate(chunks):
                h, an = (head, anc) if len(chunks) == 1 else ('%s (part %d of %d)' % (head, j + 1, len(chunks)), '%s-%d' % (anc, j + 1))
                toc = [e for e, _ in ch if e]                # the entries in this part only, so every link stays on its page
                body = ['<h2 id="%s">%s</h2>' % (an, html.escape(h, quote=False)), ''] + (extra if j == 0 else []) + (toc + [''] if toc else []) + [l for _, u in ch for l in u]
                pieces.append((h, an, body))
        pages, cur, size = [], [], 0
        for pc in pieces:
            n = sum(len(l.encode('utf-8')) + 1 for l in pc[2]) + 2 * len(pc[0].encode('utf-8')) + 120   # + its link at the top and 'top of page'
            if cur and size + n > PAGE_BYTES - 30000: pages.append(cur); cur, size = [], 0   # room for the ../ the links gain
            cur.append(pc); size += n
        if cur: pages.append(cur)
        files = ['%s%d.md' % (stem, i + 1) for i in range(len(pages))]
        os.makedirs(os.path.join(out_dir, 'pages'), exist_ok=True)
        for i, pg in enumerate(pages):
            nav = ' · '.join(x for x in ('[previous page](%s)' % files[i - 1] if i else '', '[index](../%s.md)' % stem,
                                          '[next page](%s)' % files[i + 1] if i + 1 < len(pages) else '') if x)
            txt = ['# %s, page %d of %d' % (title, i + 1, len(pages)), '', '%s: %s to %s. %s' % (nav, pg[0][0], pg[-1][0], intro), '',
                   '**On this page:**', ''] + ['- <a href="#%s">%s</a>' % (an, html.escape(h, quote=False)) for h, an, _ in pg] + ['']
            for h, an, body in pg: txt += body + ['[top of page](#%s)' % re.sub(r'[^a-z0-9 -]', '', txt[0][2:].lower()).replace(' ', '-'), '']
            txt += [nav, '']
            body = relink.relink('\n'.join(txt), '../', skip=set(files) | {'../%s.md' % stem})   # pages/ is one folder down
            open(os.path.join(out_dir, 'pages', files[i]), 'w', encoding='utf-8', newline='\n').write(body + '\n')
        for f in os.listdir(os.path.join(out_dir, 'pages')):                 # pages left over from a longer run
            m = re.fullmatch(re.escape(stem) + r'(\d+)\.md', f)
            if m and int(m.group(1)) > len(pages): os.remove(os.path.join(out_dir, 'pages', f))
        out_pages = [(files[i], [(h, an) for h, an, _ in pg]) for i, pg in enumerate(pages)]
        if not index: return out_pages
        idx = ['# %s' % title, '', intro, ''] + index_extra + ['## Pages', '']
        for i, pg in enumerate(pages):
            idx.append('- **[Page %d](pages/%s)**: %s' % (i + 1, files[i], ' · '.join('[%s](pages/%s#%s)' % (h.replace('[', '(').replace(']', ')'), files[i], an) for h, an, _ in pg)))
        open(os.path.join(out_dir, stem + '.md'), 'w', encoding='utf-8', newline='\n').write('\n'.join(idx) + '\n')
        print('%s.md: %d pages' % (stem, len(pages)))
        return out_pages

    letters = sorted({letter(c) for c in cards}, key=lambda x: (x == '#', x))
    intro = ('Click a picture to play the model running; "poses and arms" shows it in CS2\'s own poses (rifle idle, crouch walk, in air, '
             'look up, look down; then close-ups of the head and shoulders) and its first-person arms (rifle, pistol, knife; weapon not drawn; '
             '"CS2 arms": the model keeps those of the game); click a name for its Workshop page (the Workshop author is under it).')
    notes = ['**[All models with full details](https://1vork.github.io/cs2mapping/)** (hosted by 1VORK) · [Thumbnail gallery on GitHub](GALLERYALL.md)', '',
             '%d GMod player models converted for CS2, A to Z, each shown as a still (the pages stay light). The full table (model paths, '
             'triangles, warnings, batches) is [MODELS.md](MODELS.md); the same cards by Workshop pack are [PACKGALLERY.md](PACKGALLERY.md). '
             'Generated by `listmodels.py`.' % n_models, '',
             '"fun": a cartoon or joke model (kept rigid). "similar": another model of the same character is in the list (both kept). '
             '"fit warning": see its row in MODELS.md.', '',
             'Models with physics (hair, tails, capes, coats on jiggle bones) are shown in a stress test: they run up to full speed (250 u/s), '
             'stop dead and spin round on the spot. That is about the hardest jolt they will get in normal play, so the snap and swing you see '
             'there is the most to expect in game; ordinary movement is gentler.', '']
    secs = [('Fun skins', 'fun-skins', [], card_units([c for c in cards if c['fun']]))] + \
           [('Other' if x == '#' else x, 'other' if x == '#' else x.lower(), [], card_units([c for c in cards if letter(c) == x])) for x in letters]
    pages = write_pages('GALLERY', 'Player model gallery', intro, secs, notes)

    gallery_all(out_dir, pages)

    # PACKGALLERY: the same cards by franchise, then Workshop pack (skink52 19 Dec 2026: GitHub markdown cannot sort, so a second gallery;
    # "lump the League of Legends packs under one header"). The franchise of each pack is in packgroups.json (pack id -> franchise;
    # sorted by hand-checked AI review); a pack not in it goes under "Unsorted".
    groups = {}
    gp = os.path.join(out_dir, 'packgroups.json')
    if os.path.exists(gp): groups = json.load(open(gp, encoding='utf-8'))
    # models with no Workshop item (id 0: game rips such as the League of Legends models, Fortnite exports) are one "pack" per game,
    # from their title ("League of Legends - Ahri"); otherwise every id-0 model would land in one pack named after the first of them
    src = lambda c: (c['title'].split(' - ', 1)[0].strip() if ' - ' in c['title'] else c['title'].strip())
    pkey = lambda c: 'src-' + re.sub(r'[^a-z0-9]+', '-', src(c).lower()).strip('-') if str(c['id']) == '0' else str(c['id'])
    packs = {}
    for c in cards: packs.setdefault(pkey(c), []).append(c)
    def ptitle(k):
        if k.startswith('src-'): return '%s: game models' % src(packs[k][0])
        return re.sub(r'^\[[^\]]*\]\s*', '', packs[k][0]['title']).strip() or k
    LAST = ('Real people', 'Mixed', 'Original and generic', 'Unsorted')
    fr = {}
    for k in packs: fr.setdefault(groups.get(k) or (src(packs[k][0]) if k.startswith('src-') else 'Unsorted'), []).append(k)
    forder = sorted(fr, key=lambda f: (f in LAST, LAST.index(f) if f in LAST else 0, re.sub(r'^the\s+', '', f.lower())))
    fanchor = lambda f: 'f-' + (re.sub(r'[^a-z0-9]+', '-', f.lower()).strip('-') or 'x')
    secs = []
    for f in forder:
        ks = sorted(fr[f], key=lambda k: (ptitle(k).lower(), k)); n = sum(len(packs[k]) for k in ks)
        # one grid for the whole franchise, packs A to Z within it (skink52 19 Dec 2026: no pack headings or lists, every card says it all)
        units = card_units([c for k in ks for c in packs[k]], PACK_COLS)
        extra = []
        secs.append(('%s (%d)' % (f, n), fanchor(f), extra, units))
    pg = write_pages('PACKGALLERY', 'Player model gallery by pack', intro, secs, [], index=False)
    where = {}                                       # franchise anchor -> (page, anchor of its first part)
    for fname, hs in pg:
        for h, an in hs: where.setdefault(an.rsplit('-', 1)[0] if '(part ' in h else an, (fname, an))
    idx = ['# Player model gallery by pack', '',
           '%d models from %d Workshop packs, grouped by franchise (A to Z; real people, mixed, original and generic packs last), then pack A to Z. '
           'The same cards A to Z by model are [GALLERY.md](GALLERY.md). %s Generated by `listmodels.py`.' % (len(cards), len(packs), intro), '',
           '| franchise | packs | models |', '|---|---:|---:|']
    for f in forder:
        first, anc = where[fanchor(f)]
        idx.append('| [%s](pages/%s#%s) | %d | %d |' % (f.replace('|', '/'), first, anc, len(fr[f]), sum(len(packs[k]) for k in fr[f])))
    idx += ['', '## Pages', ''] + ['- [Page %d](pages/%s): %s to %s' % (i + 1, fname, hs[0][0], hs[-1][0]) for i, (fname, hs) in enumerate(pg)]
    open(os.path.join(out_dir, 'PACKGALLERY.md'), 'w', encoding='utf-8', newline='\n').write('\n'.join(idx) + '\n')
    print('PACKGALLERY.md: %d packs in %d franchises' % (len(packs), len(fr)))

def main():
    cat_path = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(cat_path)), 'MODELS.md')
    cat = json.load(open(cat_path, encoding='utf-8'))
    p = fetch.paths(cat)
    img_dir = os.path.join(os.path.dirname(os.path.abspath(out)), 'img')
    rows, n_ok, n_warn, cards = [], 0, 0, []
    for it in cat['items']:
        if not it.get('chosen'): continue
        rp = os.path.join(p['work'], 'reports', it['slug'] + '.json')
        r = json.load(open(rp, encoding='utf-8')) if os.path.exists(rp) else {}
        comp = r.get('compile', {})
        status = 'not converted yet' if not r else ('compiled' if comp.get('ok') else 'compile FAILED' if comp else 'converted, not compiled')
        warn = '; '.join(r.get('warnings', []))
        if it.get('possible_dupes'): warn = '; '.join(x for x in (warn, 'possible duplicate of ' + ', '.join('`%s`' % d for d in it['possible_dupes'])) if x)
        stand = [m['source'] for m in r.get('materials', []) if m.get('standin') or m.get('glass') or m.get('flat')]
        if comp.get('ok'): n_ok += 1
        if warn: n_warn += 1
        pic = site_pic(it['slug'], img_dir) or picture(it['slug'], os.path.join(p['work'], 'preview'), img_dir)
        cards.append({'name': it.get('name', it['slug']), 'slug': it['slug'], 'id': it['id'], 'title': it.get('title') or it['slug'], 'url': link(it), 'pic': pic, 'fun': it.get('fun'), 'author': it['author'],
                      'poses': site_poses(it['slug'], img_dir) or pose_strip(it['slug'], os.path.join(p['work'], 'preview'), img_dir), 'warn': bool(r.get('warnings')),
                      'dupes': it.get('possible_dupes', [])})
        pic = ('<a href="%s"><img src="%s" height="110" alt="%s"></a>' % (pic, still(pic), it['slug']) if pic.endswith('.gif') else
               '<img src="%s" height="110" alt="%s">' % (pic, it['slug'])) if pic else ''      # a still; click plays the GIF
        src_cell = ('[%s](%s)' % (it['title'].replace('|', '/'), link(it))) if link(it) else it['title'].replace('|', '/')
        rows.append('| %d | %s | `models/player/gmod/%s/%s.vmdl` | %s | %s by %s | %s | %s | %s |' % (
            it.get('batch', 0), pic, it['slug'], it['slug'], it.get('name', it['slug']), src_cell, it['author'],
            r.get('triangles', ''), status, (('**WARN** ' + warn) if warn else '') + (('; ' if warn else '') + 'stand-in/glass: ' + ', '.join(stand) if stand else '')))
    rows.sort(key=lambda r: (int(r.split('|')[1]), r.split('|')[3]))
    # MODELS.md is an index over numbered pages (MODELS1.md..), at most PAGE_BYTES each: GitHub shows only "View raw" for a 2.3 MB table
    d = os.path.dirname(os.path.abspath(out)); stem = os.path.splitext(os.path.basename(out))[0]
    head = ['| batch | picture | CS2 model | name | workshop item | tris | status | notes |', '|---|---|---|---|---|---|---|---|']
    pages, cur, size = [], [], 0
    for r in rows:
        n = len(r.encode('utf-8')) + 1
        if cur and size + n > PAGE_BYTES - 30000: pages.append(cur); cur, size = [], 0
        cur.append(r); size += n
    if cur: pages.append(cur)
    batch = lambda r: int(r.split('|')[1])
    files = ['%s%d.md' % (stem, i + 1) for i in range(len(pages))]
    span = lambda pg: 'batch %d' % batch(pg[0]) if batch(pg[0]) == batch(pg[-1]) else 'batches %d to %d' % (batch(pg[0]), batch(pg[-1]))
    for i, pg in enumerate(pages):
        nav = ' · '.join(x for x in ('[previous page](%s)' % files[i - 1] if i else '', '[index](../%s.md)' % stem,
                                      '[next page](%s)' % files[i + 1] if i + 1 < len(pages) else '') if x)
        txt = ['# Converted player models, page %d of %d' % (i + 1, len(pages)), '', '%s: %s, %d models. Click a picture to play the model running.' % (nav, span(pg), len(pg)), ''] + head + pg + ['', nav, '']
        os.makedirs(os.path.join(d, 'pages'), exist_ok=True)
        open(os.path.join(d, 'pages', files[i]), 'w', encoding='utf-8', newline='\n').write(relink.relink('\n'.join(txt), '../', skip=set(files) | {'../%s.md' % stem}) + '\n')
    for f in os.listdir(os.path.join(d, 'pages')):
        m = re.fullmatch(re.escape(stem) + r'(\d+)\.md', f)
        if m and int(m.group(1)) > len(pages): os.remove(os.path.join(d, 'pages', f))
    txt = ['# Converted player models', '',
           'Every GMod player model converted by this toolkit (generated by `listmodels.py` from `catalog.json` and the reports; re-run after a batch).',
           'Addon: `gmod_playermodels` (content: `csgo_addons/gmod_playermodels`). In a map: a hidden `prop_dynamic` of the model so it is precached, then',
           '`pawn.SetModel("<model>")`. Rights: local testing only unless the author agrees (see [the guide](../../docs/creation/gmod-playermodels.md#rights)).',
           '', 'To browse by picture, see [GALLERY.md](GALLERY.md) (A to Z) or [PACKGALLERY.md](PACKGALLERY.md) (by Workshop pack).', '',
           '%d models, %d compiled, %d with fit warnings. Per-batch notes: %s.' % (len(rows), n_ok, n_warn, ', '.join('[%s](batches/%s)' % (f[:-3], f) for f in sorted((x for x in os.listdir(os.path.join(d, 'batches')) if re.match(r'BATCH\d+\.md$', x)), key=lambda x: int(re.sub(r'\D', '', x))))), '',
           "Each picture is the converted model in CS2's own pose (skinned to the agent skeleton the game animates); click it to play the model running. "
           'The table (batch, picture, CS2 model path, name, Workshop item, triangles, status, notes) is split into pages GitHub can show, in batch order:', '']
    txt += ['- **[Page %d](pages/%s)**: %s, %d models' % (i + 1, files[i], span(pg), len(pg)) for i, pg in enumerate(pages)]
    open(out, 'w', encoding='utf-8', newline='\n').write('\n'.join(txt) + '\n')
    print('%s: %d models' % (out, len(rows)))
    gallery(cards, os.path.dirname(os.path.abspath(out)), len(rows))


if __name__ == '__main__':
    main()
