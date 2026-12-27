"""The gallery pages of the server shop's looks: SHOP.md (uniforms, tank paints, car colours), GUNS.md (every gun with every skin, side view,
with skin numbers) and WEAPONS.md (the same guns as tall studio pictures).

usage: python shoppages.py            reads shop_looks.json next to it, pictures in img/shop/

shop_looks.json: one line per look: shop id (empty: not sold), name, map, side, model path, skin number and material group, picture,
what it was made from. The uniform pictures are cs2view.py's and fpview.py's, the guns and tanks are drawn with
projects/coldfront-cs2/models/tanks/tankgl.py. No model files here. AI-generated (Claude) for skink52.
"""
import html, json, os

HERE = os.path.dirname(os.path.abspath(__file__))
MAPS = (('monsoon', 'Monsoon'), ('trench', 'Trench Warfare'), ('coldfront', 'Coldfront'), ('cs16', 'The CS 1.6 maps (dust2, train, nuke)'))
SIDE = {'t': 'T', 'ct': 'CT', '': 'both sides'}
COLS = 4
e = html.escape


def sid(r): return '<code>%s</code>' % e(r['id']) if r['id'] else 'not sold'


def write(name, lines):
    open(os.path.join(HERE, name), 'w', encoding='utf-8', newline='\n').write('\n'.join(lines).rstrip() + '\n')
    print(name, os.path.getsize(os.path.join(HERE, name)), 'bytes')


def uniforms(rs):
    out = ['<table>']
    for i in range(0, len(rs), COLS):
        out.append('<tr>')
        for r in rs[i:i + COLS]:
            out.append('<td align="center" valign="bottom"><a href="%s" title="play: the model running"><img src="%s" height="190" alt="%s"></a><br><sub><a href="%s">poses and arms</a></sub><br>'
                       '<b>%s</b><br><sub>%s, %s<br><code>%s</code><br>from: %s</sub></td>' % (r['run'], r['picture'], e(r['name']), r['poses'], e(r['name']), SIDE[r['side']], sid(r), e(r['model'].split('/')[-1]), e(r['made_from']) + ('<br>' + e(r['remark']) if r.get('remark') else '')))
        out.append('</tr>')
    return out + ['</table>', '']


