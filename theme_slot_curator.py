#!/usr/bin/env python3
"""Backwards-compatible entry point for :mod:`reelcraft.curator`."""

import sys

import reelcraft.curator as _impl

if __name__ == "__main__":
    _impl.main()
else:
    sys.modules[__name__] = _impl
