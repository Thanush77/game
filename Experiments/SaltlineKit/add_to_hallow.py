"""Add SaltlineKit.framework to an existing signed HALLOW.app, rename it, and sign it for the iPhone.

The app's own code and resources are not changed (Info.plist gets the display name and the URL name hallow-library). Its executable gets one extra weak load command
(@executable_path/Frameworks/SaltlineKit.framework/SaltlineKit); weak means HALLOW still starts if the framework is absent.
The app is signed with the same entitlements it already has (keychain group kept, so HALLOW's Telegram session stays).

usage: python3 -I add_to_hallow.py SOURCE.app OUT_DIR PROFILE.mobileprovision IDENTITY_SHA1 DISPLAY_NAME
"""
import hashlib, plistlib, shutil, struct, subprocess, sys
from pathlib import Path

LC_LOAD_WEAK_DYLIB = 0x18 | 0x80000000
DYLIB = b"@executable_path/Frameworks/SaltlineKit.framework/SaltlineKit"
FRAMEWORK = Path(__file__).resolve().parent / "build/SaltlineKit.framework"


def run(*cmd):
    return subprocess.run([str(c) for c in cmd], check=True, capture_output=True).stdout


def add_load_command(executable: Path):
    data = bytearray(executable.read_bytes())
    magic, cputype, _, filetype, ncmds, sizeofcmds, flags = struct.unpack_from("<IiiIIII", data, 0)
    assert magic == 0xFEEDFACF, "expected a thin 64-bit Mach-O"
    header = 32
    offset, first_section = header, len(data)
    for _ in range(ncmds):
        cmd, cmdsize = struct.unpack_from("<II", data, offset)
        if cmd in (0xC, LC_LOAD_WEAK_DYLIB) and DYLIB in data[offset:offset + cmdsize]:
            print("load command already present"); return
        if cmd == 0x19:  # LC_SEGMENT_64: find the first section's file offset (end of header padding)
            nsects = struct.unpack_from("<I", data, offset + 64)[0]
            for s in range(nsects):
                sect = offset + 72 + s * 80
                sect_offset = struct.unpack_from("<I", data, sect + 48)[0]
                if sect_offset:
                    first_section = min(first_section, sect_offset)
        if cmd == 0x1D:
            raise SystemExit("remove the code signature first")
        offset += cmdsize
    name = DYLIB + b"\0"
    size = (24 + len(name) + 7) // 8 * 8
    command = struct.pack("<IIIIII", LC_LOAD_WEAK_DYLIB, size, 24, 2, 0x10000, 0x10000) + name
    command += b"\0" * (size - len(command))
    end = header + sizeofcmds
    assert end + size <= first_section, "no room in the Mach-O header"
    assert all(b == 0 for b in data[end:end + size]), "header padding is not empty"
    data[end:end + size] = command
    struct.pack_into("<II", data, 16, ncmds + 1, sizeofcmds + size)
    executable.write_bytes(bytes(data))


def main():
    source, out_dir, profile, identity, display = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4], sys.argv[5]
    assert (FRAMEWORK / "SaltlineKit").exists(), "run build.sh first"
    out_dir.mkdir(parents=True, exist_ok=True)
    app = out_dir / "HALLOW.app"
    if app.exists():
        shutil.rmtree(app)
    run("cp", "-cR", source, app)
    rights = plistlib.loads(run("codesign", "-d", "--entitlements", ":-", source))
    info = plistlib.loads((app / "Info.plist").read_bytes())
    executable = app / info["CFBundleExecutable"]

    run("codesign", "--remove-signature", executable)
    add_load_command(executable)
    frameworks = app / "Frameworks"
    frameworks.mkdir(exist_ok=True)
    shutil.copytree(FRAMEWORK, frameworks / "SaltlineKit.framework")

    info["CFBundleDisplayName"] = display
    # SALTLINE's pause menu opens HALLOW again by this name (Sources-card/SaltlineCard.swift); what HALLOW had of its own stays
    types = [t for t in info.get("CFBundleURLTypes", []) if "hallow-library" not in t.get("CFBundleURLSchemes", [])]
    info["CFBundleURLTypes"] = types + [{"CFBundleURLName": "local.hallow.library", "CFBundleURLSchemes": ["hallow-library"]}]
    (app / "Info.plist").write_bytes(plistlib.dumps(info, fmt=plistlib.FMT_BINARY))
    shutil.copyfile(profile, app / "embedded.mobileprovision")
    (out_dir / "Rights.plist").write_bytes(plistlib.dumps(rights))

    run("codesign", "--force", "--sign", identity, "--timestamp=none", frameworks / "SaltlineKit.framework")
    run("codesign", "--force", "--sign", identity, "--entitlements", out_dir / "Rights.plist",
        "--generate-entitlement-der", "--timestamp=none", app)
    run("codesign", "--verify", "--deep", "--strict", app)
    assert plistlib.loads(run("codesign", "-d", "--entitlements", ":-", app)) == rights
    print("signed", app, "display name:", display, "entitlements unchanged:", rights.get("keychain-access-groups"))


if __name__ == "__main__":
    main()
