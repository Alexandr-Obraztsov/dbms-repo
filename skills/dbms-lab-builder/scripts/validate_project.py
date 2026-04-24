#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path

from _common import load_project, validate_project_data


def main() -> int:
    parser = argparse.ArgumentParser(description="Проверить файл проекта DBMS Lab Builder.")
    parser.add_argument("project_file", type=Path)
    args = parser.parse_args()

    project = load_project(args.project_file)
    result = validate_project_data(project)

    if result.warnings:
        print("Предупреждения:")
        for warning in result.warnings:
            print(f"- {warning}")

    if result.errors:
        print("Ошибки:")
        for error in result.errors:
            print(f"- {error}")
        return 1

    print("OK: описание проекта корректно")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
