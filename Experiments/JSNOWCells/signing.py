#!/usr/bin/env python3
"""The provisioning profile the iPhone app is signed with (an Apple ID without a paid membership gives seven days).
  signing.py pick BUNDLE    prints the path of the profile that lasts longest; how long it lasts goes to stderr. Exit 1: there is none, 4: it has ended
  signing.py state BUNDLE   the same in words
No key and no account is read or printed."""
import datetime as D, glob, os, plistlib, sys
FOLDERS = [os.path.expanduser('~/Library/Developer/Xcode/UserData/Provisioning Profiles'), os.path.expanduser('~/Library/MobileDevice/Provisioning Profiles')]


def read(path):
    """The profile's own list; it lies as plain text inside the signed file."""
    b = open(path, 'rb').read(); a = b.find(b'<?xml'); z = b.find(b'</plist>', a)
    return plistlib.loads(b[a:z + 8]) if 0 <= a < z else {}


def mine(bundle, folders=FOLDERS):
    out = []
    for f in folders:
        for p in glob.glob(os.path.join(f, '*.mobileprovision')):
            try: j = read(p)
            except Exception: continue
            if j.get('Entitlements', {}).get('application-identifier', '').split('.', 1)[-1] == bundle and isinstance(j.get('ExpirationDate'), D.datetime): out.append((j['ExpirationDate'].replace(tzinfo=D.timezone.utc), p))
    return sorted(out)


def words(end):
    left = (end - D.datetime.now(D.timezone.utc)).total_seconds(); at = end.astimezone().strftime('%d %B %Y, %H:%M (this Mac\'s time)')
    return f'the signing ended on {at}: the app does not open any more until it is renewed (renew_signing.sh)' if left <= 0 else f'the signing lasts until {at}: {int(left // 86400)} days {int(left % 86400 // 3600)} hours'


if __name__ == '__main__':
    if len(sys.argv) != 3: print(__doc__); sys.exit(2)
    have = mine(sys.argv[2])
    if not have: print(f'no profile for {sys.argv[2]} on this Mac: renew_signing.sh makes one', file=sys.stderr); sys.exit(1)
    end, path = have[-1]; dead = end <= D.datetime.now(D.timezone.utc)
    if sys.argv[1] == 'pick': print(path); print(words(end), file=sys.stderr)
    else: print(words(end))
    sys.exit(4 if dead else 0)
