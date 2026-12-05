#!/usr/bin/env python3
"""Check the existing Wine macOS driver's framework prerequisite against Apple SDKs.

This is a dependency probe, not a Wine build or proof that an iOS port is impossible.
Wine's cocoa_app.h imports AppKit/AppKit.h at the research revision in Docs.
"""
import json
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[1]
source = '#import <AppKit/AppKit.h>\nint main(void) { return 0; }\n'
results = []
for sdk, target in [("macosx", "x86_64-apple-macos13"), ("iphoneos", "arm64-apple-ios17")]:
    path = subprocess.check_output(["xcrun", "--sdk", sdk, "--show-sdk-path"], text=True).strip()
    result = subprocess.run(["xcrun", "clang", "-target", target, "-isysroot", path, "-fsyntax-only", "-x", "objective-c", "-"],
                            input=source, capture_output=True, text=True, timeout=120)
    errors = [line.split("error: ", 1)[1] for line in result.stderr.splitlines() if "error: " in line]
    results.append({"sdk": sdk, "target": target, "exitCode": result.returncode, "errors": errors})
report = {"scope": "MAC cross-compilation dependency probe, not a Wine build",
          "upstreamHeader": "dlls/winemac.drv/cocoa_app.h", "prerequisite": "AppKit/AppKit.h",
          "wineRevision": json.loads((root / "Docs/research-revisions.json").read_text())["Wine"]["reviewedCommit"],
          "results": results, "implication": "The existing desktop window driver requires a UIKit/iOS port; no iOS execution claim."}
print(json.dumps(report, indent=2))
