"""notices.py: what hangs on the walls inside the houses: menu, calendar, price list, eye chart, timetable, border notice, plan of the town ... sixteen papers painted here on one picture.

  python tools/gen/notices.py [preview.jpg]      writes D:/work/warfare3/own/notices/out (addon form), which tools/own_addon.py stages. Without it town_rooms.py hangs none
One picture and one material for all of them: one draw call a house. CELL says where each one is and how large it hangs. Every name, price and rule on them is invented; the plan of the town is
drawn from the layout. Not seen in CS2. AI-generated (Claude) for skink52."""
import json, math, os, random, sys
OUT = os.environ.get('COLDFRONT_WORK', 'D:/work/warfare3') + '/own/notices/out'; NAME = 'materials/coldfront/props/cf_notices'; SIZE, N = 2048, 4
VMAT = '''// AI-generated (Claude) for skink52
Layer0
{
	shader "csgo_complex.vfx"
	TextureColor "%s_color.png"
	TextureRoughness "[0.850000 0.850000 0.850000 0.000000]"
	g_vColorTint "[1.000000 1.000000 1.000000 0.000000]"
	g_flModelTintAmount "0.000"
	g_bFogEnabled "1"
	SystemAttributes
	{
		PhysicsSurfaceProperties "paper"
	}
}
''' % NAME
# name: (column, row, width, height in units on the wall)
CELL = {'menu': (0, 0, 20, 28), 'calendar': (1, 0, 15, 21), 'bread': (2, 0, 24, 32), 'eyes': (3, 0, 16, 30), 'doctor': (0, 1, 24, 18), 'border': (1, 1, 24, 32), 'customs': (2, 1, 30, 20), 'smoking': (3, 1, 20, 20),
        'plan': (0, 2, 46, 40), 'trains': (1, 2, 28, 36), 'evacuate': (2, 2, 20, 29), 'roster': (3, 2, 18, 24), 'farm': (0, 3, 20, 28), 'mill': (1, 3, 34, 16), 'skat': (2, 3, 20, 26), 'tools': (3, 3, 36, 27)}


def rect_px(name):
    """the picture's place in pixels: as large as it goes in its square, 10 px from the next one"""
    c, r, w, h = CELL[name]; s = SIZE // N; k = (s - 20) / max(w, h); a, b = int(w * k), int(h * k); x, y = c * s + (s - a) // 2, r * s + (s - b) // 2; return x, y, x + a, y + b


def uv(name): x0, y0, x1, y1 = rect_px(name); e = 1.5; return (x0 + e) / SIZE, (y0 + e) / SIZE, (x1 - e) / SIZE, (y1 - e) / SIZE


