"""Steam Workshop descriptions (BBCode) for the arena addons: `<addon> STEAM DESCRIPTION.txt` in each content addon folder.

usage: python3 tools/steam_description.py <content csgo_addons dir> [dust2 train nuke inferno aztec]
Writes <dir>/cs16_<map>/cs16_<map> STEAM DESCRIPTION.txt. A file that differs from what this script wrote last time (its copy in
<addon>/_gen/steam_description.txt) was edited by hand: it is left alone and the new text goes to `... STEAM DESCRIPTION.new.txt`.
"""
import os, sys

MAPS = {
    'dust2': dict(name='de_dust2', author='David "DaveJ" Johnston', blurb=(
        'The desert town from Counter-Strike 1.6, brick for brick: Long A and its doors, the catwalk up to A, the B tunnels and the '
        'middle doors. Terrorists start in the south, Counter-Terrorists between the two sites.'),
        sites='[b]A[/b] at the top of Long A, [b]B[/b] at the end of the tunnels.'),
    'train': dict(name='de_train', author='Chris Auty', blurb=(
        'The rail yard from Counter-Strike 1.6: freight cars to hide behind, the brick alleys on the T side, and the long shed '
        'with its own train.'),
        sites='[b]A[/b] among the freight cars in the yard, [b]B[/b] by the train under the shed roof.'),
    'nuke': dict(name='de_nuke', author='Jo Bieg', blurb=(
        'The nuclear plant from Counter-Strike 1.6: an open yard between red canyon walls, the warehouse roofs, and two bomb sites '
        'stacked one above the other inside the plant.'),
        sites='[b]A[/b] in the warehouse hall, [b]B[/b] on the floor below it.'),
    'inferno': dict(name='de_inferno', author='Chris Auty', blurb=(
        'The village from Counter-Strike 1.6, before any of its later rebuilds: narrow streets, balconies and vines, and a gas pipeline that ends in '
        'two places the Terrorists want to blow up. Terrorists start in the west, Counter-Terrorists in the north-east.'),
        sites='[b]A[/b] in the south-east of the village, [b]B[/b] in the north.'),
    'aztec': dict(name='de_aztec', author='Chris Auty', blurb=(
        'The ruins from Counter-Strike 1.6, in the rain: the rope bridge over the river, the wet stone corridors and the open courts. The river is water '
        'you wade through, grass and jungle plants stand where they stood, and now and then it thunders. Terrorists start in the east, Counter-Terrorists in the west.'),
        sites='[b]A[/b] in the south, [b]B[/b] in the west, near the Counter-Terrorists.'),
}

