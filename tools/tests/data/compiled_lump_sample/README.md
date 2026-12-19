# Synthetic compiled-map fixtures for tools/compiledcheck.py

Hand-written, our own text; no map content. Written in the layouts Source 2 Viewer CLI 21.2 prints:

- `default_ents.vents`, `20#entitylumpname.vents`: entity lumps as `-e vents_c -d` writes them (ToEntityDumpString layout:
  `====N====`, keys padded to 30, `@Output [Delay=x] [OnlyOnce|OnlyNTimes] Input Target [param]`). The child lump holds a templated
  entity that is also in default_ents (same hammerUniqueId); there is a `[PR#]` target, a `[PR#]` inside a param, a target name
  with a space, a param with braces, `Delay=`, `OnlyOnce` and `Only3Times`.
- `rerl_sample.txt`: `-b RERL` output for three compiled files.
- `soundevents_sample.txt`: `-d -o -` output of a compiled `.vsndevts_c` (CLI log lines, then KV3 text).
