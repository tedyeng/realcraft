#!/usr/bin/env python3
"""Backwards-compatible entry point for :mod:`reelcraft.scanner`."""

import sys

import reelcraft.scanner as _impl

if __name__ == "__main__":
    _impl.main()
else:
    sys.modules[__name__] = _impl
