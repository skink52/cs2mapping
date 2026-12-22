#!/bin/sh
# ground_run.sh: one watched round of the ground pass: build, tightness test, pictures. sh ground_run.sh <look> <folder> [more run_gen options]. AI-generated (Claude) for skink52.
export OMP_NUM_THREADS=2; H=$(dirname "$0"); L=$1; O=$2; shift 2; mkdir -p "$O"
python "$H/../../tools/gen/run_gen.py" --look "$L" --out "$O" "$@" && python "$H/test_ground.py" "$O/mg_coldfront.vmap"; python "$H/ground_view.py" "$O/mg_coldfront.vmap" --out "$O/view"
