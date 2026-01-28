from __future__ import annotations

import json
import os
import re
import tomllib
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

from .constants import (
    CONFIG_EXTS,
    CONFIG_FILENAMES,
    ENTRYPOINT_FILENAMES,
    EXCLUDE_DIRS_DEFAULT,
    LANGUAGE_BY_EXT,
    PROJECT_MARKERS,
)


@dataclass
class FileInfo:
    path: str
    language: str
    kind: str = "file"
    imports: list[str] = field(default_factory=list)


@dataclass
class EntryPoint:
    path: str
    type: str
    reason: str


@dataclass
class ScanResult:
    root: str
    languages: set[str]
    files: list[FileInfo]
    entrypoints: list[EntryPoint]
    dependencies: dict[str, list[str]]
    paths: dict[str, list[str]]
    metrics: dict[str, object]
    scripts: dict[str, str]
    features: list[str]


def scan_project(
    root: str,
    exclude_dirs: Iterable[str],
    max_depth: int | None,
    target_file: str | None = None,
) -> ScanResult:
    root_path = Path(root).resolve()
    target_path = Path(target_file).resolve() if target_file else None
    exclude_set = {d.lower() for d in EXCLUDE_DIRS_DEFAULT}
    exclude_set.update(d.lower() for d in exclude_dirs)

    languages: set[str] = set()
    files: list[FileInfo] = []
    entrypoints: list[EntryPoint] = []
    html_files: list[str] = []
    feature_counter: Counter[str] = Counter()
    dependencies = {"runtime": [], "dev": [], "unknown": []}
    scripts: dict[str, str] = {}
    paths = {"source": [], "tests": [], "docs": [], "configs": []}
    metrics = {
        "files": 0,
        "lines": 0,
        "languages_breakdown": {},
    }

    if target_path:
        _process_file(
            target_path,
            root_path,
            dependencies,
            scripts,
            entrypoints,
            languages,
            files,
            html_files,
            paths,
            metrics,
            feature_counter,
        )
    else:
        for current_dir, dirs, filenames in os.walk(root_path, topdown=True):
            rel_dir = Path(current_dir).relative_to(root_path)
            depth = len(rel_dir.parts)
            if max_depth is not None and depth > max_depth:
                dirs[:] = []
                continue

            dirs[:] = [d for d in dirs if d.lower() not in exclude_set]

            for name in filenames:
                _process_file(
                    Path(current_dir) / name,
                    root_path,
                    dependencies,
                    scripts,
                    entrypoints,
                    languages,
                    files,
                    html_files,
                    paths,
                    metrics,
                    feature_counter,
                )

    _detect_html_entrypoints(html_files, entrypoints)

    _dedupe_lists(dependencies)
    _dedupe_lists(paths)
    entrypoints = _dedupe_entrypoints(entrypoints)
    features = _select_features(feature_counter)

    return ScanResult(
        root=str(root_path),
        languages=languages,
        files=files,
        entrypoints=entrypoints,
        dependencies=dependencies,
        paths=paths,
        metrics=metrics,
        scripts=scripts,
        features=features,
    )


def find_project_roots(root: str, exclude_dirs: Iterable[str], max_depth: int | None) -> list[str]:
    root_path = Path(root).resolve()
    exclude_set = {d.lower() for d in EXCLUDE_DIRS_DEFAULT}
    exclude_set.update(d.lower() for d in exclude_dirs)

    candidates: set[Path] = set()
    for current_dir, dirs, filenames in os.walk(root_path, topdown=True):
        rel_dir = Path(current_dir).relative_to(root_path)
        depth = len(rel_dir.parts)
        if max_depth is not None and depth > max_depth:
            dirs[:] = []
            continue

        dirs[:] = [d for d in dirs if d.lower() not in exclude_set]

        if depth <= 1:
            continue

        for name in filenames:
            if name in PROJECT_MARKERS or name.endswith(".csproj"):
                candidates.add(Path(current_dir))
                break

    roots = sorted(candidates)
    filtered: list[Path] = []
    for path in roots:
        if not any(path != other and path.is_relative_to(other) for other in roots):
            filtered.append(path)

    return [str(path) for path in filtered]


