from __future__ import annotations

import json
from pathlib import Path

from .scan import ScanResult
from .templates import get_templates


def generate_readme(scan: ScanResult, lang: str) -> str:
    tpl = get_templates(lang)
    summary = _build_summary(scan, lang)
    features = _build_features(scan, lang)
    architecture = _build_architecture(scan, lang)
    roles = _build_roles(scan, lang)
    run_steps = _build_run_steps(scan, lang)
    structure = _build_structure(scan)

    parts = [
        f"# {tpl.readme_title}",
        f"## {tpl.summary_heading}",
        summary,
        f"## {tpl.features_heading}",
        features,
        f"## {tpl.architecture_heading}",
        architecture,
        f"## {tpl.roles_heading}",
        roles,
        f"## {tpl.run_heading}",
        run_steps,
        f"## {tpl.structure_heading}",
        structure,
    ]
    return "\n\n".join(parts).strip() + "\n"


def generate_report(scan: ScanResult, lang: str) -> str:
    tpl = get_templates(lang)
    background = _build_background(scan, lang)
    purpose = _build_purpose(scan, lang)
    method = _build_method(scan, lang)
    architecture = _build_architecture(scan, lang)
    roles = _build_roles(scan, lang)
    flow = _build_flow(scan, lang)
    testing = _build_testing(scan, lang)

    parts = [
        f"# {tpl.report_title}",
        f"## {tpl.background_heading}",
        background,
        f"## {tpl.purpose_heading}",
        purpose,
        f"## {tpl.method_heading}",
        method,
        f"## {tpl.system_arch_heading}",
        architecture,
        f"## {tpl.system_roles_heading}",
        roles,
        f"## {tpl.flow_heading}",
        flow,
        f"## {tpl.test_heading}",
        testing,
    ]
    return "\n\n".join(parts).strip() + "\n"


def generate_structure_json(scan: ScanResult, lang: str) -> str:
    stack_summary = _build_stack_summary(scan, lang)
    data = {
        "project": {
            "name": Path(scan.root).name,
            "root": scan.root,
            "languages": sorted(scan.languages),
            "metrics": scan.metrics,
        },
        "stack_summary": stack_summary,
        "features": _format_features(scan.features, lang),
        "entrypoints": [entry.__dict__ for entry in scan.entrypoints],
        "modules": [file.__dict__ for file in scan.files],
        "dependencies": scan.dependencies,
        "paths": scan.paths,
        "scripts": scan.scripts,
    }
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def _build_summary(scan: ScanResult, lang: str) -> str:
    languages = ", ".join(sorted(scan.languages)) or ("未知" if lang == "zh" else "Unknown")
    file_count = scan.metrics.get("files", 0)
    if lang == "zh":
        return f"此專案包含 {languages} 程式碼，共 {file_count} 個原始碼檔案。"
    return f"This project contains {languages} source code with {file_count} files."


def _build_features(scan: ScanResult, lang: str) -> str:
    features = _format_features(scan.features, lang)
    runtime_deps = len(scan.dependencies.get("runtime", []))
    dev_deps = len(scan.dependencies.get("dev", []))
    entrypoints = len(scan.entrypoints)

    if features:
        lines = [f"- {item}" for item in features]
    else:
        lines = []

    if lang == "zh":
        lines.extend(
            [
                f"- 入口檔數量：{entrypoints}",
                f"- Runtime 依賴：{runtime_deps}",
                f"- Dev 依賴：{dev_deps}",
            ]
        )
    else:
        lines.extend(
            [
                f"- Entrypoints detected: {entrypoints}",
                f"- Runtime dependencies: {runtime_deps}",
                f"- Dev dependencies: {dev_deps}",
            ]
        )

    return "\n".join(lines)


