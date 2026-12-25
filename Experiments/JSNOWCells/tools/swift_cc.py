"""Turns the plain classes of a Swift file (numbers, SIMD vectors, arrays, no closures or optionals) into C++, line for line, so that
the very code that runs on the phone can be run and measured here, where there is no Swift compiler.
  cpp = classes(open('Drive.swift').read(), ['DriveCar', 'DriveHands'])      then compile it with PRELUDE before it (build())
It is not a Swift compiler: it does not check types, and whatever it cannot read makes the C++ compiler stop with an error."""
import re, subprocess, hashlib, pathlib, os

T = {'Float': 'float', 'Double': 'double', 'Int': 'int', 'Bool': 'bool', 'UInt32': 'uint32_t', 'Int32': 'int32_t', 'Void': 'void',
     'SIMD2<Float>': 'F2', 'SIMD3<Float>': 'F3', 'SIMD4<Float>': 'F4', 'SIMD2<Double>': 'D2', 'SIMD3<Double>': 'D3',
     'UnsafeMutablePointer<Float>': 'float*', 'UnsafePointer<Float>': 'const float*', 'UnsafePointer<Int16>': 'const int16_t*', 'UnsafeMutablePointer<UInt32>': 'uint32_t*', '[Float]': 'std::vector<float>', '[Double]': 'std::vector<double>'}

PRELUDE = r'''
#include <cmath>
#include <cstdint>
#include <cstring>
#include <vector>
#include <algorithm>
template <class R> struct V2 { R x, y; V2(R a = 0, R b = 0) : x(a), y(b) {} template <class Q> explicit V2(V2<Q> o) : x(R(o.x)), y(R(o.y)) {}
  R &operator[](int i) { return i ? y : x; } R operator[](int i) const { return i ? y : x; } };
template <class R> struct V3 { R x, y, z; V3(R a = 0, R b = 0, R c = 0) : x(a), y(b), z(c) {} template <class Q> explicit V3(V3<Q> o) : x(R(o.x)), y(R(o.y)), z(R(o.z)) {} };
template <class R> V2<R> operator+(V2<R> a, V2<R> b) { return V2<R>(a.x + b.x, a.y + b.y); } template <class R> V2<R> operator-(V2<R> a, V2<R> b) { return V2<R>(a.x - b.x, a.y - b.y); }
template <class R, class K> V2<R> operator*(V2<R> a, K k) { return V2<R>(a.x * R(k), a.y * R(k)); } template <class R> void operator+=(V2<R> &a, V2<R> b) { a = a + b; } template <class R> void operator-=(V2<R> &a, V2<R> b) { a = a - b; }
template <class R> bool operator==(V2<R> a, V2<R> b) { return a.x == b.x && a.y == b.y; } template <class R> bool operator!=(V2<R> a, V2<R> b) { return !(a == b); }
template <class R> V3<R> operator+(V3<R> a, V3<R> b) { return V3<R>(a.x + b.x, a.y + b.y, a.z + b.z); } template <class R> V3<R> operator-(V3<R> a, V3<R> b) { return V3<R>(a.x - b.x, a.y - b.y, a.z - b.z); }
template <class R, class K> V3<R> operator*(V3<R> a, K k) { return V3<R>(a.x * R(k), a.y * R(k), a.z * R(k)); } template <class R> void operator+=(V3<R> &a, V3<R> b) { a = a + b; }
using F2 = V2<float>; using D2 = V2<double>; using F3 = V3<float>; using D3 = V3<double>;
struct F4 { float v[4]; float &x, &y, &z, &w; F4(float a = 0, float b = 0, float c = 0, float d = 0) : v{a, b, c, d}, x(v[0]), y(v[1]), z(v[2]), w(v[3]) {} F4(const F4 &o) : F4(o.v[0], o.v[1], o.v[2], o.v[3]) {}
  F4 &operator=(const F4 &o) { memcpy(v, o.v, 16); return *this; } float &operator[](int i) { return v[i]; } float operator[](int i) const { return v[i]; } };
template <class R> R simd_dot(V2<R> a, V2<R> b) { return a.x * b.x + a.y * b.y; } template <class R> R simd_dot(V3<R> a, V3<R> b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
template <class R> R simd_length(V2<R> a) { return std::sqrt(simd_dot(a, a)); } template <class R> R simd_length(V3<R> a) { return std::sqrt(simd_dot(a, a)); }
// (Swift works in the type of its variables: a Float and a plain number give a Float, a Double and a plain number a Double)
inline float max(float a, float b) { return a > b ? a : b; } inline float min(float a, float b) { return a < b ? a : b; } inline int max(int a, int b) { return a > b ? a : b; } inline int min(int a, int b) { return a < b ? a : b; }
inline double max(double a, double b) { return a > b ? a : b; } inline double min(double a, double b) { return a < b ? a : b; }
template <class A, class B> auto max(A a, B b) { using C = decltype(a + b); return max(C(a), C(b)); } template <class A, class B> auto min(A a, B b) { using C = decltype(a + b); return min(C(a), C(b)); }
#define UN(f) inline float s_##f(float x) { return std::f(x); } inline double s_##f(double x) { return std::f(x); } inline float s_##f(int x) { return std::f(float(x)); }
UN(sin) UN(cos) UN(tan) UN(atan) UN(asin) UN(acos) UN(exp) UN(tanh) UN(sqrt) UN(log)
inline float s_abs(float x) { return std::fabs(x); } inline double s_abs(double x) { return std::fabs(x); } inline int s_abs(int x) { return x < 0 ? -x : x; }
template <class A, class B> auto s_pow(A a, B b) { using C = decltype(a * b * 1.0f); return std::pow(C(a), C(b)); } template <class A, class B> auto s_atan2(A a, B b) { using C = decltype(a * b * 1.0f); return std::atan2(C(a), C(b)); }
inline float down_(float x) { return std::floor(x); } inline double down_(double x) { return std::floor(x); }
template <class A> A rest_(A x, double m) { return A(std::fmod(x, A(m))); }
'''
CALLS = r'\b(sin|cos|tan|atan|asin|acos|exp|tanh|sqrt|log|abs|pow|atan2)\('


