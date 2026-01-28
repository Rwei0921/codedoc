from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .docx_export import markdown_to_docx
from .generate import generate_readme, generate_report, generate_structure_json
from .scan import ScanResult, find_project_roots, scan_project


def main() -> None:
    args = _parse_args()
    input_path = Path(args.path).resolve()
    if not input_path.exists():
        print(f"Path not found: {input_path}")
        sys.exit(1)

    out_dir = Path(args.out) if args.out else Path.cwd() / "codedoc_output"
    out_dir.mkdir(parents=True, exist_ok=True)

    if input_path.is_file():
        scan = scan_project(str(input_path.parent), args.exclude, args.depth, target_file=str(input_path))
        _write_outputs(scan, out_dir, args.lang, args.docx, name_suffix=None)
        print(f"Output written to: {out_dir}")
        return

    project_roots = find_project_roots(str(input_path), args.exclude, args.depth)
    if len(project_roots) > 1:
        summaries = []
        for project_root in project_roots:
            scan = scan_project(project_root, args.exclude, args.depth)
            name = _safe_name(Path(project_root).name)
            _write_outputs(scan, out_dir, args.lang, args.docx, name_suffix=name)
            summaries.append((name, scan))
        _write_overview(out_dir, summaries, args.lang)
        print(f"Output written to: {out_dir}")
        return

    scan = scan_project(str(input_path), args.exclude, args.depth)
    _write_outputs(scan, out_dir, args.lang, args.docx, name_suffix=None)
    print(f"Output written to: {out_dir}")


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate project documentation")
    parser.add_argument("path", help="Project path to scan")
    parser.add_argument("--out", help="Output directory")
    parser.add_argument("--lang", choices=["zh", "en"], default="zh", help="Output language")
    parser.add_argument("--docx", action="store_true", help="Generate REPORT.docx")
    parser.add_argument("--exclude", action="append", default=[], help="Exclude directory name")
    parser.add_argument("--depth", type=int, help="Max scan depth")
    return parser.parse_args()


def _write_outputs(
    scan,
    out_dir: Path,
    lang: str,
    docx: bool,
    name_suffix: str | None,
) -> None:
    suffix = f".{name_suffix}" if name_suffix else ""
    readme = generate_readme(scan, lang)
    report = generate_report(scan, lang)
    structure = generate_structure_json(scan, lang)

    (out_dir / f"README{suffix}.md").write_text(readme, encoding="utf-8")
    (out_dir / f"REPORT{suffix}.md").write_text(report, encoding="utf-8")
    (out_dir / f"STRUCTURE{suffix}.json").write_text(structure, encoding="utf-8")

    if docx:
        markdown_to_docx(report, str(out_dir / f"REPORT{suffix}.docx"))


def _write_overview(out_dir: Path, summaries: list[tuple[str, ScanResult]], lang: str) -> None:
    lines: list[str] = []
    if lang == "zh":
        lines.append("# 多專案總覽")
        lines.append("")
        lines.append("以下為偵測到的專案列表與語言摘要。")
    else:
        lines.append("# Multi-Project Overview")
        lines.append("")
        lines.append("Detected projects and language summaries.")

    for name, scan in summaries:
        langs = ", ".join(sorted(scan.languages)) or ("未知" if lang == "zh" else "Unknown")
        root = Path(scan.root).as_posix()
        if lang == "zh":
            lines.append(f"- {name}: {langs} ({root})")
        else:
            lines.append(f"- {name}: {langs} ({root})")

    (out_dir / "README.OVERVIEW.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _safe_name(name: str) -> str:
    return "".join(ch if ch.isalnum() or ch in {"-", "_"} else "_" for ch in name)
