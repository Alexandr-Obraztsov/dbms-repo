from __future__ import annotations

import json
import re
import shutil
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from string import Template
from typing import Any


KNOWN_MODULES: dict[str, dict[str, Any]] = {
    "tde": {"label": "TDE", "purpose": "Демонстрация Transparent Data Encryption"},
    "sql_audit": {"label": "SQL Audit", "purpose": "Аудит сервера и базы данных"},
    "extended_events": {"label": "Extended Events", "purpose": "Диагностическая event session"},
    "roles": {"label": "Roles", "purpose": "Пользователи и роли по принципу least privilege"},
    "backup_chain": {"label": "Цепочка Backup", "purpose": "Цепочка full, differential и log backup"},
    "restore_chain": {"label": "Цепочка Restore", "purpose": "Последовательность восстановления backup"},
    "master_recovery": {"label": "Восстановление Master", "purpose": "Демонстрация восстановления системной базы"},
    "log_shipping": {"label": "Log Shipping", "purpose": "Primary-secondary сценарий log shipping"},
    "replication": {"label": "Replication", "purpose": "Демонстрация publisher/distributor/subscriber"},
    "mirroring": {"label": "Mirroring", "purpose": "Топология principal/mirror/witness"},
    "sql_agent_jobs": {"label": "SQL Agent Jobs", "purpose": "Общая настройка SQL Agent"},
    "user_db_backup_jobs": {"label": "Backup Jobs Пользовательских БД", "purpose": "Jobs для backup пользовательских баз"},
    "system_db_backup_job": {"label": "Backup Job Системной БД", "purpose": "Job для backup системной базы"},
    "checkdb_job": {"label": "CHECKDB Job", "purpose": "Job для DBCC CHECKDB"},
    "index_maintenance": {"label": "Обслуживание Индексов", "purpose": "Job для обслуживания индексов"},
}

CONFLICTS: tuple[tuple[str, str, str], ...] = (
    ("replication", "mirroring", "Replication и mirroring используют несовместимые топологии отказоустойчивости."),
)

DEPENDENCIES: dict[str, list[str]] = {
    "restore_chain": ["backup_chain"],
    "user_db_backup_jobs": ["sql_agent_jobs"],
    "system_db_backup_job": ["sql_agent_jobs"],
    "checkdb_job": ["sql_agent_jobs"],
    "index_maintenance": ["sql_agent_jobs"],
}

MULTI_CONTAINER_MODULES = {"log_shipping", "replication", "mirroring", "tde"}


