#!/usr/bin/env python3
import hashlib
import json
import platform
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[1]
def fetch(url):
    # Use macOS's configured certificate trust; never disable TLS verification.
    return subprocess.check_output(["/usr/bin/curl", "--fail", "--location", "--silent", "--show-error", "--max-time", "30", url])
metadata = json.loads(fetch("https://pypi.org/pypi/unicorn/2.1.4/json"))
artifacts = {item["filename"]: item for item in metadata["urls"]}
records = []
for wheel in (root / "ThirdParty/downloads").glob("unicorn-2.1.4-*.whl"):
    digest = hashlib.sha256(wheel.read_bytes()).hexdigest()
    expected = artifacts[wheel.name]["digests"]["sha256"]
    if digest != expected:
        raise SystemExit("Wheel hash does not match PyPI metadata")
    records.append({"filename": wheel.name, "sha256": digest, "url": artifacts[wheel.name]["url"]})
if not records:
    raise SystemExit("No matching wheel downloaded")
for license_name in ["COPYING", "COPYING.LGPL2", "COPYING_GLIB", "CREDITS.TXT"]:
    url = "https://raw.githubusercontent.com/unicorn-engine/unicorn/2.1.4/" + license_name
    (root / "ThirdParty/licenses" / ("unicorn-2.1.4-" + license_name)).write_bytes(fetch(url))
(root / "Reports/local/host-engine-install.json").write_text(json.dumps({
    "project": "Unicorn", "version": "2.1.4", "host": platform.machine(),
    "modifications": [], "artifacts": records
}, indent=2) + "\n")
print("Recorded and verified Unicorn 2.1.4 artifact; upstream notices retained")