def _build_architecture(scan: ScanResult, lang: str) -> str:
    if scan.entrypoints:
        entry_lines = [f"- {entry.path} ({entry.type})" for entry in scan.entrypoints]
    else:
        entry_lines = ["- " + ("未偵測到入口檔" if lang == "zh" else "No entrypoint detected")]

    source_paths = scan.paths.get("source", [])
    if source_paths:
        source_line = "- " + ("來源碼位置：" if lang == "zh" else "Source paths: ") + ", ".join(
            sorted({Path(p).parts[0] for p in source_paths})
        )
    else:
        source_line = "- " + ("來源碼位置：未辨識" if lang == "zh" else "Source paths: not identified")

    return "\n".join([source_line] + entry_lines)


def _build_run_steps(scan: ScanResult, lang: str) -> str:
    steps: list[str] = []
    if scan.scripts:
        for key in sorted(scan.scripts.keys()):
            steps.append(f"- npm run {key}")

    if not steps and scan.entrypoints:
        for entry in scan.entrypoints:
            steps.append(f"- {format_run_command(entry.path, entry.type)}")

    if not steps:
        return "- " + ("未偵測到可直接執行的入口" if lang == "zh" else "No runnable entrypoint detected")

    return "\n".join(steps)


def _build_structure(scan: ScanResult) -> str:
    root = Path(scan.root)
    top_entries: dict[str, str] = {}
    for file in scan.files:
        parts = Path(file.path).parts
        if not parts:
            continue
        name = parts[0]
        if len(parts) == 1:
            top_entries.setdefault(name, "file")
        else:
            top_entries[name] = "dir"

    children = sorted(top_entries.items())
    lines = ["```text", f"{root.name}/"]
    for name, kind in children:
        suffix = "/" if kind == "dir" else ""
        lines.append(f"  {name}{suffix}")
    lines.append("```")
    return "\n".join(lines)


def _build_background(scan: ScanResult, lang: str) -> str:
    languages = ", ".join(sorted(scan.languages)) or ("未知" if lang == "zh" else "Unknown")
    if lang == "zh":
        return f"本專案以 {languages} 為主要語言，透過掃描原始碼整理專案現況與文件。"
    return f"This project uses {languages} as primary languages, and this report summarizes the codebase."


def _build_purpose(scan: ScanResult, lang: str) -> str:
    if lang == "zh":
        return "整理專案目的、架構與執行方式，提供快速理解與交付用文件草稿。"
    return "Summarize objectives, architecture, and run instructions to accelerate onboarding."


def _build_method(scan: ScanResult, lang: str) -> str:
    if lang == "zh":
        return "透過檔案掃描、入口檔推斷、依賴抽取與目錄分類產生初稿。"
    return "Generate a draft by scanning files, detecting entrypoints, and extracting dependencies."


def _build_flow(scan: ScanResult, lang: str) -> str:
    if scan.entrypoints:
        lines = ["- " + entry.path for entry in scan.entrypoints]
    else:
        lines = ["- " + ("未偵測到流程入口" if lang == "zh" else "No entrypoint flow detected")]
    return "\n".join(lines)


def _build_roles(scan: ScanResult, lang: str) -> str:
    summary = _build_stack_summary(scan, lang)
    feature_lines = _format_features(scan.features, lang)

    lines: list[str] = []
    for item in feature_lines:
        lines.append(f"- {item}")

    if summary:
        for item in summary:
            lines.append(f"- {item}")
    else:
        lines.append("- 未能辨識主要功能角色" if lang == "zh" else "- Unable to identify primary functional roles")

    return "\n".join(lines)


def _build_stack_summary(scan: ScanResult, lang: str) -> list[str]:
    languages = set(scan.languages)
    roles: list[str] = []

    frontend_langs = {"HTML", "CSS", "SCSS", "Sass", "Less", "JavaScript", "TypeScript"}
    backend_langs = {"Python", "Java", "Go", "C#", "PHP", "Ruby", "Kotlin", "Swift"}
    data_langs = {"SQL", "R", "Julia"}
    tooling_langs = {"Shell", "PowerShell", "Lua", "Perl"}
    systems_langs = {"C", "C++", "Rust", "Objective-C", "Objective-C++", "Dart", "Scala"}

    is_zh = lang == "zh"
    has_frontend = bool(languages & frontend_langs)
    if has_frontend:
        roles.append("前端介面" if is_zh else "Frontend UI")
    if languages & backend_langs:
        roles.append("後端服務" if is_zh else "Backend services")
    if languages & data_langs:
        roles.append("資料處理" if is_zh else "Data processing")
    if languages & tooling_langs:
        roles.append("自動化與工具" if is_zh else "Automation and tooling")
    if languages & systems_langs and not has_frontend:
        roles.append("系統元件" if is_zh else "System components")

    return roles


