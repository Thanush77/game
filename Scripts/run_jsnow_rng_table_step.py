#!/usr/bin/env python3
"""Qualify the 989-call adapter, then execute the matched random-table continuation."""
import sys
from pathlib import Path
import check_jsnow_rng_table_prefix as qualifier
import replay_jsnow_rng_table as replay

if __name__=='__main__':
    base=Path(__file__).resolve().parents[1]/'Reports/local/jsnow-gta-intake-20261109'
    sys.argv=[sys.argv[0],'--output',str(base/'rng-table-prefix-qualified-v1')]
    qualifier.main()
    sys.argv=[sys.argv[0],'--output',str(base/'gta-rng-table-startup-v1')]
    replay.main()
