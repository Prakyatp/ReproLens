"""Build the online example: one finished audit, served as static files.

    uv run python scripts/build_example.py output/mates

Writes ``docs/example/``: the app's own page with the audit embedded in it,
the figures it read, and the PDF report. There is no server behind it, so
nothing can be uploaded and nothing is run; GitHub Pages serves it as is.

The audit must already exist (``reprolens-audit paper.pdf --out output/``).
The paper itself is never copied, only what the audit wrote about it.
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from reprolens.reporting import pdf, view

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "app" / "static" / "index.html"
INSTALL = "https://github.com/Prakyatp/ReproLens#quickstart"

# What the example says about its source; the paper's licence asks for this.
NOTES = {
    "mates": (
        "It is the audit of MATES (Wang, Zheng, Zhang et al., Nature Communications 15, "
        "2024, doi:10.1038/s41467-024-53114-7). Figures are reproduced unmodified from "
        "the article under CC BY-NC-ND 4.0."
    ),
}


def build(result: Path, out: Path) -> Path:
    stem = result.name
    body = {"id": "example", "name": f"{stem}.pdf", "supplements": [], "view": view.build(result)}
    if out.exists():
        shutil.rmtree(out)
    (out / "figures").mkdir(parents=True)
    for figure in body["view"]["figures"]:
        if figure.get("image"):
            shutil.copy2(result / "figures" / figure["image"], out / "figures" / figure["image"])
    report = (result / "report.md").read_text()
    (out / f"{stem}-reprolens.pdf").write_bytes(pdf.render(report, title=stem))

    example = {
        "body": body,
        "pdf": f"{stem}-reprolens.pdf",
        "install": INSTALL,
        "note": NOTES.get(stem, f"It is the audit of {stem}."),
    }
    # "</" cannot appear inside the inline script, or the browser ends it early.
    payload = json.dumps(example).replace("</", "<\\/")
    page = PAGE.read_text().replace(
        "<script>", f"<script>window.REPROLENS_EXAMPLE = {payload};</script>\n<script>", 1
    )
    page = page.replace("<title>ReproLens</title>", f"<title>ReproLens · example: {stem}</title>")
    (out / "index.html").write_text(page)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("result", type=Path, help="an audit's output directory, e.g. output/mates")
    parser.add_argument("--out", type=Path, default=ROOT / "docs" / "example")
    args = parser.parse_args()
    if not (args.result / "assessment.json").is_file():
        parser.error(f"{args.result} holds no finished audit")
    print(build(args.result, args.out))


if __name__ == "__main__":
    main()
