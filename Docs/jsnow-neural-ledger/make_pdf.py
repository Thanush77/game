"""Render Docs/JSNOW-ONE-PLAN.md to HTML for printing to PDF (headings, paragraphs, tables, lists, code blocks).
Usage: python3 make_pdf.py IN.md OUT.html ; then print OUT.html to PDF with headless Chrome."""
import html, re, sys
from pathlib import Path

ITEM = re.compile(r'^(\s*)(-|\d+\.)\s+(.*)')
CSS = '''@page{size:A4;margin:15mm 15mm 16mm 15mm}
body{font:10.3pt/1.42 -apple-system,"Helvetica Neue",Helvetica,Arial,sans-serif;color:#111;margin:0}
h1{font-size:23pt;margin:0 0 3pt}h2{font-size:14pt;margin:15pt 0 5pt;padding-top:7pt;border-top:1.2pt solid #111;page-break-after:avoid}
p{margin:5pt 0}ul,ol{margin:4pt 0;padding-left:17pt}li{margin:2.5pt 0}
table{border-collapse:collapse;width:100%;margin:6pt 0;font-size:8.9pt;line-height:1.32}
th,td{border:.6pt solid #888;padding:3pt 5pt;vertical-align:top;text-align:left}th{background:#e9edf3}
tr{page-break-inside:avoid}pre{font:7.3pt/1.35 Menlo,monospace;background:#f3f4f6;border:.6pt solid #bbb;padding:6pt;white-space:pre;overflow:hidden;page-break-inside:avoid}
code{font:8.6pt Menlo,monospace;background:#f1f2f4;padding:0 2pt;overflow-wrap:anywhere}'''


def inline(t):
    t = html.escape(t, quote=False)
    t = re.sub(r'`([^`]+)`', r'<code>\1</code>', t)
    t = re.sub(r'\*\*([^*]+)\*\*', r'<b>\1</b>', t)
    return re.sub(r'(?<![\w*])\*([^*]+)\*(?![\w*])', r'<i>\1</i>', t)


def convert(md):
    out, stack, para, lines, i = [], [], [], md.split('\n'), 0
    def close(to=-1):
        while stack and stack[-1][0] > to: out.append('</li></%s>' % stack.pop()[1])
    def flush():
        if para: out.append('<p>'+inline(' '.join(para))+'</p>'); para.clear()
    while i < len(lines):
        l = lines[i]; m = ITEM.match(l)
        if l.startswith('```'):
            flush(); close(); j = i+1
            while not lines[j].startswith('```'): j += 1
            out.append('<pre>'+html.escape('\n'.join(lines[i+1:j]))+'</pre>'); i = j+1
        elif l.startswith('#'):
            flush(); close(); n = len(l)-len(l.lstrip('#')); out.append(f'<h{n}>{inline(l[n:].strip())}</h{n}>'); i += 1
        elif l.startswith('|'):
            flush(); close(); rows = []
            while i < len(lines) and lines[i].startswith('|'):
                rows.append([c.strip() for c in lines[i].strip().strip('|').split('|')]); i += 1
            out.append('<table><thead><tr>'+''.join(f'<th>{inline(c)}</th>' for c in rows[0])+'</tr></thead><tbody>')
            out += ['<tr>'+''.join(f'<td>{inline(c)}</td>' for c in r)+'</tr>' for r in rows[2:]]
            out.append('</tbody></table>')
        elif m:
            flush(); ind = len(m.group(1)); tag = 'ul' if m.group(2) == '-' else 'ol'
            if stack and ind > stack[-1][0]: out.append(f'<{tag}>'); stack.append((ind, tag))
            else:
                close(ind)
                if stack and stack[-1][0] == ind: out.append('</li>')
                else: out.append(f'<{tag}>'); stack.append((ind, tag))
            out.append('<li>'+inline(m.group(3))); i += 1
        elif not l.strip():
            flush(); k = i+1
            while k < len(lines) and not lines[k].strip(): k += 1
            if not (k < len(lines) and ITEM.match(lines[k])): close()
            i += 1
        else:
            if stack and l.startswith(' '): out.append(' '+inline(l.strip()))
            else: close(); para.append(l.strip())
            i += 1
    flush(); close(); return '\n'.join(out)


if __name__ == '__main__':
    src = Path(sys.argv[1]).read_text()
    title = src.split('\n', 1)[0].lstrip('# ').strip()
    Path(sys.argv[2]).write_text(f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>{html.escape(title)}</title><style>{CSS}</style></head><body>{convert(src)}</body></html>')