def strip(src):
    out = []
    for l in src.split('\n'):
        q = False; k = 0
        while k < len(l):
            if l[k] == '"': q = not q
            if not q and l[k:k + 2] == '//': break
            k += 1
        out.append(l[:k].rstrip())
    return '\n'.join(out)


def body(src, name):
    m = re.search(r'\b(?:final class|class|struct|enum) ' + name + r'\b[^{]*\{', src); k = m.end(); d = 1
    while d: d += {'{': 1, '}': -1}.get(src[k], 0); k += 1
    return src[m.end():k - 1]


def split(s, sep):
    out = []; d = 0; cur = ''; k = 0
    while k < len(s):
        c = s[k]
        if c in '([': d += 1
        if c in ')]': d -= 1
        if c == sep and d == 0: out.append(cur); cur = ''
        else: cur += c
        k += 1
    return out + [cur]


def expr(e, cls):
    e = re.sub(r'(\d)_(?=\d)', r'\1', e)
    for a in ('SIMD2<Float>', 'SIMD3<Float>', 'SIMD4<Float>', 'SIMD2<Double>', 'SIMD3<Double>'): e = e.replace(a, T[a])
    e = re.sub(r'\[Float\]\(repeating: ([^,]+), count: ([^)]+)\)', r'std::vector<float>(\2, \1)', e)
    e = re.sub(r'\[Double\]\(repeating: ([^,]+), count: ([^)]+)\)', r'std::vector<double>(\2, \1)', e)
    e = re.sub(r'Int32\(bitPattern: ', 'int32_t(', e); e = re.sub(r'(?<![\w)])\.pi\b', '3.14159265358979', e); e = e.replace('.pointee', '[0]').replace('Float.pi', '3.14159265358979').replace('Double.pi', '3.14159265358979')
    e = re.sub(r'([(,]\s*)([a-z]\w*): ', r'\1', e)                                       # the names before the values of a call
    e = re.sub(r'\bFloat\(', 'float(', e); e = re.sub(r'\bDouble\(', 'double(', e); e = re.sub(r'\bInt\(', 'int(', e); e = re.sub(r'\bUInt32\(', 'uint32_t(', e)
    for f, g in (('.rounded(.down)', 'down_'), ('.squareRoot()', 's_sqrt'), ('.isFinite', 'std::isfinite')):
        while f in e:
            k = e.index(f); j = k - 1
            if e[j] in ')]':
                d = 0
                while True:
                    d += {')': 1, ']': 1, '(': -1, '[': -1}.get(e[j], 0)
                    if d == 0: break
                    j -= 1
                j -= 1
            while j >= 0 and re.match(r'[\w.]', e[j]): j -= 1
            e = e[:j + 1] + g + '(' + e[j + 1:k] + ')' + e[k + len(f):]
    m = re.search(r'([\w.\[\]]+)\.truncatingRemainder\(dividingBy: |([\w.\[\]]+)\.truncatingRemainder\(', e)
    if m: e = e[:m.start()] + 'rest_(' + (m.group(1) or m.group(2)) + ', ' + e[m.end():]
    e = re.sub(CALLS, r's_\1(', e); e = e.replace('.count', '.size()')
    e = re.sub(r'\b(' + '|'.join(cls) + r')\.', r'\1::', e) if cls else e
    e = re.sub(r'([(,]\s*)&(?=[a-z])', r'\1', e)                                          # a value handed over to be changed
    e = re.sub(r'&([*+-])', r'\1', e)                                                     # &* and &+: whole numbers that may run over
    return e.replace('inout ', '')


