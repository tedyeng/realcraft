#!/usr/bin/env python3
"""Backwards-compatible entry point for :mod:`reelcraft.music`."""

import sys

import reelcraft.music as _impl

if __name__ == "__main__":
    _impl.main()
else:
    sys.modules[__name__] = _impl