@dataclass
class ValidationResult:
    errors: list[str]
    warnings: list[str]

    @property
    def ok(self) -> bool:
        return not self.errors


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def load_project(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    suffix = path.suffix.lower()
    if suffix == ".json":
        data = json.loads(text)
    else:
        try:
            import yaml  # type: ignore
        except ImportError as exc:
            raise SystemExit(
                "Для YAML-файлов проекта нужен PyYAML. Установите его командой: python3 -m pip install pyyaml"
            ) from exc
        data = yaml.safe_load(text)
    if not isinstance(data, dict):
        raise SystemExit(f"Файл проекта должен содержать object/map: {path}")
    return data


def dump_project(data: dict[str, Any]) -> str:
    try:
        import yaml  # type: ignore

        return yaml.safe_dump(data, sort_keys=False, allow_unicode=True)
    except ImportError:
        return json.dumps(data, indent=2, ensure_ascii=False)


def enabled_modules(project: dict[str, Any]) -> list[dict[str, Any]]:
    modules = project.get("modules") or []
    if not isinstance(modules, list):
        return []
    return [m for m in modules if isinstance(m, dict) and m.get("enabled", True)]


def enabled_module_ids(project: dict[str, Any]) -> set[str]:
    return {str(m.get("id")) for m in enabled_modules(project) if m.get("id")}


def validate_project_data(project: dict[str, Any]) -> ValidationResult:
    errors: list[str] = []
    warnings: list[str] = []

    project_meta = project.get("project")
    if not isinstance(project_meta, dict):
        errors.append("Отсутствует обязательная секция: project")
        project_meta = {}

    database = project_meta.get("database")
    if not database:
        errors.append("Отсутствует обязательное поле: project.database")

    if project_meta.get("dbms", "sqlserver") != "sqlserver":
        warnings.append("В текущем MVP реализован только вывод для sqlserver.")

    docker = project.get("docker")
    if not isinstance(docker, dict):
        errors.append("Отсутствует обязательная секция: docker")
        docker = {}

    if not docker.get("sa_password"):
        errors.append("Отсутствует обязательное поле: docker.sa_password")

    containers = docker.get("containers") or []
    if not isinstance(containers, list) or not containers:
        errors.append("docker.containers должен содержать минимум один контейнер SQL Server")
        containers = []

    schema = project.get("schema")
    if not isinstance(schema, dict):
        errors.append("Отсутствует обязательная секция: schema")
        schema = {}

    tables = schema.get("tables") or []
    if not isinstance(tables, list) or not tables:
        errors.append("schema.tables должен содержать минимум одну таблицу")
        tables = []

    table_names: set[str] = set()
    for table in tables:
        if not isinstance(table, dict):
            errors.append("Каждая таблица в schema должна быть object/map")
            continue
        name = table.get("name")
        if not name:
            errors.append("Каждая таблица в schema требует поле name")
            continue
        if name in table_names:
            errors.append(f"Повторяющееся имя таблицы: {name}")
        table_names.add(str(name))
        columns = table.get("columns") or []
        if not isinstance(columns, list) or not columns:
            errors.append(f"Таблица {name} должна содержать минимум одну колонку")
            continue
        if not any(isinstance(c, dict) and c.get("primary_key") for c in columns):
            warnings.append(f"У таблицы {name} нет primary key")
        for column in columns:
            if not isinstance(column, dict):
                errors.append(f"Таблица {name} содержит колонку не в формате object/map")
                continue
            if not column.get("name") or not column.get("type"):
                errors.append(f"Каждая колонка в таблице {name} требует поля name и type")
            ref = column.get("references")
            if isinstance(ref, dict) and ref.get("table") and ref.get("table") not in table_names:
                # Allow forward references; checked after all tables below.
                pass

    for table in tables:
        if not isinstance(table, dict):
            continue
        for column in table.get("columns") or []:
            if not isinstance(column, dict):
                continue
            ref = column.get("references")
            if isinstance(ref, dict) and ref.get("table") not in table_names:
                errors.append(
                    f"Колонка {table.get('name')}.{column.get('name')} ссылается на неизвестную таблицу {ref.get('table')}"
                )

    module_ids = enabled_module_ids(project)
    for module_id in module_ids:
        if module_id not in KNOWN_MODULES:
            errors.append(f"Неизвестный module id: {module_id}")

    for left, right, reason in CONFLICTS:
        if left in module_ids and right in module_ids:
            errors.append(f"Конфликт модулей: {left} vs {right}. {reason}")

    for module_id, deps in DEPENDENCIES.items():
        if module_id in module_ids:
            for dep in deps:
                if dep not in module_ids:
                    errors.append(f"Модуль {module_id} требует {dep}")

    if module_ids & MULTI_CONTAINER_MODULES and len(containers) < 2:
        errors.append(
            "Выбранные модули требуют минимум два контейнера SQL Server: "
            + ", ".join(sorted(module_ids & MULTI_CONTAINER_MODULES))
        )

    if module_ids & {
        "sql_agent_jobs",
        "user_db_backup_jobs",
        "system_db_backup_job",
        "checkdb_job",
        "index_maintenance",
    }:
        docker["agent_enabled"] = True

    return ValidationResult(errors=errors, warnings=warnings)


def slug(value: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]+", "-", value.strip()).strip("-").lower() or "dbms-project"


def template_context(project: dict[str, Any]) -> dict[str, Any]:
    meta = project.get("project") or {}
    docker = project.get("docker") or {}
    schema = project.get("schema") or {}
    return {
        "project_name": meta.get("name") or "Лабораторный проект СУБД",
        "project_slug": slug(str(meta.get("name") or "generated-dbms-project")),
        "database": meta.get("database") or "LabDB",
        "dbms": meta.get("dbms") or "sqlserver",
        "schema_description": schema.get("description") or "Сгенерированная схема базы данных",
        "sa_password": docker.get("sa_password") or "YourStrongPassw0rd!",
        "sql_version": docker.get("sql_version") or "2022-latest",
        "generated_at": utc_now(),
    }


def render_template_file(template_path: Path, context: dict[str, Any]) -> str:
    text = template_path.read_text(encoding="utf-8")
    for key, value in context.items():
        text = text.replace("{{ " + key + " }}", str(value))
        text = text.replace("{{" + key + "}}", str(value))
    return Template(text).safe_substitute({k: str(v) for k, v in context.items()})


def run_command(command: list[str], cwd: Path | None = None, timeout: int = 120) -> tuple[int, str]:
    try:
        completed = subprocess.run(
            command,
            cwd=str(cwd) if cwd else None,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=timeout,
            check=False,
        )
        return completed.returncode, completed.stdout
    except FileNotFoundError:
        return 127, f"Команда не найдена: {command[0]}"
    except subprocess.TimeoutExpired as exc:
        return 124, (exc.stdout or "") + f"\nТаймаут после {timeout}s"


def docker_compose_cmd() -> list[str] | None:
    if shutil.which("docker"):
        return ["docker", "compose"]
    if shutil.which("docker-compose"):
        return ["docker-compose"]
    return None
