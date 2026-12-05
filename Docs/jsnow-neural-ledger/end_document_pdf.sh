#!/bin/zsh
# Make Docs/JSNOW-END-DOCUMENT.pdf from the .md. The fill markers (HTML comments) are left out of the PDF.
set -e
HERE=${0:A:h}; ROOT=${HERE:h:h}; T=$(mktemp -d)
python3 -c 'import re,sys; open(sys.argv[2],"w").write(re.sub(r"<!-- /?[\w-]+ -->\n?", "", open(sys.argv[1]).read()))' $ROOT/Docs/JSNOW-END-DOCUMENT.md $T/end.md
python3 $HERE/make_pdf.py $T/end.md $T/end.html
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless --disable-gpu --no-pdf-header-footer --print-to-pdf=$ROOT/Docs/JSNOW-END-DOCUMENT.pdf file://$T/end.html > /dev/null 2>&1
ls -l $ROOT/Docs/JSNOW-END-DOCUMENT.pdf
