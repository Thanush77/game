#!/usr/bin/env python3
"""Read-only source/input audit; never builds, signs, installs or runs Madeira.

Uses macOS curl's normal TLS verification for optional public-source requests.
Exit 0: listed input checks passed (NOT execution readiness).
Exit 2: missing/mismatched/unverified inputs or source adaptations remain.
Exit 1: unexpected audit failure. JSON goes to stdout; no device IDs or credentials.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def command(argv):
    try:
        p = subprocess.run(argv, capture_output=True, text=True, timeout=40)
        return p.stdout.strip() if p.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def fetch(url):
    # No auth, cookies, shell, scripts, redirects to non-HTTPS or disabled TLS.
    try:
        p = subprocess.run([
            "curl", "--silent", "--show-error", "--location", "--proto", "=https",
            "--proto-redir", "=https", "--connect-timeout", "10", "--max-time", "30",
            "--max-filesize", "4000000", "--write-out", "\n%{http_code}", url
        ], capture_output=True, timeout=35)
        body, _, status = p.stdout.rpartition(b"\n")
        code = int(status) if status.isdigit() else None
        return {
            "url": url, "httpStatus": code, "transportOK": p.returncode == 0,
            "sha256": hashlib.sha256(body).hexdigest() if p.returncode == 0 and code == 200 else None
        }, body
    except (OSError, subprocess.TimeoutExpired):
        return {"url": url, "httpStatus": None, "transportOK": False, "sha256": None}, b""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, default=ROOT / "ThirdParty/downloads/madeira")
    parser.add_argument("--verify-upstream", action="store_true",
                        help="Query pinned public GitHub commits and the Wine include")
    args = parser.parse_args()
    lock = json.loads((ROOT / "Docs/madeira-source-lock.json").read_text())
    checkout = args.checkout.resolve()
    checks = []

    def check(name, status, **details):
        checks.append({"name": name, "status": status, **details})

    # Require the checkout root itself; an absent/empty child must not resolve
    # to the parent project's Git repository and appear to be Madeira.
    is_repo = (checkout / ".git").exists()
    head = command(["git", "-C", str(checkout), "rev-parse", "HEAD"]) if is_repo else None
    check("reviewedCheckout", "PASS" if head == lock["commit"] else "BLOCKED",
          expectedCommit=lock["commit"], observedCommit=head)
    dirty = command(["git", "-C", str(checkout), "status", "--porcelain", "--untracked-files=no"]) if is_repo else None
    check("trackedSourcesUnmodified", "PASS" if dirty == "" else "UNVERIFIED")

    for sub in lock["submodules"]:
        tree = command(["git", "-C", str(checkout), "ls-tree", "HEAD", "--", sub["path"]]) if is_repo else None
        tokens = tree.split() if tree else []
        observed = tokens[2] if len(tokens) >= 3 and tokens[0] == "160000" else None
        check("gitlink:" + sub["path"], "PASS" if observed == sub["commit"] else "BLOCKED",
              expectedCommit=sub["commit"], observedCommit=observed)
        sub_root = checkout / sub["path"]
        local_commit = command(["git", "-C", str(sub_root), "rev-parse", "HEAD"]) if (sub_root / ".git").exists() else None
        check("localSubmodule:" + sub["path"], "PASS" if local_commit == sub["commit"] else "MISSING_OR_DIFFERENT",
              observedCommit=local_commit)
        if args.verify_upstream:
            evidence, body = fetch(f"https://api.github.com/repos/{sub['repository']}/commits/{sub['commit']}")
            try:
                returned = json.loads(body).get("sha")
            except (ValueError, AttributeError):
                returned = None
            ok = evidence["transportOK"] and evidence["httpStatus"] == 200 and returned == sub["commit"]
            check("publishedCommit:" + sub["path"], "PASS" if ok else "UNVERIFIED", **evidence)

    source = lock["wineSourceCheck"]
    if args.verify_upstream:
        wine = next(s for s in lock["submodules"] if s["path"] == "wine")
        base = f"https://raw.githubusercontent.com/{wine['repository']}/{wine['commit']}/"
        loader_evidence, loader = fetch(base + source["loader"])
        helper_evidence, _ = fetch(base + source["includedSource"])
        include = ('#include "' + Path(source["includedSource"]).name + '"').encode()
        required = loader_evidence["transportOK"] and loader_evidence["httpStatus"] == 200 and include in loader
        missing = helper_evidence["transportOK"] and helper_evidence["httpStatus"] == 404
        present = helper_evidence["transportOK"] and helper_evidence["httpStatus"] == 200
        check("wineIncludedSource", "BLOCKED" if required and missing else "PASS" if required and present else "UNVERIFIED",
              loaderIncludesHelper=bool(required), loader=loader_evidence, helper=helper_evidence,
              scope="Published source presence only; no generated-source or compile success is inferred.")
    else:
        check("publishedSources", "NOT_CHECKED", reason="Use --verify-upstream; offline results do not reuse stale network claims.")

    inputs = [
        "toolchains/llvm-mingw-20260421-ucrt-macos-universal/bin/arm64ec-w64-mingw32-clang",
        "toolchains/llvm-host-build/bin/llvm-tblgen",
        "toolchains/llvm-ios-build/lib/libLLVMCore.a",
        "app/Madeira/x86_64-vcruntime/vcruntime140.dll",
        "FEX/build-ios/FEXCore/Source/libFEXCore.a",
        "FEX/build-ios/FEXCore/Source/libFEXCore_Base.a",
        "FEX/build-ios/FEXCore/Source/libJemallocLibs.a",
        "FEX/build-ios/External/fmt/libfmt.a",
        "FEX/build-ios/External/cephes/libcephes_128bit.a",
        "FEX/build-ios/External/xxhash/cmake_unofficial/libxxhash.a",
        "FEX/build-ios/External/SoftFloat-3e/libsoftfloat_3e.a",
        "app/Madeira/libntdll_unix.a",
        "app/Madeira/libwineserver.a",
        "app/Madeira/libwin32u_unix.a",
        "app/Madeira/libdxmt_combined.a"
    ]
    check("selectedBuildInputs", "PASS" if all((checkout / p).is_file() for p in inputs) else "MISSING",
          missing=[p for p in inputs if not (checkout / p).is_file()],
          scope="Non-exhaustive input inventory; presence does not establish architecture, provenance or linkability.")

    for name, relative, marker in [
        ("remoteGPUPath", "app/Madeira/ContentView.swift", "DXMT_REMOTE_METAL"),
        ("memoryAccountingExemption", "app/Madeira/JITAllocator.c", "VM_LEDGER_FLAG_NO_FOOTPRINT")
    ]:
        path = checkout / relative
        found = path.is_file() and marker in path.read_text(errors="replace")
        check(name, "ADAPTATION_REQUIRED" if found else "UNVERIFIED", markerFound=found,
              file=relative, scope="Targeted source marker, not a complete security/local-rendering audit.")

    check("physicalIPhoneExecution", "NOT_TESTED", reason="This script does not access a device or execute a runtime.")
    report = {
        "schemaVersion": 1, "checkedAtUTC": datetime.now(timezone.utc).isoformat(),
        "scope": "MAC read-only candidate source/input audit; not a compiler or execution test",
        "candidateCommit": lock["commit"],
        "host": {"architecture": platform.machine(), "macOS": platform.mac_ver()[0],
                 "xcode": command(["xcodebuild", "-version"]),
                 "iOSSDK": command(["xcrun", "--sdk", "iphoneos", "--show-sdk-version"])},
        "checks": checks, "runtimeReady": False,
        "buildAttempted": False, "thirdPartyCodeExecuted": False, "deviceAccessed": False,
        "result": "BLOCKED" if any(c["status"] != "PASS" for c in checks) else "INPUT_CHECKS_PASS_ONLY"
    }
    print(json.dumps(report, indent=2))
    return 2 if report["result"] == "BLOCKED" else 0


if __name__ == "__main__":
    raise SystemExit(main())
