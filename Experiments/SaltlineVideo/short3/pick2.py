# Chooses one reading of each line and lays out the voice:  python3 pick2.py PREFIX h=5 a=4 ...   (numbers = which reading; table: tmp/v2_takes.json from voice2.py)
import sys, json
sys.argv_ = sys.argv[:]; sys.argv = ['x', 'none']
sys.path.insert(0, '/home/claude/w/shorts3'); import build2
A = json.load(open('/home/claude/w/shorts3/tmp/v2_takes.json')); pre = sys.argv_[1]; pk = dict(a.split('=') for a in sys.argv_[2:]); pick = {}
for l, text in build2.LINES:
    src = pk[l]; line = l
    if src.startswith('d2:'): line = 'd2'; src = src[3:]
    c = [t for t in A if t['line'] == line and t['voice'] == pre + src and t['ok']]; assert c, (l, src); pick[l] = dict(c[0])
build2.plan(pick)
