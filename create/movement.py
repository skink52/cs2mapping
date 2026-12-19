"""Shared player movement numbers for the walk / reach / timing tools (create/check_play.py, tools/reach.py, create/gen_gameplay.py,
create/spread.py). One place, so the tools stop disagreeing (before 19 Dec 2026: check_play jumped 54 u, reach.py 56 u, gen_gameplay
timed every team at 215 u/s).

  import movement as M
  M.JUMP_HEIGHT, M.CROUCH_JUMP_HEIGHT, M.STEP          ledge heights (units)
  M.speed('ak47'), M.TEAM_SPEED['ct']                  units per second
  M.seconds(units, 'm4a4')                             time to walk a path at that weapon's speed

How far each number is checked: **reported, not In-game verified** (the words of docs/reference/compatibility.md).
  - Movement and dimensions: reported by cs2-nav (github.com/JanEricNitschke/cs2_meeting_points, src/constants.rs, MIT), which credits
    the player dimensions to Valve's Counter-Strike: Global Offensive Mapper's Reference (Valve Developer Community). That page is the
    CS:GO reference; CS2 is assumed to keep the same hull. No methodology is given for the jump heights.
  - Weapon speeds: community tables (tradeit.gg "CS2 weapon stats", checked by them against a community spreadsheet and Valve's update
    notes, no measuring method given; cs.money "how to move", which could not be read on 19 Dec 2026). The scoped AWP / AUG / SG 553
    and C4 numbers were not on the page that could be read: treat them as reported only.
  - Todo (In-game): measure the highest ledge a crouch-jump reaches with cl_showpos on a stepped test wall, and the run speeds with
    cl_showpos over a timed straight.
Written by Claude (AI); not hand-written.
"""

# ---- movement (units, units per second); reported by cs2-nav constants.rs
RUN = 250.0                    # knife out, running
CROUCH = 85.0                  # crouch-walking
LADDER_SCALE = 0.78            # sv_ladder_scale_speed
GRAVITY = 800.0                # sv_gravity
JUMP_HEIGHT = 55.83            # highest ledge a standing jump gets onto
CROUCH_JUMP_HEIGHT = 66.02     # jump then crouch in the air (cs2-nav: 55.83 + 10.19)
STEP = 18.0                    # sv_stepsize default: walked up without a jump (not in cs2-nav; the repo's tools already used 18)
FOOTSTEP_RANGE = 1100.0        # cs2-nav's audibility range for running footsteps

# ---- player hull; reported by cs2-nav, credited there to Valve's CS:GO Mapper's Reference
PLAYER_WIDTH = 32.0
PLAYER_HEIGHT = 72.0
PLAYER_CROUCH_HEIGHT = 54.0
EYE = 64.093811                # eye over the feet, standing
EYE_CROUCH = 46.076218
CHEST = 40.0                   # a target point on the body (our choice, not a game number: between the waist and the shoulders)

# ---- weapon speeds (units per second, running with the weapon out); community tables, see the docstring
WEAPON_SPEED = {
    'knife': 250.0, 'c4': 250.0,
    'ak47': 215.0, 'galil': 215.0,
    'm4a4': 225.0, 'm4a1s': 225.0,
    'awp': 200.0, 'awp_scoped': 100.0,
    'aug_scoped': 150.0, 'sg553_scoped': 150.0,
}
TEAM_WEAPON = {'t': 'ak47', 'ct': 'm4a4'}        # the rifle a team usually runs with in a buy round
TEAM_SPEED = {t: WEAPON_SPEED[w] for t, w in TEAM_WEAPON.items()}   # T 215, CT 225


def speed(what):
    """units per second for a weapon name ('ak47', 'm4a1s', 'knife'), a team ('t' / 'ct') or a number"""
    if isinstance(what, (int, float)): return float(what)
    k = str(what).lower().replace('-', '').replace(' ', '').replace('weapon_', '')
    if k in TEAM_SPEED: return TEAM_SPEED[k]
    if k in WEAPON_SPEED: return WEAPON_SPEED[k]
    raise ValueError('unknown weapon or team %r (one of %s, t, ct)' % (what, ', '.join(WEAPON_SPEED)))


def seconds(units, what='knife'):
    """time to cover `units` of path at the speed of `what` (no acceleration, no stops)"""
    return float(units) / speed(what)
