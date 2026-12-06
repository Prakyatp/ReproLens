"""``report.pdf`` -- the Markdown report, typeset.

The PDF is made from ``report.md`` and nothing else, so it cannot say anything
the Markdown report does not. Only the subset of Markdown that
``reporting.markdown`` writes is understood: headings, paragraphs, nested
``-`` lists, pipe tables, and ``**bold**``, ``*italic*`` and ``code`` spans.
Typesetting is PyMuPDF's ``Story``, which the app already depends on.
"""

from __future__ import annotations

import html
import io
import re

import pymupdf

PAGE = pymupdf.paper_rect("a4")
MARGIN = 54  # points: three quarters of an inch

CSS = """
* { font-family: sans-serif; }
body { font-size: 10pt; line-height: 1.45; color: #1a222d; }
h1 { font-size: 19pt; margin: 0 0 10pt 0; color: #0b6e6e; }
h2 { font-size: 14pt; margin: 16pt 0 6pt 0; color: #1a222d; }
h3 { font-size: 11.5pt; margin: 12pt 0 4pt 0; color: #4a5563; }
p { margin: 0 0 7pt 0; }
ul { margin: 0 0 7pt 0; padding-left: 14pt; }
li { margin: 0 0 3pt 0; }
code { font-family: monospace; font-size: 9pt; color: #0b6e6e; }
table { width: 100%; border-collapse: collapse; margin: 2pt 0 9pt 0; }
th { text-align: left; font-size: 8.5pt; color: #7b8694; padding: 3pt 8pt 3pt 0;
     border-bottom: 1px solid #dedbd2; }
td { font-size: 9pt; padding: 3pt 8pt 3pt 0; border-bottom: 1px solid #ebe9e2;
     vertical-align: top; }
"""

_CODE = re.compile(r"`([^`]+)`")
_BOLD = re.compile(r"\*\*(.+?)\*\*")
_ITALIC = re.compile(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])")


def _inline(text: str) -> str:
    """One line of Markdown as HTML. Code spans are set aside first so an
    asterisk inside an identifier is never read as emphasis."""
    spans: list[str] = []

    def keep(match: re.Match) -> str:
        spans.append(f"<code>{html.escape(match.group(1))}</code>")
        return f"\x00{len(spans) - 1}\x00"

    out = html.escape(_CODE.sub(keep, text), quote=False)
    out = _BOLD.sub(r"<b>\1</b>", out)
    out = _ITALIC.sub(r"<i>\1</i>", out)
    return re.sub(r"\x00(\d+)\x00", lambda m: spans[int(m.group(1))], out)


def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def to_html(markdown: str) -> str:
    """The Markdown subset described above, as an HTML body."""
    out: list[str] = []
    para: list[str] = []
    depth = 0  # open <ul> levels
    lines = markdown.splitlines()

    def flush() -> None:
        if para:
            out.append("<p>" + _inline(" ".join(para)) + "</p>")
            para.clear()

    def close_lists(to: int = 0) -> None:
        nonlocal depth
        while depth > to:
            out.append("</li></ul>")
            depth -= 1

    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        item = re.match(r"^( *)- (.*)$", line)
        if not stripped:
            flush()
            close_lists()
        elif heading := re.match(r"^(#{1,3}) (.*)$", line):
            flush()
            close_lists()
            n = len(heading.group(1))
            out.append(f"<h{n}>{_inline(heading.group(2))}</h{n}>")
        elif (
            stripped.startswith("|")
            and i + 1 < len(lines)
            and re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[i + 1])
        ):
            flush()
            close_lists()
            rows = [_cells(line)]
            i += 2
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(_cells(lines[i]))
                i += 1
            head = "".join(f"<th>{_inline(c)}</th>" for c in rows[0])
            body = "".join(
                "<tr>" + "".join(f"<td>{_inline(c)}</td>" for c in row) + "</tr>"
                for row in rows[1:]
            )
            out.append(f"<table><tr>{head}</tr>{body}</table>")
            continue
        elif item:
            flush()
            level = len(item.group(1)) // 2 + 1
            if level > depth:
                while depth < level:
                    out.append("<ul><li>")
                    depth += 1
            else:
                close_lists(level)
                out.append("</li><li>")
            out.append(_inline(item.group(2)))
        elif depth:
            # A wrapped continuation of the list item above it.
            out.append(" " + _inline(stripped))
        else:
            para.append(stripped)
        i += 1
    flush()
    close_lists()
    return "\n".join(out)


def render(markdown: str, title: str = "") -> bytes:
    """``report.md`` as the bytes of an A4 PDF, numbered in the footer."""
    story = pymupdf.Story(html=to_html(markdown), user_css=CSS)
    sink = io.BytesIO()
    writer = pymupdf.DocumentWriter(sink)
    where = PAGE + (MARGIN, MARGIN, -MARGIN, -MARGIN)
    more = True
    while more:
        device = writer.begin_page(PAGE)
        more, _ = story.place(where)
        story.draw(device)
        writer.end_page()
    writer.close()

    doc = pymupdf.open(stream=sink.getvalue(), filetype="pdf")
    doc.set_metadata({"title": title or "ReproLens report", "creator": "ReproLens"})
    footer = "ReproLens" + (f"  \u00b7  {title}" if title else "")
    for page in doc:
        y = PAGE.height - MARGIN / 2
        page.insert_text((MARGIN, y), footer, fontsize=7.5, color=(0.48, 0.53, 0.58))
        number = f"{page.number + 1} / {doc.page_count}"
        width = pymupdf.get_text_length(number, fontsize=7.5)
        page.insert_text(
            (PAGE.width - MARGIN - width, y), number, fontsize=7.5, color=(0.48, 0.53, 0.58)
        )
    return doc.tobytes(garbage=3, deflate=True)
