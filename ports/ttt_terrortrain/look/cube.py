"""bake_cubemaps.py --go for ttt_terrortrain with more patience for a freshly started CS2 on a hidden desktop. AI-generated (Claude)"""
import sys,time,threading
sys.path[:0]=['C:/source1/cs2mapping/create','C:/source1/cs2mapping/autoport']
import bake_cubemaps as B, cs2live as G
old=G.connect; stop=[0]
def awake():
    import vconsole as V; c=None
    while not stop[0]:
        try:
            if c is None: c=V.Console(port=V.PORT,awake=True).connect(); print('awake client',flush=True)
            c.wake(True)
        except Exception as e: c=None
        time.sleep(2)
def connect(*a,**k):
    threading.Thread(target=awake,daemon=True).start(); end=time.time()+240
    while True:
        try: return old(*a,**k)
        except Exception as e:
            if time.time()>end: raise
            print('waiting:',str(e)[:80],flush=True); time.sleep(5)
G.connect=connect; r=B.main(['--addon','ttt_terrortrain','--go','--timeout','600']); stop[0]=1; sys.exit(r)
