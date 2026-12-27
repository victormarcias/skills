#!/bin/sh
# Runs the tests of the repo.
cd "$(dirname "$0")" || exit 1
exec python3 -I -B -m unittest discover -s addon/tests -v
