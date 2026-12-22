# one slot, 00:15 to 00:50 on 23 Dec: agreed with the monsoon session. Stop file: out/no_start. AI-generated (Claude).
until [ "$(date +%H%M)" -ge 0015 ] && [ "$(date +%H%M)" -lt 0100 ]; do [ -f out/no_start ] && exit 9; sleep 5; done
[ -f out/no_start ] && exit 9
python -u tools/wait_room.py 9 10 00:27 || exit 1
run() { python -u C:/source1/cs2port/autoport/watchdog.py --label "tanklab CS2 00:15 slot" --expect 1900 --heartbeat 180 --stall 500 --max 2400 --log $1 -- python -u tools/lab_run.py "!e6" --also "!e2 excl" "!e2 solidpush" "!e6 quick" "!e3 pair" "!e2 pair" "!e10 quick" "!e5" "!e4" "!e6" --launch --onscreen $2 --until "LABRESULT \{" --stop-at 00:49 --free-gb 2 --timeout 900; }
run out/wd_run8.log ""; rc=$?
grep -q "^load:" out/wd_run8.log && exit $rc
[ "$(date +%H%M)" -lt 0030 ] && { echo "no load without -gpuraytracing: once more with it"; run out/wd_run8rt.log --rt; exit $?; }
exit $rc
