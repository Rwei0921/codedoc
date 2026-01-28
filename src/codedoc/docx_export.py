from __future__ import annotations

from pathlib import Path


def markdown_to_docx(markdown_text: str, output_path: str) -> None:
    try:
        from docx import Document
    except ImportError as exc:
        raise RuntimeError(
            "python-docx is required for --docx. Install with: pip install codedoc[docx]"
        ) from exc

    document = Document()
    for line in markdown_text.splitlines():
        stripped = line.strip()
        if not stripped:
            document.add_paragraph("")
            continue
        if stripped.startswith("### "):
            document.add_heading(stripped[4:], level=3)
            continue
        if stripped.startswith("## "):
            document.add_heading(stripped[3:], level=2)
            continue
        if stripped.startswith("# "):
            document.add_heading(stripped[2:], level=1)
            continue
        if stripped.startswith("- "):
            document.add_paragraph(stripped[2:], style="List Bullet")
            continue
        document.add_paragraph(stripped)

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    document.save(output_path)