def params(p, cls):
    out = []
    for q in split(p, ','):
        if not q.strip(): continue
        n, t = q.split(':', 1); n = n.split()[-1]; t = t.strip(); ref = t.startswith('inout '); t = t.replace('inout ', ''); dv = ''
        if '=' in t: t, dv = [x.strip() for x in t.split('=', 1)]
        c = T.get(t, t); out.append(('' if not c.startswith('std') else 'const ') + c + ('&' if ref or c.startswith('std') else '') + ' ' + n + (' = ' + expr(dv, cls) if dv else ''))
    return ', '.join(out)


def guess(e, cls):
    e = e.strip()
    if e in ('true', 'false') or re.search(r'[<>]=? |==|&&|\|\|', e) and '?' not in e: return 'bool'
    m = re.match(r'(SIMD\d<\w+>)\(', e)
    if m: return T[m[1]]
    if re.match(r'\[Float\]\(', e): return 'std::vector<float>'
    if re.match(r'-?\d+$', e): return 'int'
    if re.match(r'-?[\d_.]+$', e): return 'double'
    return None


def let(st, infn, cls):
    m = re.match(r'(static |lazy )?(let|var) (.*)$', st, re.S); out = []; pend = []
    for p in split(m[3], ','):
        if '=' in p: n, e = p.split('=', 1)
        else: n, e = p, None
        n = n.strip(); t = None
        if ':' in n: n, t = [x.strip() for x in n.split(':', 1)]
        if t is None and e is None: pend.append(n); continue
        c = T.get(t, t) if t else guess(e, cls)
        if c is None:
            if infn: c = 'auto'
            else: raise SystemExit('no type for: ' + st)
        if m[1] and c == 'std::vector<float>': out.append('inline static const float %s[] = {%s}' % (n, expr(e, cls).strip()[1:-1])); continue
        for q in pend: out.append(c + ' ' + q)
        pend = []; v = '' if e is None else ' = ' + (re.sub(r'^\s*\[(.*)\]\s*$', r'{\1}', expr(e, cls)) if c.startswith('std') else '%s(%s)' % (c, expr(e, cls).strip()) if c in ('float', 'double', 'int') else expr(e, cls).strip())
        out.append(('inline static ' if m[1] and m[1].startswith('static') else '') + ('const ' if m[2] == 'let' and (infn or m[1]) else '') + c + ' ' + n + v)
    return '; '.join(out)


