#!/bin/sh
# full render of all 14 frames at 6x (about 1-2 minutes on 7 workers)
cd "$(dirname "$0")" && python run.py --S 6 --jobs 7
