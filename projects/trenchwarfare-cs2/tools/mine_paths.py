"""Where the mine tools find the project and where they write. In the project (tools/ next to layout.py) everything is relative to it; in the trial folder TW_TOOLS, TW_OUT_ROOT name the snapshot. AI-generated (Claude) for skink52."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); IN_PROJECT = os.path.isfile(os.path.join(HERE, 'layout.py'))
TOOLS = HERE if IN_PROJECT else os.environ.get('TW_TOOLS', os.path.join(HERE, '..', 'snap', 'repo', 'projects', 'trenchwarfare-cs2', 'tools'))
PROJ = os.path.dirname(os.path.abspath(TOOLS)); OUT = os.path.join(PROJ, 'out'); ADDON = os.path.join(OUT, 'addon'); CONTENT = os.environ.get('TW_CONTENT', r'C:\source1\links\content_addons\mg_trenchwarfare')
NEW = os.path.join(OUT, 'step45', 'addon') if IN_PROJECT else os.path.join(HERE, '..', 'build', 'step45', 'addon'); NEW = os.path.abspath(NEW)       # the new models and materials of this step
ROOM = os.environ.get('TW_ROOM') or (os.path.join(OUT, 'pt24', 'room', 'addon') if IN_PROJECT else os.path.abspath(os.path.join(HERE, '..', 'build', 'room', 'addon')))       # the briefing room's furniture (tools/build_room.py), until it is staged in out/addon
if TOOLS not in sys.path: sys.path.append(os.path.abspath(TOOLS))
