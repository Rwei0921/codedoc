# CodeDoc Assistant

CodeDoc Assistant 是一個 CLI 工具，能夠掃描專案結構並自動產生文件草稿，包含 README、期末報告草稿與專案地圖。適合用於快速整理專案現況、交作業或履歷展示。

## 功能特色

- 多語言掃描：支援常見 Web、後端、系統與腳本語言
- 入口推斷：自動判斷主要入口檔與可能的流程起點
- 文件輸出：自動生成 README.md、REPORT.md、STRUCTURE.json
- 多專案辨識：同一資料夾內的多個專案可分別輸出
- 可選 Word：使用 `--docx` 輸出 REPORT.docx

## 安裝

建議使用 Python 3.11 以上版本。

```bash
python -m pip install -e .
```

啟用 Word 輸出功能：

```bash
python -m pip install -e ".[docx]"
```

## 使用說明

### 基本用法

```bash
codedoc /path/to/project
```

### 分析單一檔案

```bash
codedoc /path/to/index.html
```

### 指定輸出資料夾

```bash
codedoc /path/to/project --out /path/to/output
```

### 產生 Word 報告

```bash
codedoc /path/to/project --docx
```

### 產生英文版

```bash
codedoc /path/to/project --lang en
```

## 輸出說明

預設輸出資料夾為 `./codedoc_output`。

### 單一專案輸出

- `README.md`：專案摘要、功能、架構、執行方式
- `REPORT.md`：期末報告草稿
- `STRUCTURE.json`：專案地圖與統計資訊
- `REPORT.docx`：Word 版本（需 `--docx`）

### 多專案輸出

若偵測到多個獨立專案，會依子專案名稱分開輸出：

- `README.<project>.md`
- `REPORT.<project>.md`
- `STRUCTURE.<project>.json`
- `README.OVERVIEW.md`（總覽）

## 參數一覽

```text
--out <dir>     指定輸出資料夾
--lang zh|en    輸出語言（預設 zh）
--docx          產生 REPORT.docx
--exclude <dir> 排除資料夾（可重複指定）
--depth <n>     限制掃描深度
```

## 支援語言（摘要）

以下為常見支援語言類型，實際依副檔名判斷：

- Web：HTML、CSS、SCSS、Sass、Less、JavaScript、TypeScript
- 後端：Python、Java、Go、C#、PHP、Ruby
- 系統：C、C++、Rust、Objective-C
- App：Kotlin、Swift、Dart
- 資料/腳本：SQL、R、Julia、Shell、PowerShell、Lua、Perl

## 常見問題

### 為什麼沒有產生入口檔？
入口推斷依據常見檔名與設定檔，如果專案結構較特別，可能無法偵測。可補充入口檔名稱或調整專案結構後再執行。

### 會修改原始專案檔案嗎？
不會。輸出會集中到指定資料夾內，不會改動原專案內容。