def paint():
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
    import numpy as np
    F = 'C:/Windows/Fonts/'; font = lambda n, s: ImageFont.truetype(F + n + '.ttf', s); S = 2; whole = Image.new('RGB', (SIZE, SIZE), (150, 142, 124)); R = random.Random(1987); INK = (38, 34, 32)
    def sheet(name, col=(226, 217, 196)): x0, y0, x1, y1 = rect_px(name); im = Image.new('RGB', ((x1 - x0) * S, (y1 - y0) * S), col); return im, ImageDraw.Draw(im), im.width, im.height
    def mid(d, w, y, t, f, c=INK): d.text((w / 2, y), t, font=f, fill=c, anchor='ma')
    def table(d, x0, x1, y, step, rows, f, c=INK, dots=True):
        for a, b in rows:
            d.text((x0, y), a, font=f, fill=c); d.text((x1, y), b, font=f, fill=c, anchor='ra')
            if dots:
                u, v = x0 + d.textlength(a, f) + 10, x1 - d.textlength(b, f) - 10
                while u < v: d.ellipse((u, y + f.size * .8, u + 2, y + f.size * .8 + 2), fill=c); u += 11
            y += step
        return y
    def done(name, im, old=.5):
        a = np.asarray(im.resize((im.width // S, im.height // S), Image.LANCZOS), float); h, w = a.shape[:2]; g = np.random.default_rng(sum(map(ord, name)))
        n = np.asarray(Image.fromarray((g.random((h // 40 + 2, w // 40 + 2)) * 255).astype('uint8')).resize((w, h), Image.BICUBIC), float) / 255; e = np.minimum(np.minimum(*np.meshgrid(np.arange(w), np.arange(h))),
            np.minimum(*np.meshgrid(np.arange(w)[::-1], np.arange(h)[::-1]))); a = a * (1 - old * .22 * n[..., None]) * (1 - old * .3 * np.exp(-e / 14.0))[..., None] * np.array([1, 1 - .03 * old, 1 - .1 * old]) + g.normal(0, 2.2, (h, w, 1))
        for k in (1, 2):
            if old > .3: a[h * k // 3 - 1:h * k // 3 + 1] *= .9                      # it was folded once
        x0, y0, *_ = rect_px(name); im = Image.fromarray(np.clip(a, 0, 255).astype('uint8')); d = ImageDraw.Draw(im)
        for x, y in ((w // 2, 7), ) if w < 260 else ((9, 9), (w - 10, 9)): d.ellipse((x - 4, y - 4, x + 4, y + 4), fill=(96, 88, 78)); d.ellipse((x - 2, y - 3, x + 1, y), fill=(190, 186, 176))
        whole.paste(im, (x0, y0))
    # menu of the inn
    im, d, w, h = sheet('menu', (233, 222, 192)); d.rectangle((24, 24, w - 24, h - 24), outline=(110, 40, 30), width=5); d.rectangle((34, 34, w - 34, h - 34), outline=(110, 40, 30), width=2)
    mid(d, w, 60, 'Gasthaus', font('georgiai', 42)); mid(d, w, 108, 'Zum Salzgrafen', font('georgiab', 60), (110, 40, 30)); mid(d, w, 200, 'Speisekarte', font('georgiai', 44))
    table(d, 70, w - 70, 280, 52, [('Soljanka', '2,40'), ('Linsensuppe', '2,10'), ('Sülze mit Bratkartoffeln', '5,20'), ('Schnitzel, Rotkohl', '7,80'), ('Forelle aus dem Mühlbach', '9,50'), ('Käsebrot', '2,60')], font('georgia', 31))
    d.line((w * .3, 620, w * .7, 620), fill=(110, 40, 30), width=3); table(d, 70, w - 70, 650, 52, [('Helles vom Faß 0,4', '1,90'), ('Korn 2 cl', '1,20'), ('Kaffee, Kännchen', '3,00')], font('georgia', 31)); mid(d, w, 830, 'Donnerstag Ruhetag', font('georgiai', 32)); done('menu', im)
    # December 1987 begins on a Tuesday; the war came on the 22nd
    im, d, w, h = sheet('calendar', (236, 230, 214)); d.rectangle((0, 0, w, h * .44), fill=(92, 118, 134)); d.polygon([(0, h * .44), (0, h * .33), (w * .3, h * .16), (w * .52, h * .3), (w * .7, h * .22), (w, h * .36), (w, h * .44)], fill=(214, 216, 212))
    d.rectangle((0, h * .39, w, h * .44), fill=(86, 82, 54)); mid(d, w, h * .455, 'Dezember 1987', font('georgiab', 62), (130, 40, 32)); f = font('arialbd', 40)
    for k, t in enumerate('Mo Di Mi Do Fr Sa So'.split()): d.text((w * (k + .5) / 7, h * .56), t, font=font('arial', 34), fill=(90, 90, 90), anchor='ma')
    for n in range(1, 32):
        k = n; x, y = w * (k % 7 + .5) / 7, h * (.625 + .07 * (k // 7)); d.text((x, y), str(n), font=f, fill=(170, 40, 32) if k % 7 == 6 else INK, anchor='ma')
        if n < 22: d.line((x - 20, y + 38, x + 20, y + 4), fill=(60, 80, 150), width=4)
    done('calendar', im, .3)
    # baker's prices, chalk on a black board
    im, d, w, h = sheet('bread', (44, 48, 46)); d.rectangle((0, 0, w, h), outline=(112, 82, 52), width=30); c = (226, 224, 214); mid(d, w, 60, 'Brot & Brötchen', font('segoeprb', 66), c); d.line((90, 172, w - 90, 168), fill=c, width=4)
    table(d, 76, w - 76, 210, 78, [('Mischbrot 1 kg', '1,04'), ('Roggenbrot', '1,20'), ('Brötchen', '0,05'), ('Salzstange', '0,10'), ('Streuselkuchen', '0,35'), ('Bienenstich', '0,60')], font('segoepr', 42), c); mid(d, w, 710, 'heute ab 5 Uhr', font('segoeprb', 52), (236, 208, 120)); d.arc((w * .4, 800, w * .6, 880), 10, 350, fill=(236, 208, 120), width=6); done('bread', im, .25)
    # eye chart
    im, d, w, h = sheet('eyes', (238, 236, 228)); y = 40
    for t, s in (('E', 210), ('F P', 150), ('T O Z', 110), ('L P E D', 82), ('P E C F D', 60), ('E D F C Z P', 44), ('F E L O P Z D', 32), ('D E F P O T E C', 22)): mid(d, w, y, t, font('courbd', s), (24, 24, 24)); y += int(s * .86) + 14
    done('eyes', im, .25)
    im, d, w, h = sheet('doctor', (232, 236, 230)); d.rectangle((14, 14, w - 14, h - 14), outline=(36, 92, 72), width=8); d.rectangle((w * .06, h * .1, w * .06 + 90, h * .1 + 90), fill=(36, 92, 72)); d.text((w * .06 + 45, h * .1 + 47), 'A', font=font('georgiab', 78), fill=(240, 240, 236), anchor='mm')
    d.text((w * .06 + 120, h * .1), 'Löwen-Apotheke', font=font('georgiab', 62), fill=(36, 92, 72)); d.text((w * .06 + 122, h * .1 + 70), 'Arztpraxis 1. Stock', font=font('georgiai', 40), fill=INK)
    table(d, 60, w - 60, h * .38, 62, [('Montag bis Freitag', '8 - 12  15 - 18'), ('Sonnabend', '8 - 11'), ('Sprechstunde', 'Mo Mi Fr  9 - 12'), ('Nachts bitte läuten', '')], font('arial', 40), INK, False); done('doctor', im, .3)
    # border troops
    im, d, w, h = sheet('border', (238, 226, 178)); d.rectangle((0, 0, w, 170), fill=(168, 36, 28)); mid(d, w, 26, 'ACHTUNG', font('arialbd', 112), (240, 236, 224)); mid(d, w, 200, 'GRENZGEBIET', font('arialbd', 84)); mid(d, w, 300, 'Betreten und Befahren', font('arial', 48)); mid(d, w, 358, 'nur mit gültigem Passierschein', font('arial', 42))
    y = 450
    for t in ('§ 1  Ausweis ständig mitführen.', '§ 2  Fotografieren ist verboten.', '§ 3  Fremde Personen sind sofort', '       der Wache zu melden.', '§ 4  Ab 22 Uhr Ausgangssperre im', '       Schutzstreifen.'): d.text((60, y), t, font=font('arial', 38), fill=INK); y += 54
    mid(d, w, 810, 'Der Kommandant', font('ariali', 40)); d.line((w * .3, 900, w * .72, 880), fill=(40, 50, 120), width=5); d.arc((w * .3, 850, w * .5, 930), 180, 400, fill=(40, 50, 120), width=5); d.ellipse((w * .66, 780, w * .9, 780 + w * .24), outline=(150, 40, 60), width=7); done('border', im)
    im, d, w, h = sheet('customs', (228, 228, 220)); d.rectangle((0, 0, w, h * .3), fill=(44, 66, 92)); mid(d, w, h * .05, 'ZOLLKONTROLLE', font('arialbd', 104), (236, 236, 228)); mid(d, w, h * .36, 'Papiere bereithalten', font('arialbd', 68)); mid(d, w, h * .52, 'Waren einzeln vorlegen', font('arial', 56)); mid(d, w, h * .66, 'CUSTOMS   DOUANE   ТАМОЖНЯ', font('arial', 46), (90, 90, 96)); mid(d, w, h * .8, 'Bitte hinter der Linie warten', font('ariali', 46), (150, 40, 32)); done('customs', im, .3)
    im, d, w, h = sheet('smoking', (236, 232, 222)); c = (178, 34, 28); d.ellipse((w * .14, h * .05, w * .86, h * .77), outline=c, width=52); d.rectangle((w * .27, h * .4, w * .66, h * .46), fill=INK); d.rectangle((w * .67, h * .4, w * .73, h * .46), fill=(214, 110, 40)); d.line((w * .26, h * .17, w * .74, h * .65), fill=c, width=48); mid(d, w, h * .8, 'Rauchen verboten', font('arialbd', 84)); done('smoking', im, .5)
    # plan of the town, from the layout
    im, d, w, h = sheet('plan', (226, 220, 196)); L = json.load(open(os.path.dirname(os.path.abspath(__file__)) + '/../../data/layout_blockout.json', encoding='utf8')); k = w / 6000.0; pt = lambda q: (w / 2 + q[0] * k, h / 2 - q[1] * k)
    def line(P, wd, c): Q = [pt(q) for q in P]; d.line(Q, fill=c, width=max(2, int(wd * k)), joint='curve')
    for q in L['roads']: line([r[:2] for r in q['line']], q.get('w', 120), (246, 242, 228))
    W = L['water']; [line([r[:2] for r in q['line']], q.get('w', 200), (128, 160, 176)) for q in (W if isinstance(W, list) else W.values()) if isinstance(q, dict) and 'line' in q]
    for b in L['buildings']:
        if b.get('poly'): P = b['poly']
        elif b.get('at'): a = math.radians(b.get('yaw') or 0); X, Y = b['size'][0] / 2, b['size'][1] / 2; P = [(b['at'][0] + math.cos(a) * u * X - math.sin(a) * v * Y, b['at'][1] + math.sin(a) * u * X + math.cos(a) * v * Y) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        elif b.get('box'): x0, y0, x1, y1 = b['box']; P = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        else: continue
        d.polygon([pt(q) for q in P], fill=(150, 104, 82) if b.get('enter') else (178, 150, 122), outline=(92, 68, 54))
    B = [pt(q) for q in L['border']['line']]; d.line(B, fill=(186, 44, 34), width=9)
    for a, b in zip(B, B[1:]):
        n = max(1, int(math.dist(a, b) / 34))
        for j in range(n): x, y = a[0] + (b[0] - a[0]) * j / n, a[1] + (b[1] - a[1]) * j / n; d.ellipse((x - 7, y - 7, x + 7, y + 7), fill=(186, 44, 34))
    d.rectangle((0, 0, w, 96), fill=(226, 220, 196)); mid(d, w, 14, 'Stadtplan  1 : 5000', font('georgiab', 56)); d.rectangle((3, 3, w - 3, h - 3), outline=INK, width=6); done('plan', im, .7)
    im, d, w, h = sheet('trains', (238, 224, 150)); mid(d, w, 22, 'Abfahrt', font('arialbd', 96)); d.line((30, 140, w - 30, 140), fill=INK, width=6); y = 160; f = font('arialn' if os.path.exists(F + 'arialn.ttf') else 'arial', 38)
    for t, z, g in (('4.52', 'Schacht Nord', '1'), ('5.31', 'Kreisstadt', '2'), ('6.04', 'Schacht Nord', '1'), ('6.40', 'Kreisstadt  D', '2'), ('8.15', 'Salzwerk', '3'), ('10.22', 'Kreisstadt', '2'), ('12.08', 'Schacht Nord', '1'), ('13.55', 'Salzwerk', '3'), ('15.10', 'Kreisstadt', '2'), ('16.47', 'Schacht Nord', '1'), ('18.30', 'Kreisstadt  D', '2'), ('21.05', 'Schacht Nord', '1')):
        d.text((180, y), t, font=font('arialbd', 40), fill=INK, anchor='ra'); d.text((220, y), z, font=f, fill=INK); d.text((w - 60, y), g, font=f, fill=INK, anchor='ra'); d.line((30, y + 53, w - 30, y + 53), fill=(120, 110, 70), width=2); y += 62
    mid(d, w, h - 66, 'Grenzübergang nur mit Visum', font('ariali', 34), (160, 40, 30)); done('trains', im, .5)
    # the last morning before the war
    im, d, w, h = sheet('evacuate', (232, 226, 212)); mid(d, w, 50, 'BEKANNTMACHUNG', font('timesbd', 56)); d.line((60, 136, w - 60, 136), fill=INK, width=4); y = 170; f = font('times', 40)
    for t in ('Die Altstadt ist bis heute', '24 Uhr zu räumen.', '', 'Mitzunehmen sind Papiere,', 'warme Kleidung und', 'Verpflegung für zwei Tage.', '', 'Sammelplatz: Marktplatz,', 'vor der Kirche.', '', 'Gas und Wasser abstellen.', 'Türen NICHT verschließen.'): mid(d, w, y, t, f); y += 48
    mid(d, w, h - 110, 'Der Bürgermeister', font('timesi', 40)); done('evacuate', im, .3)
    im, d, w, h = sheet('roster', (230, 232, 224)); mid(d, w, 30, 'Stubendienst', font('courbd', 66)); f = font('cour', 36)
    for k in range(9): d.line((40, 150 + k * 84, w - 40, 150 + k * 84), fill=INK, width=3)
    for x in (40, w * .3, w * .66, w - 40): d.line((x, 150, x, 822), fill=INK, width=3)
    for k, (a, b) in enumerate((('Tag', 'Name'), ('Mo', 'Brandt'), ('Di', 'Lohse'), ('Mi', 'Kern'), ('Do', 'Vogt'), ('Fr', 'Ziemer'), ('Sa', 'Brandt'), ('So', 'alle'))): d.text((56, 172 + k * 84), a, font=f, fill=INK); d.text((w * .32, 172 + k * 84), b, font=f if not k else font('segoepr', 34), fill=INK if not k else (44, 58, 130))
    done('roster', im, .4)
    im, d, w, h = sheet('farm', (216, 206, 168)); mid(d, w, 40, 'Rübenernte 1987', font('trebucbd', 62), (60, 82, 40)); d.ellipse((w * .3, 170, w * .7, 480), fill=(196, 170, 128), outline=(96, 76, 50), width=6); d.polygon([(w * .42, 470), (w * .58, 470), (w * .5, 580)], fill=(196, 170, 128))
    for a in (-60, -30, 0, 30, 60): d.line((w / 2, 190, w / 2 + 2 * a, 120 + abs(a)), fill=(70, 104, 48), width=20)
    table(d, 60, w - 60, 620, 54, [('Schlag Nord', 'fertig'), ('Mühlbreite', 'fertig'), ('Am Deich', '22. 10.'), ('Grenzstück', 'gesperrt')], font('trebuc', 38)); done('farm', im, .7)
    im, d, w, h = sheet('mill', (236, 232, 220)); d.rectangle((0, 0, w / 2, h), fill=(224, 230, 236)); d.line((w / 2, 0, w / 2, h), fill=(186, 44, 34), width=14); d.text((w * .25, 70), 'WEST', font=font('arialbd', 100), fill=(44, 66, 110), anchor='ma'); d.text((w * .75, 70), 'OST', font=font('arialbd', 100), fill=(150, 40, 32), anchor='ma')
    d.text((w * .25, 230), 'Herd, Tisch, 3 Stühle', font=font('segoepr', 40), fill=INK, anchor='ma'); d.text((w * .75, 230), 'Spüle, Tür, 1 Stuhl', font=font('segoepr', 40), fill=INK, anchor='ma'); mid(d, w, h - 96, 'Bitte auf Ihrer Seite bleiben!', font('segoeprb', 44), (90, 80, 70)); done('mill', im, .5)
    im, d, w, h = sheet('skat', (52, 52, 50)); d.rectangle((0, 0, w, h), outline=(120, 90, 58), width=26); c = (222, 222, 214); mid(d, w, 44, 'Skat', font('segoeprb', 72), c)
    for k, t in enumerate(('Otto', 'Horst', 'Karl')): d.text((w * (.25 + .25 * k), 160), t, font=font('segoepr', 44), fill=c, anchor='ma')
    d.line((60, 232, w - 60, 228), fill=c, width=4); tot = [0, 0, 0]
    for k in range(8):
        j = R.randrange(3); tot[j] += R.choice((18, 24, 36, 48, 59, -48))
        d.text((w * (.25 + .25 * j), 250 + k * 72), str(tot[j]), font=font('segoepr', 44), fill=c, anchor='ma')
    done('skat', im, .2)
    # outlines of the tools on a board
    im, d, w, h = sheet('tools', (150, 128, 96)); c = (62, 52, 42)
    for x in range(20, w, 44):
        for y in range(20, h, 44): d.ellipse((x - 3, y - 3, x + 3, y + 3), fill=(96, 80, 60))
    for k in range(6): x = 80 + k * 74; L_ = 250 - k * 26; d.line((x, 90, x, 90 + L_), fill=(70, 74, 78), width=20); d.ellipse((x - 26, 62, x + 26, 114), fill=(70, 74, 78)); d.ellipse((x - 11, 77, x + 11, 99), fill=(150, 128, 96)); d.ellipse((x - 22, 70 + L_, x + 22, 114 + L_), fill=(70, 74, 78))
    for k in range(3): x = 600 + k * 120; d.line((x, 130, x, 400), fill=(128, 84, 46), width=20); d.rectangle((x - 50, 74, x + 50 - 20 * k, 134), fill=(60, 62, 64))
    d.polygon([(80, 520), (640, 470), (640, 560)], fill=(120, 124, 126)); d.rounded_rectangle((640, 450, 780, 590), 30, fill=(128, 84, 46))
    d.text((w / 2, h - 90), 'Werkzeug zurückhängen!', font=font('arialbd', 50), fill=c, anchor='ma'); done('tools', im, .5)
    return whole


if __name__ == '__main__':
    im = paint(); os.makedirs(os.path.dirname('%s/%s' % (OUT, NAME)), exist_ok=True); im.save('%s/%s_color.png' % (OUT, NAME)); open('%s/%s.vmat' % (OUT, NAME), 'w', newline='\n').write(VMAT); print('written:', OUT)
    if len(sys.argv) > 1: im.resize((1500, 1500)).save(sys.argv[1], quality=88)