def _format_features(features: list[str], lang: str) -> list[str]:
    if not features:
        return []

    labels = _feature_labels(lang)
    results: list[str] = []
    for token in features:
        label = labels.get(token)
        if label:
            results.append(label)
        else:
            results.append(token.upper() if lang == "en" and token.isupper() else token)
    return results


def _feature_labels(lang: str) -> dict[str, str]:
    if lang != "zh":
        return {
            "auth": "Authentication",
            "login": "Login",
            "logout": "Logout",
            "user": "User management",
            "account": "Account management",
            "profile": "Profile",
            "register": "Registration",
            "signup": "Signup",
            "order": "Orders",
            "payment": "Payments",
            "billing": "Billing",
            "invoice": "Invoicing",
            "scan": "Scanning",
            "camera": "Camera",
            "image": "Image processing",
            "video": "Video processing",
            "report": "Reporting",
            "admin": "Administration",
            "dashboard": "Dashboard",
            "upload": "Upload",
            "download": "Download",
            "search": "Search",
            "notify": "Notifications",
            "notification": "Notifications",
            "sync": "Synchronization",
            "map": "Map",
            "location": "Location",
            "chat": "Chat",
            "message": "Messaging",
            "mail": "Email",
            "settings": "Settings",
            "config": "Configuration",
            "device": "Device integration",
            "sensor": "Sensor data",
            "api": "API",
            "authn": "Authentication",
            "authz": "Authorization",
        }

    return {
        "auth": "驗證/登入",
        "login": "登入",
        "logout": "登出",
        "user": "使用者管理",
        "account": "帳號管理",
        "profile": "個人檔案",
        "register": "註冊",
        "signup": "註冊",
        "order": "訂單流程",
        "payment": "付款/金流",
        "billing": "帳務/計費",
        "invoice": "發票/帳單",
        "scan": "掃描",
        "camera": "相機整合",
        "image": "影像處理",
        "video": "影像串流",
        "report": "報表/報告",
        "admin": "後台管理",
        "dashboard": "儀表板",
        "upload": "上傳",
        "download": "下載",
        "search": "搜尋",
        "notify": "通知",
        "notification": "通知",
        "sync": "同步",
        "map": "地圖",
        "location": "定位",
        "chat": "聊天",
        "message": "訊息",
        "mail": "郵件",
        "settings": "設定",
        "config": "設定",
        "device": "裝置整合",
        "sensor": "感測資料",
        "api": "API",
        "authn": "驗證",
        "authz": "授權",
    }


def _build_testing(scan: ScanResult, lang: str) -> str:
    tests = scan.paths.get("tests", [])
    if tests:
        if lang == "zh":
            return f"偵測到 {len(tests)} 個測試檔案或目錄，可依測試框架補充執行結果。"
        return f"Detected {len(tests)} test files or folders. Add actual execution results if needed."

    if lang == "zh":
        return "未偵測到測試資料，建議補充測試策略與執行結果。"
    return "No tests detected. Consider adding test strategy and execution results."


def format_run_command(path: str, language: str) -> str:
    if language == "Python":
        return f"python {path}"
    if language in {"JavaScript", "TypeScript"}:
        return f"node {path}"
    if language == "Go":
        return f"go run {path}"
    if language == "Java":
        return f"java {path}"
    if language == "C#":
        return f"dotnet run --project {Path(path).parent.as_posix()}"
    return f"{path}"
