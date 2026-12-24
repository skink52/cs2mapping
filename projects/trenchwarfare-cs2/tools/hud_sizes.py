"""Sizes and places of the small HUD plates (px at 1080 high), read by tw_hud.py (layout) and hud_plates.py (pictures). AI-generated (Claude) for skink52.

CS2's own block at the top centre, read from its compiled layout and style (panorama/layout/hud/hudteamcounter, 24 Dec 2026) and measured on
skink52's picture of the same day (1600 x 900): HudTopCenter + HudTeamCounter + TeamCounterBG margins put it at y 4; the clock and the two
round scores are 84 wide (centre), y 4 to 67; the players alive (16 px digits) y 74 to 93; its dark ground fades out by y 110. Avatars stand
right beside it, 54 wide every 57.6, British (CT) left and Germans (T) right, y 4 to 58, health bars to y 64, kill marks y 68 to 79. With
more players than fit CS2 shows one number a side instead, 56 wide, same place. So nothing of ours may stand above y 80, except nothing in
the slot; the slot keeps the digits free and gives a player who moved his HUD's safe zone down a little some room."""
CS2_BLOCK = (84, 4, 93)            # width, top, bottom of the clock, scores and players alive
CS2_AVATARS = 80                   # below this y nothing of CS2's avatars, health bars and kill marks
SIDES = ('BRITISH', 'GERMANS')     # left, right: as CS2's own counter has them
SCORE = (364, 48); SCORE_Y = 80; SLOT = (90, 28)
BANNER = (560, 60); BANNER_Y = 130          # ends where CS2's round-end panel starts (y 190)
STATUS = (220, 90); STATUS_XY = (24, 304); STATUS_RULE = 28; ST_WORD = (198, 24)      # CS2's radar ends at y 300 (square) / 275 (round)
SLATS = (150, 230, 330, 440); SLAT_H = 28; SLAT_FONT = 17; SLAT_PAD = 26      # PAD: both ends together
PROMPT_Y = 732; TOAST_Y = 764; TOAST_LOW = 892; FLY_INFO_Y = 797        # crosshair at 540; LOW = under the plotting board (ends y 886)
