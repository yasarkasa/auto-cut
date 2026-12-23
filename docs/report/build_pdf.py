#!/usr/bin/env python3
"""Build Kahraman_YZM5110_Practical.pdf from REPORT-DRAFT.md.

Removes the draft box, turns `Source: [[file]]` tags into file paths and drops
other inline [[...]] tags, then renders with pandoc + headless Chrome.
Usage: python3 build_pdf.py REPORT-DRAFT.md out_dir
"""
import re, subprocess, sys, os, shutil
from pathlib import Path
src, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
s = open(src, encoding="utf-8").read()
s = re.sub(r"\n> \*\*DRAFT v[^\n]*\n", "\n", s)
s = s.replace(" `TODO: Eren to confirm wording.`", "")
def srcfix(m):
    return "Source: " + re.sub(r"\[\[([^\]:]*)(:[^\]]*)?\]\]", lambda t: "`" + t.group(1).strip() + "`", m.group(1))
s = re.sub(r"Source: ((?:[^\n](?!\n))*?\[\[.*?)(?=\. |\.\n|$)", srcfix, s, flags=re.M)
s = re.sub(r"\s*\[\[[^\]]*\]\](,\s*\[\[[^\]]*\]\])*", "", s)
s = s.replace("](../app.png)", "](app.png)")  # The screenshot is copied beside the page.
assert "[[" not in s and "TODO" not in s, "unresolved tag or TODO"
md = os.path.join(out, "report.md"); open(md, "w", encoding="utf-8").write(s)
here = os.path.dirname(os.path.abspath(__file__))
shutil.copy(os.path.join(here, "style.css"), out)
for extra in ("app.png",):
    for cand in (os.path.join(here, extra), os.path.join(here, "..", extra)):
        if os.path.exists(cand):
            shutil.copy(cand, os.path.join(out, extra)); break
figures = os.path.join(here, "figures")
if os.path.isdir(figures):
    shutil.copytree(figures, os.path.join(out, "figures"), dirs_exist_ok=True)
html = os.path.join(out, "report.html")
subprocess.run(["pandoc", md, "-s", "-c", "style.css", "-o", html,
                "--metadata", "pagetitle=Kahraman YZM5110 Practical"], check=True)
pdf = os.path.join(out, "Kahraman_YZM5110_Practical.pdf")
chrome = shutil.which("google-chrome") or shutil.which("chromium") or os.path.join(os.sep, "Applications", "Google Chrome.app", "Contents", "MacOS", "Google Chrome")
subprocess.run([chrome, "--headless", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer",
                f"--print-to-pdf={pdf}", Path(html).resolve().as_uri()], check=True, capture_output=True)
print(pdf)
