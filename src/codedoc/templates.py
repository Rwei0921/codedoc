from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TemplatePack:
    language: str
    readme_title: str
    report_title: str
    summary_heading: str
    features_heading: str
    architecture_heading: str
    roles_heading: str
    run_heading: str
    structure_heading: str
    background_heading: str
    purpose_heading: str
    method_heading: str
    system_arch_heading: str
    system_roles_heading: str
    flow_heading: str
    test_heading: str


TEMPLATES = {
    "zh": TemplatePack(
        language="zh",
        readme_title="專案摘要",
        report_title="期末報告草稿",
        summary_heading="專案摘要",
        features_heading="功能重點",
        architecture_heading="架構概覽",
        roles_heading="功能定位",
        run_heading="執行方式",
        structure_heading="目錄結構",
        background_heading="背景",
        purpose_heading="目的",
        method_heading="方法",
        system_arch_heading="系統架構",
        system_roles_heading="系統角色",
        flow_heading="流程",
        test_heading="測試與結果",
    ),
    "en": TemplatePack(
        language="en",
        readme_title="Project Summary",
        report_title="Final Report Draft",
        summary_heading="Project Summary",
        features_heading="Key Features",
        architecture_heading="Architecture Overview",
        roles_heading="Functional Roles",
        run_heading="How To Run",
        structure_heading="Directory Structure",
        background_heading="Background",
        purpose_heading="Objectives",
        method_heading="Methodology",
        system_arch_heading="System Architecture",
        system_roles_heading="System Roles",
        flow_heading="Workflow",
        test_heading="Testing And Results",
    ),
}


def get_templates(lang: str) -> TemplatePack:
    return TEMPLATES.get(lang, TEMPLATES["zh"])
