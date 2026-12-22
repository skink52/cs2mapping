"""A window that keeps trying to become active for 5 s (argument: quiet, lift or force). AI-generated (Claude)."""
import tkinter as tk, sys, time
r = tk.Tk(); r.title('guard dummy'); r.geometry('640x360+200+200'); n = [0]; mode = sys.argv[1]
def grab():
    n[0] += 1
    if mode != 'quiet': r.deiconify(); r.lift()
    if mode == 'force': r.focus_force()
    if n[0] < 12: r.after(400, grab)
    else: r.destroy()
r.after(400, grab); r.mainloop()
print('dummy done, tries', n[0], 'window seen', bool(r) , flush=True)
