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
  - Clearance and stairs (PASS_*, STAIR_TREAD_MIN): reported by worldofleveldesign.com "CS:GO SDK beginner 03: scale, dimension,
    proportion" (re-read 20 Dec 2026: minimum height to pass under standing 73, crouching 55, minimum width 33, step 18, stair 16 deep
    x 8 high; no measuring method given). Using its 16 u stair depth as the shallowest tread is our choice.
  - Slopes and cover (STANDABLE_NZ, MAX_WALK_DEG, COVER): reported by Valve's CS:GO Mapper's Reference (Valve Developer Community:
    slopes steeper than sv_standable_normal 0.7 are not walkable by default; crates: big >= 72, headglitch 56-60, small <= 44; the page
    calls its numbers suggestions, not official). That page refused our fetch on 20 Dec 2026 (HTTP 403); the values were checked
    against a search engine's extract of it, not the page itself. CS:GO numbers again: CS2's server.dll still carries the cvar
    names sv_walkable_normal, sv_standable_normal and sv_stepsize (found by us in its strings on 20 Dec 2026, 17 Dec build; their
    CS2 values were not read).
    Not In-game verified. create/clearance.py and create/autoclip.py use them.
  - Nav generator hull (NAV_*): read by us from the generation params of 7 compiled .nav files on the PC (NavGenVersion 13, Dec 2026;
    field layout per ValveResourceFormat's NavMeshGenerationHullParams.cs, MIT; re-read on 20 Dec 2026 from 3 of our generated navs with
    the same layout: radius 16, height 71, short height 35.5, climb 16, slope 50, jump down 157, MaxJumpHorizDistBase 64 = NAV_JUMP_ACROSS,
    jump up 68). These are what CS2's nav generator was given, which is
    not the player's own movement; bot use not In-game verified.
  - Todo (In-game): measure the highest ledge a crouch-jump reaches with cl_showpos on a stepped test wall, and the run speeds with
    cl_showpos over a timed straight.
Written by Claude (AI); not hand-written.
"""
import math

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

# ---- clearance (units); reported by worldofleveldesign.com (PASS_*, stairs) and the CS:GO Mapper's Reference (0.7), see the docstring. Hull + 1 u.
PASS_STAND = 73.0              # lowest opening a standing player walks through (hull 72)
PASS_CROUCH = 55.0             # lowest opening a crouching player gets through (crouched hull 54)
PASS_WIDTH = 33.0              # narrowest opening a player fits through (hull 32)
STAIR_TREAD_MIN = 16.0         # shallowest tread (run per step) we accept: worldofleveldesign's stair depth, used as a minimum (our choice)
STANDABLE_NZ = 0.7             # sv_standable_normal: a floor whose normal z is under this is a slope players slide down
MAX_WALK_DEG = math.degrees(math.acos(STANDABLE_NZ))   # 45.573 degrees: the steepest walkable slope
FLAT_NZ = 0.98                 # our choice: an up face over this counts as flat floor (11.5 degrees); between STANDABLE_NZ and this, a ramp

# ---- cover heights (units); reported by the CS:GO Mapper's Reference crate table. 'headglitch' is a range: top under the standing
# eye (EYE 64.09), over the crouched hull (54), so a standing player shoots over it with only the head showing.
COVER = {'full': 72.0, 'headglitch': (56.0, 60.0), 'low': 44.0}

# ---- nav mesh generation hull; read by us from 7 compiled .nav files' generation params (NavGenVersion 13), see the docstring
NAV_RADIUS = 16.0
NAV_HEIGHT = 71.0
NAV_CROUCH_HEIGHT = 35.5
NAV_CLIMB = 16.0               # step height the generator joins areas across
NAV_MAX_SLOPE_DEG = 50.0
NAV_JUMP_UP = 68.0
NAV_JUMP_DOWN = 157.0
NAV_JUMP_ACROSS = 64.0
# TODO: check_play.nav_estimate still floods with its own calibrated numbers; moving it to NAV_* would shift that calibration (not this round)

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