def _update_metrics(metrics: dict, language: str, file_path: Path) -> None:
    lines = _count_lines(file_path)
    metrics["files"] += 1
    metrics["lines"] += lines
    breakdown = metrics["languages_breakdown"].setdefault(language, {"files": 0, "lines": 0})
    breakdown["files"] += 1
    breakdown["lines"] += lines


def _count_lines(file_path: Path) -> int:
    try:
        with file_path.open("r", encoding="utf-8", errors="ignore") as handle:
            return sum(1 for _ in handle)
    except OSError:
        return 0


def _detect_entrypoint(file_path: Path, rel_path: str, language: str, entrypoints: list[EntryPoint]) -> None:
    filename = file_path.name
    if filename in ENTRYPOINT_FILENAMES.get(language, set()):
        entrypoints.append(EntryPoint(path=rel_path, type=language, reason="common entrypoint name"))
        return

    if language in {"JavaScript", "TypeScript"}:
        if file_path.parent.name == "src" and filename in {"main.js", "main.ts", "index.js", "index.ts", "app.js", "app.ts"}:
            entrypoints.append(EntryPoint(path=rel_path, type=language, reason="src entrypoint"))
            return

    if language == "Go" and filename == "main.go":
        content = _read_snippet(file_path)
        if "package main" in content:
            entrypoints.append(EntryPoint(path=rel_path, type=language, reason="package main detected"))
    if language == "Java":
        content = _read_snippet(file_path)
        if "@SpringBootApplication" in content or "public static void main" in content:
            entrypoints.append(EntryPoint(path=rel_path, type=language, reason="main method detected"))


def _read_snippet(file_path: Path) -> str:
    try:
        with file_path.open("r", encoding="utf-8", errors="ignore") as handle:
            return "".join(handle.readline() for _ in range(200))
    except OSError:
        return ""


def _classify_path(rel_path: str, paths: dict[str, list[str]]) -> None:
    parts = [p.lower() for p in Path(rel_path).parts]
    if any(part in {"test", "tests"} for part in parts):
        paths["tests"].append(rel_path)
    if any(part in {"doc", "docs"} for part in parts):
        paths["docs"].append(rel_path)
    if "src" in parts:
        paths["source"].append(rel_path)


def _process_file(
    file_path: Path,
    root_path: Path,
    dependencies: dict[str, list[str]],
    scripts: dict[str, str],
    entrypoints: list[EntryPoint],
    languages: set[str],
    files: list[FileInfo],
    html_files: list[str],
    paths: dict[str, list[str]],
    metrics: dict[str, object],
    feature_counter: Counter[str],
) -> None:
    if not file_path.is_file():
        return

    rel_path = file_path.relative_to(root_path).as_posix()
    ext = file_path.suffix.lower()
    name = file_path.name

    if name == "package.json":
        _parse_package_json(file_path, dependencies, scripts, entrypoints, root_path)
        paths["configs"].append(rel_path)
        return
    if name == "pyproject.toml":
        _parse_pyproject(file_path, dependencies)
        paths["configs"].append(rel_path)
        return
    if name == "requirements.txt":
        _parse_requirements(file_path, dependencies)
        paths["configs"].append(rel_path)
        return
    if name == "go.mod":
        _parse_go_mod(file_path, dependencies)
        paths["configs"].append(rel_path)
        return
    if name.lower() in CONFIG_FILENAMES or ext in CONFIG_EXTS:
        paths["configs"].append(rel_path)

    language = LANGUAGE_BY_EXT.get(ext)
    if language:
        languages.add(language)
        imports: list[str] = []
        if language == "HTML":
            imports = _extract_html_assets(file_path)
            html_files.append(rel_path)
        files.append(FileInfo(path=rel_path, language=language, imports=imports))
        _update_metrics(metrics, language, file_path)
        _detect_entrypoint(file_path, rel_path, language, entrypoints)
        _classify_path(rel_path, paths)
        if _is_key_file(file_path, rel_path, language):
            feature_counter.update(_extract_feature_terms(file_path))


