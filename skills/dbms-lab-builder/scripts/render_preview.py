#!/usr/bin/env python3
from __future__ import annotations

import argparse
import re
from pathlib import Path
from typing import Any

from _common import KNOWN_MODULES, enabled_modules, load_project, validate_project_data


def mermaid_type(raw: Any) -> str:
    text = str(raw or "TEXT")
    return re.sub(r"[^A-Za-z0-9_]+", "_", text).strip("_") or "TEXT"


def er_diagram(project: dict[str, Any]) -> str:
    lines = ["erDiagram"]
    for table in (project.get("schema") or {}).get("tables") or []:
        if not isinstance(table, dict):
            continue
        table_name = table.get("name")
        for column in table.get("columns") or []:
            if not isinstance(column, dict):
                continue
            ref = column.get("references")
            if isinstance(ref, dict) and ref.get("table"):
                lines.append(f"  {ref['table']} ||--o{{ {table_name} : содержит")
    for table in (project.get("schema") or {}).get("tables") or []:
        if not isinstance(table, dict):
            continue
        table_name = table.get("name")
        lines.append(f"  {table_name} {{")
        for column in table.get("columns") or []:
            if not isinstance(column, dict):
                continue
            flags = []
            if column.get("primary_key"):
                flags.append("PK")
            if column.get("unique"):
                flags.append("UK")
            lines.append(f"    {mermaid_type(column.get('type'))} {column.get('name')} {' '.join(flags)}")
        lines.append("  }")
    return "\n".join(lines)


def module_graph(project: dict[str, Any]) -> str:
    lines = ["flowchart LR", "  schema[Схема БД]"]
    for module in enabled_modules(project):
        module_id = str(module.get("id"))
        label = KNOWN_MODULES.get(module_id, {}).get("label", module_id)
        safe_id = module_id.replace("-", "_")
        lines.append(f"  schema --> {safe_id}[{label}]")
    return "\n".join(lines)


def file_tree(project: dict[str, Any]) -> str:
    output = ((project.get("project") or {}).get("output_dir")) or "generated-dbms-project"
    return f"""{output}/
  README.md
  PROOF.md
  dbms.project.yaml
  docker-compose.yml
  .env.example
  schema/
    schema.sql
    seed.sql
  scripts/
    setup.sh
    setup.bat
    validate.sh
    validate.bat
    run-docker.sh
    run-docker.bat
  docs/
    module-summary.md"""


def render(project: dict[str, Any]) -> str:
    meta = project.get("project") or {}
    schema = project.get("schema") or {}
    validation = validate_project_data(project)

    module_rows = []
    for module in enabled_modules(project):
        module_id = str(module.get("id"))
        info = KNOWN_MODULES.get(module_id, {"label": module_id, "purpose": "Пользовательский модуль"})
        params = module.get("params") or {}
        param_text = ", ".join(f"{k}={v}" for k, v in sorted(params.items())) or "по умолчанию"
        module_rows.append(f"| {info['label']} | {info['purpose']} | `{param_text}` |")
    if not module_rows:
        module_rows.append("| Нет | Лабораторные модули пока не выбраны | - |")

    status_lines = []
    if validation.errors:
        status_lines.append("### Ошибки")
        status_lines.extend(f"- {item}" for item in validation.errors)
    else:
        status_lines.append("- OK: блокирующих ошибок совместимости нет.")
    if validation.warnings:
        status_lines.append("### Предупреждения")
        status_lines.extend(f"- {item}" for item in validation.warnings)

    return f"""# Предпросмотр DBMS Lab: {meta.get('name', 'Сгенерированный проект СУБД')}

## Схема

{schema.get('description', 'Сгенерированная схема базы данных')}

```mermaid
{er_diagram(project)}
```

## Граф Модулей

```mermaid
{module_graph(project)}
```

## Модули И Параметры

| Модуль | Назначение | Ключевые параметры |
| --- | --- | --- |
{chr(10).join(module_rows)}

## Проверка Совместимости

{chr(10).join(status_lines)}

## Дерево Генерируемых Файлов

```text
{file_tree(project)}
```

## Команды Запуска

```bash
docker compose up -d
./scripts/setup.sh
./scripts/validate.sh
```
"""


def main() -> int:
    parser = argparse.ArgumentParser(description="Сгенерировать Markdown-preview проекта СУБД.")
    parser.add_argument("project_file", type=Path)
    parser.add_argument("--output", type=Path, default=Path("PREVIEW.md"))
    args = parser.parse_args()

    project = load_project(args.project_file)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(render(project), encoding="utf-8")
    print(f"Предпросмотр записан: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
