#!/usr/bin/env python3
"""Runs the unittest test files of one import root.

Usage: run_unittest.py <import root> <module>...

Exits with 0 when they pass, 1 when they fail and 5 when there are no tests.
"""

from __future__ import annotations

import os
import sys
import unittest

NO_TESTS = 5


def main() -> int:
    top, *modules = sys.argv[1:]
    # The folder of this script gives way to the ones of the tests.
    sys.path[0] = os.path.abspath(top)
    sys.path[1:1] = [os.getcwd()]
    suite = unittest.defaultTestLoader.loadTestsFromNames(modules)
    result = unittest.TextTestRunner().run(suite)
    if not result.wasSuccessful():
        return 1
    return 0 if result.testsRun else NO_TESTS


if __name__ == "__main__":
    sys.exit(main())