def _detect_html_entrypoints(html_files: list[str], entrypoints: list[EntryPoint]) -> None:
    if not html_files:
        return

    priority_names = {"index.html", "index.htm", "home.html", "main.html"}
    candidates = [path for path in html_files if Path(path).name.lower() in priority_names]
    if candidates:
        for path in sorted(set(candidates)):
            entrypoints.append(EntryPoint(path=path, type="HTML", reason="priority html entry"))
        return

    if len(html_files) == 1:
        entrypoints.append(EntryPoint(path=html_files[0], type="HTML", reason="single html file"))
        return

    root_level = [path for path in html_files if len(Path(path).parts) == 1]
    if root_level:
        for path in sorted(set(root_level)):
            entrypoints.append(EntryPoint(path=path, type="HTML", reason="root html file"))


def _extract_html_assets(file_path: Path) -> list[str]:
    try:
        content = file_path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return []

    assets: set[str] = set()
    for match in re.findall(r"<script[^>]+src=[\"']([^\"']+)[\"']", content, flags=re.IGNORECASE):
        assets.add(match.strip())
    for match in re.findall(
        r"<link[^>]+rel=[\"']stylesheet[\"'][^>]*href=[\"']([^\"']+)[\"']",
        content,
        flags=re.IGNORECASE,
    ):
        assets.add(match.strip())
    for match in re.findall(
        r"<link[^>]+href=[\"']([^\"']+)[\"'][^>]*rel=[\"']stylesheet[\"']",
        content,
        flags=re.IGNORECASE,
    ):
        assets.add(match.strip())
    return sorted(assets)


def _is_key_file(file_path: Path, rel_path: str, language: str) -> bool:
    name = file_path.name.lower()
    parts = [p.lower() for p in Path(rel_path).parts]
    key_terms = {
        "main",
        "app",
        "server",
        "route",
        "routes",
        "router",
        "controller",
        "service",
        "handler",
        "api",
        "view",
        "model",
        "index",
    }

    if language == "HTML" and name in {"index.html", "index.htm", "main.html", "home.html"}:
        return True

    if any(term in name for term in key_terms):
        return True

    if any(part in {"src", "app", "server", "backend", "frontend"} for part in parts):
        if any(term in name for term in {"main", "app", "server", "index"}):
            return True

    return False


def _extract_feature_terms(file_path: Path) -> list[str]:
    try:
        content = file_path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return []

    tokens: list[str] = []
    tokens.extend(_extract_title_terms(content))
    tokens.extend(_extract_route_terms(content))
    tokens.extend(_extract_identifier_terms(content))
    return [token for token in tokens if token]


def _extract_title_terms(content: str) -> list[str]:
    match = re.search(r"<title>([^<]+)</title>", content, flags=re.IGNORECASE)
    if not match:
        return []
    return _split_terms(match.group(1))


def _extract_route_terms(content: str) -> list[str]:
    paths = re.findall(r"['\"](/[^'\"]{2,})['\"]", content)
    tokens: list[str] = []
    for path in paths:
        for part in path.split("/"):
            part = re.sub(r"[^a-zA-Z0-9_-]", "", part)
            tokens.extend(_split_terms(part))
    return tokens


def _extract_identifier_terms(content: str) -> list[str]:
    identifiers = re.findall(r"\b[A-Za-z][A-Za-z0-9_]{2,}\b", content)
    tokens: list[str] = []
    for ident in identifiers:
        tokens.extend(_split_terms(ident))
    return tokens


def _split_terms(raw: str) -> list[str]:
    cleaned = raw.replace("-", " ")
    parts = re.split(r"\s+", cleaned)
    terms: list[str] = []
    for part in parts:
        if not part:
            continue
        chunked = re.sub(r"([a-z])([A-Z])", r"\1 \2", part)
        for token in re.split(r"[_\s]+", chunked):
            token = token.strip().lower()
            if not token or token in _stopwords():
                continue
            if len(token) < 3:
                continue
            terms.append(token)
    return terms


def _select_features(counter: Counter[str]) -> list[str]:
    return [token for token, _ in counter.most_common(10)]


def _stopwords() -> set[str]:
    return {
        "the",
        "and",
        "for",
        "from",
        "with",
        "this",
        "that",
        "test",
        "tests",
        "spec",
        "specs",
        "main",
        "index",
        "app",
        "apps",
        "src",
        "lib",
        "core",
        "base",
        "config",
        "configs",
        "common",
        "utils",
        "util",
        "helper",
        "service",
        "services",
        "controller",
        "controllers",
        "model",
        "models",
        "router",
        "routes",
        "route",
        "view",
        "views",
        "component",
        "components",
        "module",
        "modules",
        "manager",
        "handlers",
        "handler",
        "function",
        "class",
        "public",
        "private",
        "static",
        "void",
        "true",
        "false",
        "null",
        "none",
        "data",
        "value",
        "result",
        "response",
        "request",
        "client",
        "server",
    }