def one(name, src, cls):
    s = re.sub(r'\b(private\(set\)|private|@inline\(__always\)|fileprivate|public|override|unowned (?=let|var)|weak (?=let|var)) ?', '', body(src, name)); s = re.sub(r'\n(\s*[?:&|+*/-] )', r' \1', s)
    out = []; cur = ''; k = 0; d = 0; stack = []; fn = 0
    def flush(end=';'):
        nonlocal cur
        t = cur.strip(); cur = ''
        if not t: return
        if re.match(r'(static |lazy )?(let|var) ', t): out.append(let(t, fn > 0, cls) + ';')
        elif re.match(r'return\b', t): out.append(('return ' + expr(t[6:], cls).strip()).strip() + ';')
        else: out.append(expr(t, cls) + ';')
    while k < len(s):
        c = s[k]
        if c in '([': d += 1
        if c in ')]': d -= 1
        if c == '{' and d == 0:
            h = cur.strip(); cur = ''; kind = 'block'
            m = re.match(r'(static )?func (\w+)(?:<[^>]*>)?\((.*)\)\s*(?:->\s*(.+))?$', h, re.S); g = re.match(r'(static )?var (\w+):\s*(.+?)$', h); i = re.match(r'init\??\((.*)\)$', h, re.S)
            if m: kind = 'fn'; out.append('%s%s %s(%s) {' % (m[1] or '', T.get((m[4] or 'Void').strip(), (m[4] or 'void').strip()), m[2], params(m[3], cls)))
            elif i: kind = 'fn'; out.append('%s(%s) {' % (name, params(i[1], cls)))
            elif g and fn == 0: kind = 'get'; out.append('%s%s %s_get() {' % (g[1] or '', T.get(g[3].strip(), g[3].strip()), g[2]))
            else:
                p = re.match(r'(else )?if (.*)$', h, re.S); f = re.match(r'for (\w+) in (.+?)(\.\.<|\.\.\.)(.+)$', h); gd = re.match(r'guard (.*) else$', h, re.S); w = re.match(r'while (.*)$', h, re.S)
                cond = lambda q: ' && '.join('(' + expr(x.strip(), cls) + ')' for x in split(q, ','))
                if p: out.append('%sif (%s) {' % (p[1] or '', cond(p[2])))
                elif f: v = f[1] if f[1] != '_' else 'q%d_' % k; out.append('for (int %s = %s; %s %s %s; %s++) {' % (v, expr(f[2], cls), v, '<' if f[3] == '..<' else '<=', expr(f[4], cls), v))
                elif gd: out.append('if (!(%s)) {' % cond(gd[1]))
                elif w: out.append('while (%s) {' % cond(w[1]))
                elif h in ('else', 'do', ''): out.append('else {' if h == 'else' else '{')
                elif h.startswith('struct '): kind = 'struct'; out.append(h.split(':')[0] + ' {')
                else: raise SystemExit('cannot read: ' + h)
            stack.append(kind); fn += kind in ('fn', 'get') or (fn > 0 and kind == 'block')
        elif c == '}' and d == 0:
            last = cur.strip(); kind = stack.pop()
            if kind in ('fn', 'get') and last and not re.match(r'(return|let|var)\b', last) and '=' not in re.sub(r'[=<>!]=', '', last) and out and re.match(r'(static )?(?!void)\S+ \w+\(', out[-1]): cur = 'return ' + last
            flush(); out.append('};' if kind == 'struct' else '}'); fn -= kind in ('fn', 'get') or (fn > 0 and kind == 'block')
        elif (c == ';' or c == '\n') and d == 0:
            t = cur.rstrip()
            if c == '\n' and (t.endswith((',', '=', '+', '-', '*', '/', '?', '&&', '||')) or not t.strip()): cur = t + ' ' if t.strip() else ''
            else: flush()
        else: cur += c
        k += 1
    flush(); got = '\n'.join(out)
    for g in set(re.findall(r'\b(\w+)_get\(\)', got)): got = re.sub(r'(?<![\w.])%s\b(?!_get)(?!\()' % g, g + '_get()', got)
    return 'struct %s {\n%s\n};\n' % (name, got)


def classes(src, names):
    s = strip(src); return '\n'.join(one(n, s, names) for n in names)


def build(cpp, tag='drive', where=None):
    """Compiles the C++ to a shared library (kept by its content) and gives its path."""
    d = pathlib.Path(where or os.environ.get('TMPDIR', '/tmp')) / 'saltline-drive-test'; d.mkdir(exist_ok=True); h = hashlib.sha1((PRELUDE + cpp).encode()).hexdigest()[:12]; so = d / ('%s-%s.so' % (tag, h))
    if not so.exists():
        c = d / ('%s-%s.cpp' % (tag, h)); c.write_text(PRELUDE + cpp)
        r = subprocess.run(['g++', '-std=c++17', '-O2', '-w', '-fsingle-precision-constant', '-fwrapv', '-shared', '-fPIC', str(c), '-o', str(so)], capture_output=True, text=True)
        if r.returncode: raise SystemExit('the C++ made from the Swift does not compile (%s):\n%s' % (c, r.stderr[:6000]))
    return str(so)
