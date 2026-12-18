# Cloth crash analysis: how the cause was found, and how to check a new CS2 build

Two standard-library scripts (run with `python -I`), no game code in this repo. Keep a copy of the `client.dll` from any build you
analyse: Steam replaces it on update, and a dump can only be unwound with the dll it was made with.

| Script | What it does |
|---|---|
| `findfault.py <client.dll>` | Finds the cloth bone loop's unchecked lookup by byte pattern and prints its offset (16 Dec 2026: `client.dll+0xa98ea7`). Exit 1 = pattern gone. |
| `crashdump.py <dump> [--client <client.dll>]` | Exception code, module+offset, address read, client or dedicated server; with `--client`, unwinds the crashing thread through client.dll. |

Client dumps: `Steam\dumps\crash_cs2.exe_<date>_1.dmp` (the CS2 crash dialog writes them). Ask players who crash for these files.

## What was found (16 Dec 2026 client, ClientVersion 2000955, client.dll timestamp 0x6b208d87)
Unwound stack of the cloth crash dumps (client.dll offsets; the roles are our reading of the code, inferred from strings, RTTI
and call targets, not symbols):

| Frame | Function start | What it is |
|---|---|---|
| 0 | 0xa98600 | per-bone setup loop, mask 8 = cloth bones only; faults at 0xa98ea7 |
| 1-2 | 0xa9a842, 0xa9abc0 | bone setup with mask 8 |
| 3 | 0xaa2171 (part of 0xaa2110) | cloth setup for the model |
| 4 | 0xab6871 (part of 0xab6850) | model-changed branch of `CSkeletonInstance` update |
| 5-6 | 0x37de90, 0x37d800 | `PostDataUpdate` from a network update |

The faulting code (16 Dec 2026):
```
mov  eax,[rcx+rax*4]      ; idx = ragdoll bone-to-part table [cloth bone index]  (table built from the death model)
test eax,eax / js skip    ; only negative values are rejected: no idx < part count check
call [vtable+0x20](idx)   ; ragdoll->GetPart(idx) -> NULL past the end
mov  rdx,[rax]            ; 0xa98ea7: NULL read -> crash
```
The ragdoll is the pawn's `CPhysicsRagdoll` (vphysics2.dll; table at +0x190/+0x198, held at entity +0x11a8). It is NULL while
the pawn is alive (the loop takes the normal path) and it is created when the pawn dies. Entity creation does not run the cloth setup,
which is why only model *changes* crash.

## After a CS2 update
1. Run `findfault.py` on the new client.dll.
   - Found: the bug is still there; the guard is still needed. Note the new offset (dumps will show it).
   - Not found: Valve changed the function. Disassemble around the old function (e.g. `objdump -d -M intel` with
     `--start-address`; find it via the string or RTTI references the call chain above used), and look for a bounds check before
     GetPart. If there is one, run the unguarded test (TESTING.md, deadswap, guard off): no crash in 30 cycles = fixed by Valve.
2. Check the guard still loads: CounterStrikeSharp's `CBaseModelEntity_SetModel` gamedata must still match
   (`ClothCrashGuard ... loaded` in the server log, no hook error), then rerun one guarded deadswap run.
3. Read any new crash dump with `crashdump.py --client <new client.dll>`: if the top frame is the new offset, it's this crash again.