def _parse_package_json(
    path: Path,
    dependencies: dict[str, list[str]],
    scripts: dict[str, str],
    entrypoints: list[EntryPoint],
    root_path: Path,
) -> None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return

    for key, target in (("dependencies", "runtime"), ("devDependencies", "dev")):
        deps = data.get(key, {})
        if isinstance(deps, dict):
            dependencies[target].extend(sorted(deps.keys()))

    scripts_data = data.get("scripts")
    if isinstance(scripts_data, dict):
        scripts.update({k: str(v) for k, v in scripts_data.items()})

    main_entry = data.get("main")
    if isinstance(main_entry, str):
        entry_path = (path.parent / main_entry).resolve()
        if entry_path.exists():
            entrypoints.append(
                EntryPoint(
                    path=entry_path.relative_to(root_path).as_posix(),
                    type="JavaScript",
                    reason="package.json main",
                )
            )

    bin_entry = data.get("bin")
    if isinstance(bin_entry, str):
        entry_path = (path.parent / bin_entry).resolve()
        if entry_path.exists():
            entrypoints.append(
                EntryPoint(
                    path=entry_path.relative_to(root_path).as_posix(),
                    type="JavaScript",
                    reason="package.json bin",
                )
            )
    elif isinstance(bin_entry, dict):
        for target in bin_entry.values():
            if isinstance(target, str):
                entry_path = (path.parent / target).resolve()
                if entry_path.exists():
                    entrypoints.append(
                        EntryPoint(
                            path=entry_path.relative_to(root_path).as_posix(),
                            type="JavaScript",
                            reason="package.json bin",
                        )
                    )


def _parse_requirements(path: Path, dependencies: dict[str, list[str]]) -> None:
    try:
        lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
    except OSError:
        return

    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith("-"):
            continue
        dependencies["runtime"].append(re.split(r"[<>=]", line)[0])


def _parse_pyproject(path: Path, dependencies: dict[str, list[str]]) -> None:
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return

    project = data.get("project")
    if isinstance(project, dict):
        deps = project.get("dependencies", [])
        if isinstance(deps, list):
            dependencies["runtime"].extend(_normalize_dep_list(deps))
        opt = project.get("optional-dependencies", {})
        if isinstance(opt, dict):
            for group in opt.values():
                if isinstance(group, list):
                    dependencies["dev"].extend(_normalize_dep_list(group))

    poetry = data.get("tool", {}).get("poetry")
    if isinstance(poetry, dict):
        deps = poetry.get("dependencies", {})
        if isinstance(deps, dict):
            dependencies["runtime"].extend(sorted(deps.keys()))
        dev_deps = poetry.get("dev-dependencies", {})
        if isinstance(dev_deps, dict):
            dependencies["dev"].extend(sorted(dev_deps.keys()))


def _parse_go_mod(path: Path, dependencies: dict[str, list[str]]) -> None:
    try:
        lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
    except OSError:
        return

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("require "):
            parts = stripped.split()
            if len(parts) >= 2:
                dependencies["runtime"].append(parts[1])
        elif stripped and not stripped.startswith("//") and re.match(r"^[\w./-]+\s+v", stripped):
            dependencies["runtime"].append(stripped.split()[0])


def _normalize_dep_list(items: list[str]) -> list[str]:
    results = []
    for item in items:
        name = re.split(r"[<>=]", item)[0].strip()
        if name:
            results.append(name)
    return results


def _dedupe_lists(data: dict[str, list[str]]) -> None:
    for key, values in data.items():
        data[key] = sorted({v for v in values if v})


def _dedupe_entrypoints(entrypoints: list[EntryPoint]) -> list[EntryPoint]:
    seen = set()
    result = []
    for entry in entrypoints:
        if entry.path in seen:
            continue
        seen.add(entry.path)
        result.append(entry)
    return result
