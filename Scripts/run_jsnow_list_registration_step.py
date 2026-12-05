#!/usr/bin/env python3
"""Qualify new receipt bindings, then replay without reloading frozen proofs.

Both stages use the same cached, source-bound inputs. Replay still verifies
the saved qualification receipt and all source hashes before native execution.
No guest checkpoint, skipped instruction or changed native limit is introduced.
"""
import sys
from pathlib import Path
import check_jsnow_list_registration_prefix as qualifier
import replay_jsnow_list_registration as replay


if __name__=='__main__':
    base=Path(__file__).resolve().parents[1]/'Reports/local/jsnow-gta-intake-20261109'
    sys.argv=[sys.argv[0],'--output',str(base/'list-registration-prefix-qualified-v1')]
    qualifier.main()
    sys.argv=[sys.argv[0],'--output',str(base/'gta-list-registration-startup-v1')]
    replay.main()
