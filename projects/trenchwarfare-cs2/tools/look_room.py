"""The briefing room as a timber dugout, for tools/patch_look.py and tools/build_step28.py (22 Dec 2026, AI-generated (Claude) for skink52). Room x +-768, y +-576, z -2900..-2548; 64 spawns x +-600, y -420..160; banner y 574, x +-550, z -2840..-2580."""
import math
Z=-2900.0
WALL=DARK='materials/models/tw/stock/boards_dark_room.vmat'      # the fog-free copies (tools/build_step28.py)
BANNER=('materials/tw/briefing_banner.vmat','materials/tw/briefing_banner_room.vmat')
OLD_WALL='materials/de_ancient/hr_ancient_ceiling_wood_01_base.vmat'; OLD_FLOOR='materials/cs_italy/wood/wood_boards_worn_1.vmat'
SWAP={OLD_WALL:WALL,OLD_FLOOR:DARK}
BEAM_Z=(318.0,340.0)
# ROUND 3: a lower plank ceiling over the spawns (it ends short of the banner), rows of posts in the aisles, benches between the two spawn blocks
CEIL_Y=200.0; CEIL_H=246.0; BEAM_H=234.0        # sight line of the rearmost spawn (y -420, eye 72) to the banner's top edge (y 574, 320 up) passes y 200 at 227 u
POST_X=(-640,-320,0,320,640); POST_Y=(-500,-300,-130,40)      # the last three run between spawn rows: nearest hull edges y -324/-276, -164/-96, 16/64
LIGHTS={(-400,-250):-2716.0,(400,-250):-2716.0}   # the two rear light_omni2 go under the new ceiling (were z -2588)
def boxes3():
    B=[(-768,-576,Z+CEIL_H,768,CEIL_Y,Z+CEIL_H+5),(-768,CEIL_Y-10,Z+BEAM_H,768,CEIL_Y,Z+318)]                          # planks, front board up to the old beams
    for y in POST_Y: B.append((-768,y-8,Z+BEAM_H,768,y+8,Z+CEIL_H))                                          # beams along the rows
    for y in POST_Y:
        for x in POST_X:
            if y>-500 and x==0: continue                                                                                    # keeps the middle of the banner free
            B.append((x-6,y-6,Z,x+6,y+6,Z+BEAM_H)); B.append((x-22,y-5,Z+BEAM_H-9,x+22,y+5,Z+BEAM_H))                      # post and its bolster
    return B
def props3():
    P=[]; add=lambda n,x,y,z=0.0,a=0.0:P.append((m(n),(float(x),float(y),Z+z),(0.0,float(a),0.0)))
    for x in(-560,-400,-240,-80,80,240,400,560): add('tl_bench',x,-130,1,0)                                              # hulls end at y -164 and -96
    for x in(-640,-320,320,640): add('tl_lantern',x,-121,150); add('tl_lantern',x,-291,150)
    for x,a in((-300,0),(300,0)): add('plotting_table',x,330,0,a); add('tl_lantern',x+18,334,41.2); add('ext/field_telephone',x-20,330,41.2,180)
    for x,a in((-380,8),(-352,95),(372,-6),(398,84)): add('crate_shells',x,372,0,a)
    add('tl_bagpile',-250,376,0,15); add('tl_bagpile',246,372,0,-12)
    return P
def boxes():
    """timber frame, one non-solid mesh: (x0,y0,z0,x1,y1,z1)"""
    B=[]; xs=[-762+i*254 for i in range(7)]
    for x in xs:                                                              # frames across the room: post at the south wall, beam, post at the north wall beside the banner only
        x0,x1=max(-768,x-9),min(768,x+9)
        B.append((x0,-576,Z,x1,-558,Z+318)); B.append((x0,-576,Z+318,x1,576,Z+342))
        if abs(x)>560: B.append((x0,558,Z,x1,576,Z+318))
    for s in(-1,1):
        for y in(-384,-192,0,192,384): B.append((min(s*768,s*750),y-9,Z,max(s*768,s*750),y+9,Z+318))
        B.append((min(s*768,s*746),-576,Z+300,max(s*768,s*746),576,Z+318))    # wall plate under the beams
    B.append((-768,-576,Z+300,768,-554,Z+318))
    return B
m=lambda n:'models/tw/%s/%s.vmdl'%(n,n.split('/')[-1])
def props():
    """(model, origin, angles): all against the walls, x beyond +-690 or y below -505 (spawn hulls end at x 616, y -436)"""
    P=[]; add=lambda n,x,y,z=0.0,a=0.0:P.append((m(n),(float(x),float(y),Z+z),(0.0,float(a),0.0)))
    for s,g in((-1,'gb'),(1,'de')):
        w=s*768; hel='helmet_brodie' if g=='gb' else 'helmet_stahl'; cr='crate_long' if g=='gb' else 'crate_german'
        for y in(-290,-96,96,290): add('tl_bench',s*735,y,1,90)
        for y in(-384,0,384): add('tl_lantern',s*742,y,196)
        for y,dx in((-250,0),(-70,2),(130,-2),(318,1)): add(hel,s*735+dx,y,18.5,40+y)
        add(cr,s*728,470,0,90+4*s); add(cr,s*731,470,15.2,90-5*s); add('crate_shells',s*726,418,0,92); add('tl_barrel',s*738,524,0,30)
        add('plotting_table',s*640,-548,0,0); add('ext/field_telephone',s*628,-548,41.2,180)
        add('tl_lantern',s*654,-550,41.2)
        add('tl_tools',s*560,-553,0,90); add('crate_medical',s*470,-552,0,0); add('tl_bagpile',s*380,-552,0,0); add('tl_bagpile',s*381,-551,9.6,8); add('stretcher',s*270,-545,0,3)
        add('tl_wirereel',s*180,-550,0,10); add('tl_bucket',s*120,-552)
    pan=['revet_planks_a_128','revet_iron_128','revet_planks_b_128','revet_wattle_128','revet_planks_broken_128','revet_planks_a_128','revet_hurdle_128','revet_planks_b_128']
    for i in range(12): add(pan[i%8],-704+i*128,-570,0,180)                  # lower wall lined like the trenches; panels face local -y
    for s in(-1,1):
        for i in range(9): add(pan[(i*3+(s>0))%8],s*762,-512+i*128,0,90 if s<0 else -90)
        add('revet_planks_a_128',s*704,570,0,0); add('sandbag_wall_128',s*640,548,0,180)
        for x in(150,280,410,530): add('sandbag_low_128',s*x,560,0,180)
        add('sandbag_wall_128',s*722,200,0,s*90); add('sandbag_wall_128',s*722,200,18,s*90)
        add('crate_shells',s*724,-440,0,88); add('crate_shells',s*724,-440,13,95); add('crate_shells',s*726,-462,0,90); add('tl_barrel',s*730,-500,0,0); add('tl_barrel',s*704,-528,0,70)
    add('tl_bench',-30,-548,1); add('tl_bench',36,-548,1)
    return P
