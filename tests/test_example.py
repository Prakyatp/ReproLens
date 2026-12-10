"""The online example: a finished audit served with no server behind it."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import build_example  # noqa: E402

RESULT = Path("output/mates")


def test_the_page_has_an_example_mode():
    page = Path("app/static/index.html").read_text()
    assert "window.REPROLENS_EXAMPLE" in page


@pytest.mark.skipif(not (RESULT / "assessment.json").is_file(), reason="no audit on this machine")
def test_the_example_carries_its_audit_and_its_files(tmp_path):
    out = build_example.build(RESULT, tmp_path / "example")
    page = (out / "index.html").read_text()
    payload = re.search(r"window\.REPROLENS_EXAMPLE = (\{.*?\});</script>", page).group(1)
    example = json.loads(payload)
    assert example["body"]["view"]["headline"]["coverage"] > 0
    assert (out / example["pdf"]).read_bytes().startswith(b"%PDF")
    for figure in example["body"]["view"]["figures"]:
        if figure.get("image"):
            assert (out / "figures" / figure["image"]).is_file()
    assert "/Users/" not in page and "CC BY-NC-ND" in page