TEXT = """[h1]Counter-Strike 1.6: {name}[/h1]
{blurb} Rebuilt for CS2 from the 1.6 map, and played by 1.6 rules: 1.6 money, the classic buy menu, 1.6 gun models and sounds, the eight 1.6 player models, 1.6 damage and movement. The rules run without plugins; on a dedicated server the 1.6 gun looks and the skins need one, see Server notes.

To try it: subscribe, then Play > Workshop Maps, and add bots (bot_quota 10).

[h2]How it plays[/h2]
[list]
[*]Bomb defusal as in 1.6: 6 s freeze time, 3 minute rounds, C4 45 s. Bomb sites: {sites}
[*]One map, up to 32 v 32 (32 spawns a side). The menus and the HUD work with 64 players.
[*]Money: $800 start, $16000 max, 1.6 round rewards and the losing-streak bonus, +$300 a kill. Round money arrives when the next round starts, as in 1.6.
[*][b]Buying:[/b] press [b]E[/b] (use) in a buy zone during the buy time for the 1.6 buy menu, with 1.6 items, prices and pictures. Chat works too: !buy, !ak47, !m4a1, !vesthelm, !primammo, !rebuy (all the 1.6 buy names). A bought gun comes with one magazine; buy ammo for more. Magazines hold as many rounds as in 1.6 (AWP 10, M4A1 30).
[*]The 1.6 guns: CS2's weapons wear the 1.6 models and shoot with the 1.6 sounds and damage (CS2's recoil and handling stay). The AUG and SG 553 have no scope zoom. Dual Elites, grenades and C4 use Counter-Strike: Source models; the default knives are the 1.6 knife (a knife from your inventory keeps its own look).
[*]Gun skins: two paint jobs in the style of 2001 and a gold one for every gun, the same on all cs16 maps. They are in the map; a server plugin hands them out.
[*]The 1.6 player models (Phoenix, L337 Krew, Arctic Avengers, Guerilla Warfare, SEAL Team 6, GSG-9, SAS, GIGN), picked in the 1.6 class menu. The bomb carrier wears the 1.6 bomb pack.
[*]1.6 radio at round start and "Fire in the hole"; CS2's announcer calls the results and the bomb.
[*]CS2 bots play and buy 1.6 gear.
[/list]

[h2]Chat commands[/h2]
[list]
[*][b]!help[/b]: the commands. [b]!buy[/b] opens the buy menu, [b]!buy <item>[/b] or [b]!<item>[/b] buys it, [b]!rebuy[/b] repeats your last buy.
[*][b]!class[/b]: pick your player model again.
[*][b]!hud[/b]: the 1.6 health / armour / money / timer / ammo HUD (raised, classic, off; off by default because CS2's own HUD stays).
[/list]

[h2]Server notes[/h2]
[list]
[*]Map: cs16_{key}. Load it by Workshop ID: host_workshop_map <this item's ID>.
[*]Nothing to install for the rules. The map sets them itself (round, freeze and bomb times, money, halftime off, grenade limits, 1.6 movement). To keep your own values, set them in a cfg that runs after the map start.
[*]CS2 keeps a map's settings when the map changes. Reset these for the next map if nothing on your server does: sv_jump_impulse, sv_accelerate, sv_friction, sv_stopspeed, mp_c4timer, ammo_grenade_limit_default, ammo_grenade_limit_flashbang, ammo_grenade_limit_total, mp_display_kill_assists.
[*]bot_quota fills empty slots (bot_quota_mode fill).
[*]On a dedicated server CS2 does not use a map's own weapon file, so the 1.6 gun models, shot sounds and magazine sizes need a server plugin there. Money, buying, damage and the rest work without one.
[*]!shop, !skin, !model and !smoke are left to the server's plugins.
[*]Plugins that change money, buying or round ends will get in the way.
[*]Early build: please report problems in the discussions.
[/list]

[h2]How it was made[/h2]
The map converter, the map script and the model tools were written with an AI coding assistant, directed, tested and tuned by skink52. The level, textures, sounds and 1.6 models come from Counter-Strike 1.6, converted by those tools; the Elites, grenades and C4 come from Counter-Strike: Source. Source code: https://github.com/skink52/cs2mapping/tree/main/projects/cs21.6

An unofficial fan project, not affiliated with or endorsed by Valve.

[h2]Credits[/h2]
{name} by {author}. Counter-Strike by Valve. 1.6 rule numbers checked against ReGameDLL_CS.
"""


def main():
    root = sys.argv[1]
    for key in sys.argv[2:] or list(MAPS):
        m = MAPS[key]; addon = 'cs16_' + key
        text = TEXT.format(key=key, **m)
        assert len(text) < 8000, (key, len(text))
        d = os.path.join(root, addon); out = os.path.join(d, addon + ' STEAM DESCRIPTION.txt')
        last = os.path.join(d, '_gen', 'steam_description.txt')
        if os.path.exists(out) and not (os.path.exists(last) and open(out, encoding='utf-8').read() == open(last, encoding='utf-8').read()):
            out = os.path.join(d, addon + ' STEAM DESCRIPTION.new.txt')      # hand-edited: keep it
        os.makedirs(os.path.dirname(last), exist_ok=True)
        for f in (out, last): open(f, 'w', encoding='utf-8', newline='\n').write(text)
        print('%s: %s (%d characters)' % (addon, os.path.basename(out), len(text)))


main()
