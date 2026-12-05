#!/usr/bin/env python3
"""Qualify the 849-call adapter, then execute the matched-page continuation."""
import sys
from pathlib import Path
import check_jsnow_registration_page_prefix as qualifier
import replay_jsnow_registration_page as replay

if __name__=='__main__':
    base=Path(__file__).resolve().parents[1]/'Reports/local/jsnow-gta-intake-20261109'
    sys.argv=[sys.argv[0],'--output',str(base/'registration-page-prefix-qualified-v1')]
    qualifier.main()
    sys.argv=[sys.argv[0],'--output',str(base/'gta-registration-page-startup-v1')]
    replay.main()
