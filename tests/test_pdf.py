"""``report.pdf``: the Markdown report, typeset, saying nothing it does not."""

from __future__ import annotations

import pymupdf

from reprolens.reporting import pdf

REPORT = """# Reproducibility readiness: demo

**87% documented** at 70% coverage. Nothing here was *executed*.

| criterion | points | of |
|---|---|---:|
| data availability | 14-18 | 20 |

## Before you start

### Major issues (2)

- Pin `samtools`. The paper names it and never versions it.
  - *software version missing* — samtools is used to extract reads
- Recover a value for `--min_*_len*`.
"""


class TestTheMarkdownSubset:
    def test_headings_lists_and_tables(self):
        html = pdf.to_html(REPORT)
        assert "<h1>Reproducibility readiness: demo</h1>" in html
        assert "<h3>Major issues (2)</h3>" in html
        assert html.count("<ul>") == 2  # one nested list
        assert "<th>criterion</th>" in html and "<td>14-18</td>" in html

    def test_inline_marks(self):
        html = pdf.to_html(REPORT)
        assert "<b>87% documented</b>" in html
        assert "<i>executed</i>" in html
        assert "<code>samtools</code>" in html

    def test_asterisks_inside_code_are_not_emphasis(self):
        assert "<code>--min_*_len*</code>" in pdf.to_html(REPORT)

    def test_text_is_escaped(self):
        assert "&lt;script&gt;" in pdf.to_html("a <script> tag")


class TestThePdf:
    def test_every_line_of_the_report_is_in_it(self):
        doc = pymupdf.open(stream=pdf.render(REPORT, title="demo"), filetype="pdf")
        text = " ".join(page.get_text() for page in doc).replace("\n", " ")
        for phrase in ("Reproducibility readiness: demo", "Before you start", "samtools", "14-18"):
            assert phrase in text
        assert "1 / 1" in text
        assert doc.metadata["title"] == "demo"