def main():
    looks = json.load(open(os.path.join(HERE, 'shop_looks.json'), encoding='utf-8'))
    of = lambda k, m=None: [r for r in looks if r['kind'] == k and (m is None or m in r['maps'])]
    note = ['The model files are not in this repo. Drawn with our own renderer on the graphics card, not in CS2: light and shine differ in the game.', '']
    out = ['# Shop gallery: uniforms, tank paints, car colours', '',
           'AI-generated (Claude) for skink52. The looks of the warfare maps\' and racers\' shop. The guns: [GUNS.md](GUNS.md). All other player models: [GALLERY.md](GALLERY.md).', '',
           'Click a picture to play the model running. "poses and arms": CS2\'s own poses (crouch walk, look up, look down, head and shoulders), and its first-person arms '
           '(rifle, pistol, knife; weapon not drawn; "CS2 arms": the model keeps those of the game). Under each name: the side, the shop id, the model\'s name, and the Workshop item it was made from. '
           '"not sold": a class soldier of the map.', ''] + note
    maps = [m for m in MAPS if of('uniform', m[0])]
    out += ['**On this page:** ' + ' · '.join(['[%s](#%s)' % (n, m) for m, n in maps] + ['[Tank paints](#tanks)', '[Car colours](#cars)']), '']
    for m, n in maps:
        rs = of('uniform', m)
        out += ['<h2 id="%s">%s</h2>' % (m, n), '']
        if m == 'trench': out += ['The class soldiers of this map are the Battlefield 1 soldiers `bf1_uk_*` and `bf1gw_*` in [GALLERY.md](GALLERY.md).', '']
        for t, q in (('In the shop', [r for r in rs if r['id']]), ('Class soldiers', [r for r in rs if not r['id']])):
            if q: out += ['### %s: %s (%d)' % (n, t.lower(), len(q)), ''] + uniforms(q)
    out += ['<h2 id="tanks">Tank paints (Coldfront)</h2>', '', 'Our own two tanks. The number is the skin number of hull, turret, barrel and roof gun. "not sold": the map gives it by itself.', '', '<table>']
    tk = of('tank')
    for side in ('ct', 't'):
        out.append('<tr>' + ''.join('<td align="center" valign="bottom"><a href="%s"><img src="%s" width="230" alt="%s"></a><br><b>%s</b><br><sub>%s, %s, skin %d</sub></td>'
                                    % (r['picture'], r['picture'], e(r['name']), e(r['name'].split(': ')[1]), SIDE[r['side']], sid(r), r['skin']) for r in tk if r['side'] == side) + '</tr>')
    out += ['</table>', '', '<h2 id="cars">Car colours (the racers)</h2>', '', '| Colour | Shop id | Side |', '|---|---|---|']
    out += ['| %s | `%s` | %s |' % (r['name'].split(': ')[-1], r['id'], SIDE[r['side']]) for r in of('colour')]
    out += ['', '<img src="img/shop/racer_colours.jpg" width="700" alt="The ten car colours on the four cars">', '']
    write('SHOP.md', out)

    maps = [m for m in MAPS if of('gun', m[0])]
    out = ['# Gun gallery: the maps\' own guns and their skins', '',
           'AI-generated (Claude) for skink52. A side view per gun and skin, with the skin number and the shop id. **The same guns as tall studio pictures: [WEAPONS.md](WEAPONS.md).** Uniforms, tanks and car colours: [SHOP.md](SHOP.md). Player models: [GALLERY.md](GALLERY.md).', ''] + note
    out += ['The guns of the three warfare maps were modelled for them; those of the CS 1.6 maps are Counter-Strike 1.6\'s (Valve), converted. The skins are new designs.', '',
            '**On this page:** ' + ' · '.join('[%s](#%s)' % (n, m) for m, n in maps), '']
    for m, n in maps:
        guns = {}
        for r in of('gun', m): guns.setdefault(r['gun'], []).append(r)
        out += ['<h2 id="%s">%s</h2>' % (m, n), '', '<table>']
        single = []
        for g, rs in guns.items():
            cell = lambda r, t: '<td align="center"><a href="%s"><img src="%s" width="220" alt="%s"></a><br><b>%s</b><br><sub>%s</sub></td>' % (r['picture'], r['picture'], e(r['name']), e(t), ('%d: %s' % (r['skin'], sid(r))) if r['skin'] else '0: free')
            if len(rs) == 1: single.append(cell(rs[0], rs[0]['gun_name'])); continue
            out.append('<tr><td colspan="4"><b>%s</b> <sub>%s</sub></td></tr>' % (e(rs[0]['gun_name']), SIDE[rs[0]['side']]))
            out.append('<tr>' + ''.join(cell(r, r['skin_name']) for r in rs) + '</tr>')
        if single: out.append('<tr><td colspan="4"><b>Without skins</b></td></tr>')
        out += ['<tr>' + ''.join(single[i:i + 4]) + '</tr>' for i in range(0, len(single), 4)] + ['</table>', '']
    write('GUNS.md', out)

    out = ['# Weapon gallery', '',
           'AI-generated (Claude) for skink52. A picture of every weapon skin of the shop, transparent, 800 x 1200: click one for the full size. '
           'Under each: the skin, its shop id and its price as delivered (a server can change it). '
           'All guns as issued, with skin numbers: [GUNS.md](GUNS.md). Uniforms, tanks and car colours: [SHOP.md](SHOP.md).', ''] + note
    shown = [m for m in maps if any('portrait' in r for r in of('gun', m[0]))]
    out += ['**On this page:** ' + ' · '.join(['[%s](#%s)' % (n, m) for m, n in shown] + ['[Suggested backgrounds](#backgrounds)', '[Round upgrades (not shop items)](#round-upgrades)']), '']
    for m, n in shown:
        guns = {}
        for r in of('gun', m):
            if 'portrait' in r: guns.setdefault(r['gun'], []).append(r)
        out += ['<h2 id="%s">%s</h2>' % (m, n), '']
        for rs in guns.values():
            both = ' (also on the P2000)' if rs[0]['gun'] == 'cs16_usp' else ''
            out += ['### %s%s' % (e(rs[0]['gun_name'], quote=False), both), '', '<table><tr>' + ''.join(
                '<td align="center"><a href="%s"><img src="%s" width="200" alt="%s"></a><br><b>%s</b><br><sub>%s</sub></td>' % (
                    r['portrait'], r['portrait'], e(r['name']), e(r['skin_name']), '%s · %s' % (sid(r), format(r['price'], ','))) for r in rs) + '</tr></table>', '']
    B = 'img/guns/backgrounds/'; pic = lambda f, w, t, sub: '<td align="center"><a href="%s"><img src="%s" width="%d" alt="%s"></a><br><sub>%s</sub></td>' % (B + f, B + f, w, e(t), e(sub))
    out += ['<h2 id="backgrounds">Suggested backgrounds</h2>', '', 'One scene per set, in the light of the gun pictures. Lay a gun on the tall one at full height, no offset. These are small previews; the full sizes '
            '(2880 x 4320 and 7680 x 4320) come with the pictures for the server\'s shop.', '', '<table><tr>' + pic('example_gold.jpg', 260, 'A gold gun on the jungle background', 'Type 56, Gold')
            + pic('example_camo.jpg', 260, 'A camouflaged gun on the woodland background', 'Lee-Enfield, Woodland camo') + pic('example_white.jpg', 260, 'A white gun on the blizzard background', 'G3A3, Arctic camo') + '</tr></table>', '', '<table>']
    for m, t in (('monsoon', 'Monsoon: jungle with an Apache'), ('trench', 'Trench Warfare: broken wood with biplanes'), ('coldfront', 'Coldfront: blizzard with a tank'), ('cs16', 'CS 1.6 maps: sandstone yard')):
        out.append('<tr>' + pic(m + '_tall.jpg', 180, t, t) + pic(m + '_wide.jpg', 480, t + ', wide', 'wide') + '</tr>')
    out += ['</table>', '', 'Credits: AH-64E Apache "Guardian" by [Jeyhun1985](https://sketchfab.com/Jeyhun1985) and Spad S VII by manilov.ap, both CC BY 4.0; some trees, palms and crates are Counter-Strike 2\'s (Valve).', '']
    up = [r for r in looks if 'round_upgrade' in r]
    out += ['<h2 id="round-upgrades">Round upgrades (not shop items)</h2>', '', 'Better guns that a player earns or buys with round points inside a round; they are gone afterwards and do not belong in the server\'s shop.', '', '<table>']
    out += ['<tr>' + ''.join('<td align="center"><a href="%s"><img src="%s" width="140" alt="%s"></a><br><b>%s</b><br><sub>%s<br>%s</sub></td>' % (
        r['upgrade_picture'], r['upgrade_picture'], e(r['gun_name']), e(r['gun_name']), dict(MAPS)[r['maps'][0]], e(r['round_upgrade'])) for r in up[i:i + 6]) + '</tr>' for i in range(0, len(up), 6)] + ['</table>', '']
    write('WEAPONS.md', out)


if __name__ == '__main__': main()
