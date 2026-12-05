# SPDX-License-Identifier: GPL-3.0-or-later
import base64
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[3]/"Scripts"))
from approve_hallow_catalog_qr import validate_state


class CatalogQROriginTests(unittest.TestCase):
    def setUp(self):
        self.now=datetime.now(timezone.utc)
        self.token=bytes(range(32))
        self.state={"state":"authorizationStateWaitOtherDeviceConfirmation","bundle":"local.HaloCubeNode",
            "build":"20261028000000","apiID":7,"nonce":"a"*32,"createdUTC":self.now.isoformat(),
            "link":"tg://login?token="+base64.urlsafe_b64encode(self.token).decode().rstrip("=")}

    def check(self, value):
        return validate_state(value,"20261028000000","a"*32,7,self.now)

    def test_exact_local_run_state_accepts_only_its_token(self):
        self.assertEqual(self.check(self.state),self.token)

    def test_other_app_build_nonce_api_or_auth_phase_rejected(self):
        for key,bad in [("bundle","other.app"),("build","old"),("nonce","b"*32),("apiID",8),("state","authorizationStateReady")]:
            state={**self.state,key:bad}
            with self.subTest(key=key),self.assertRaises(ValueError):self.check(state)

    def test_expired_future_or_naive_state_rejected(self):
        for time in [self.now-timedelta(seconds=26),self.now+timedelta(seconds=3),self.now.replace(tzinfo=None)]:
            with self.assertRaises(ValueError):self.check({**self.state,"createdUTC":time.isoformat()})

    def test_external_ambiguous_or_malformed_link_rejected(self):
        for link in [self.state["link"].replace("tg://","https://"),self.state["link"]+"&token=extra",
            self.state["link"]+"#fragment",self.state["link"].replace("login?","login/path?"),
            "tg://login?token=x","tg://login?other=abc"]:
            with self.subTest(link=link),self.assertRaises(ValueError):self.check({**self.state,"link":link})
