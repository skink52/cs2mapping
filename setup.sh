#!/bin/sh
# sh setup.sh [core|porting|creation|models|all]
# Makes a Python environment (.venv) in this folder and installs one tier of requirements/ into it, then runs the doctor.
# The same tiers as setup.bat (porting is the default); for Git Bash on Windows, Linux and macOS. The tools are Windows tools:
# on Linux or macOS this is for the creation toolkit, the tests and the cloud route (docs/porting/setup.md "Cloud workspace").
# Safe to run again: it reuses .venv and only installs what is missing. Nothing outside this folder is changed.
set -e
cd "$(dirname "$0")"

tier="${1:-porting}"
case "$tier" in
    core) lists="core.txt" ;;
    porting) lists="porting.txt" ;;
    creation) lists="creation.txt" ;;
    models) lists="models.txt" ;;
    all) lists="core.txt porting.txt porting-optional.txt creation.txt models.txt dev.txt" ;;
    *) echo "Unknown tier \"$tier\". Use one of: core, porting, creation, models, all."; exit 2 ;;
esac

py=""
for c in python3 python "py -3"; do
    if $c -c "import sys; sys.exit(sys.version_info < (3, 9))" >/dev/null 2>&1; then py="$c"; break; fi
done
if [ -z "$py" ]; then
    echo "Python 3.9 or newer was not found. Install Python 3.13 (https://www.python.org/downloads/), then run setup.sh again."
    exit 2
fi

if [ ! -d .venv ]; then
    echo "Making .venv with $py ..."
    $py -m venv .venv
fi
if [ -x .venv/Scripts/python.exe ]; then vpy=.venv/Scripts/python.exe; else vpy=.venv/bin/python; fi

for l in $lists; do
    echo
    echo "Installing requirements/$l ..."
    "$vpy" -m pip install --disable-pip-version-check -r "requirements/$l" -c requirements/constraints.txt
done

echo
echo "Done: tier $tier is installed in .venv."
echo "Next: $vpy cs2mapping.py init     (where CS2 and the work folders are; writes cs2mapping.toml)"
echo " then $vpy cs2mapping.py doctor   (what is still missing, with download links)"
echo
"$vpy" cs2mapping.py doctor || true
