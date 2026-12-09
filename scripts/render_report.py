"""Sync Mermaid diagrams into docs/report.md and export docs/report.html (+ PDF via headless Chrome).

    python scripts/render_report.py            # sync diagrams + write report.html
    python scripts/render_report.py --pdf      # also print docs/report.pdf (needs google-chrome/chromium + internet for CDN)

docs/diagrams/*.mmd is the single source of truth: each `<!-- diagram:NAME -->` marker in report.md is followed by a
```mermaid block that this script rewrites. The HTML renders Markdown with marked and diagrams with Mermaid (CDN).
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
MARKER = re.compile(r"(<!-- diagram:(\w+) -->)\n(?:\n?```mermaid\n.*?\n```\n)?", re.S)

HTML = """<!doctype html><html lang="vi"><head><meta charset="utf-8"><title>Báo cáo – Trợ lý tư vấn tour</title>
<style>
@page{size:A4;margin:12mm 12mm}
body{font:9.8pt/1.38 system-ui,"Segoe UI",Roboto,sans-serif;color:#1d2433;max-width:190mm;margin:0 auto}
h1{font-size:17pt;margin:0 0 6px}h2{font-size:13pt;margin:14px 0 4px;border-bottom:1px solid #d8dde6}h3{font-size:11pt;margin:10px 0 3px}
p,li{margin:3px 0}ul,ol{padding-left:20px;margin:3px 0}
table{border-collapse:collapse;width:100%;font-size:8.3pt;margin:5px 0;page-break-inside:avoid}
th,td{border:1px solid #d8dde6;padding:2px 5px;vertical-align:top;text-align:left}th{background:#f1f4f8}
code{font:8.8pt ui-monospace,Menlo,monospace;background:#f1f4f8;padding:0 3px;border-radius:3px}
.mermaid{text-align:center;margin:4px 0;page-break-inside:avoid}.mermaid svg{max-width:100%;height:auto}
.d-1_overview svg{max-height:88mm}.d-3_query svg{max-height:165mm}.d-2_ingest svg{max-height:170mm}
.pagebreak{page-break-before:always}
</style></head><body><div id="out">Đang dựng…</div>
<script src="https://cdn.jsdelivr.net/npm/marked/marked.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js"></script>
<script>
const MD = __MD__;
document.getElementById('out').innerHTML = marked.parse(MD);
mermaid.initialize({startOnLoad:false, securityLevel:'strict', theme:'neutral', flowchart:{useMaxWidth:true}});
(async () => {
  const blocks = [...document.querySelectorAll('code.language-mermaid')];
  for (const [i, c] of blocks.entries()) {
    const prev = c.parentElement.previousSibling, name = (prev && prev.nodeType === 8) ? prev.data.trim().replace('diagram:', '') : '';
    const {svg} = await mermaid.render('mm' + i, c.textContent);
    const div = document.createElement('div'); div.className = 'mermaid d-' + name; div.innerHTML = svg;
    c.parentElement.replaceWith(div);
  }
  document.title += ' ✓';
})();
</script></body></html>"""


def sync(md: str) -> str:
    def repl(m):
        src = (DOCS / "diagrams" / f"{m.group(2)}.mmd").read_text(encoding="utf-8").rstrip()
        return f"{m.group(1)}\n\n```mermaid\n{src}\n```\n"
    return MARKER.sub(repl, md)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", action="store_true")
    a = ap.parse_args(argv)
    path = DOCS / "report.md"
    md = sync(path.read_text(encoding="utf-8"))
    path.write_text(md, encoding="utf-8")
    html = DOCS / "report.html"
    html.write_text(HTML.replace("__MD__", json.dumps(md, ensure_ascii=False).replace("</", "<\\/")), encoding="utf-8")
    print(f"synced {len(MARKER.findall(md))} diagrams → {path.relative_to(ROOT)}; wrote {html.relative_to(ROOT)}")
    if a.pdf:
        chrome = next((shutil.which(c) for c in ("google-chrome", "chromium", "chromium-browser") if shutil.which(c)), None)
        if not chrome:
            sys.exit("no Chrome/Chromium found – open docs/report.html in a browser and print to PDF instead")
        pdf = DOCS / "report.pdf"
        subprocess.run([chrome, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", "--virtual-time-budget=20000",
                        f"--print-to-pdf={pdf}", html.as_uri()], check=True, capture_output=True, timeout=120)
        print(f"wrote {pdf.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
