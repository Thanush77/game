#!/usr/bin/env python3
"""Qualify the window/18098-call adapter, then execute the qualified window continuation."""
import sys
from pathlib import Path
import check_jsnow_rng_window_prefix_v2 as qualifier
import replay_jsnow_rng_window_v2 as replay

if __name__=='__main__':
    base=Path(__file__).resolve().parents[1]/'Reports/local/jsnow-gta-intake-20261109'
    sys.argv=[sys.argv[0],'--output',str(base/'rng-window-prefix-qualified-v2')]
    qualifier.main()
    sys.argv=[sys.argv[0],'--output',str(base/'gta-rng-window-startup-v2')]
    replay.main()
