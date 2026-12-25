"""The briefing rooms' banner, one a side (make_map.py banner_png): painted canvas with the map's title and the two keys that work in the room.
Nothing about an armory: it exists only with the server's plugin, and this picture is the same on every server."""
from .slides import *
def banner(team, W, H):
    s = H/440.; col, name, em = (CC, 'US FORCES', 'ct') if team == 'ct' else (TC, 'PAVN', 't'); px = lambda v: int(round(v*s))
    m = canvas(W, H, 61 if team == 'ct' else 62, (44, 42, 31) if team == 'ct' else (50, 40, 27), inset=px(5), stitch=0, fade=.4)
    ink(m, bar(m, px(18), px(18), px(28), H-px(18)), col, 'paint', 5, .95, .5); ink(m, bar(m, W-px(28), px(18), W-px(18), H-px(18)), col, 'paint', 6, .95, .5)
    put_title(m, 'monsoon', px(70), px(104), px(880), CREAM, AMBER, 'paint', name='MONSOON VALLEY')
    over(m, emblem_mat(em, px(112)), px(1040), px(40)); head(m, name, px(1176), px(120), px(62), col); goth(m, 'BRIEFING ROOM', px(1178), px(150), px(22), CREAM, 'l', px(3))
    ink(m, bar(m, px(1040), px(178), W-px(70), px(181)), AMBER, 'paint', 3, .9)
    head(m, 'HOLD 3 FLAGS: THEY BLEED', px(1040), px(236), px(34), CREAM)
    for i, (k, a) in enumerate((('MOUSE1 / MOUSE2', 'CLASS'), ('R', 'DEPLOY POINT'), ('HOLD E', 'YOUR ABILITY, ON FOOT'))): y = px(286+i*38); goth(m, k, px(1040), y, px(27), AMBER, 'l', px(1)); goth(m, a, px(1330), y, px(27), CREAM, 'l', px(1))
    goth(m, 'CREATED FOR SLIME SERVERS     DISCORD.GG/SLIMESERVERS', W-px(70), H-px(26), px(17), (184, 174, 142), 'r', px(1)); return m.image(0)
