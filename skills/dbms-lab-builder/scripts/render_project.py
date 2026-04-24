#!/usr/bin/env python3
from __future__ import annotations

import argparse
import os
import shutil
from pathlib import Path
from typing import Any

from _common import (
    KNOWN_MODULES,
    dump_project,
    enabled_module_ids,
    enabled_modules,
    load_project,
    render_template_file,
    template_context,
    validate_project_data,
)
from render_preview import er_diagram, module_graph


def sql_ident(name: str) -> str:
    return "[" + name.replace("]", "]]") + "]"


def render_schema_sql(project: dict[str, Any]) -> str:
    database = (project.get("project") or {}).get("database") or "LabDB"
    lines = [
        f"IF DB_ID(N'{database}') IS NULL",
        f"BEGIN",
        f"    CREATE DATABASE {sql_ident(database)};",
        f"END;",
        "GO",
        f"USE {sql_ident(database)};",
        "GO",
        "",
    ]
    for table in (project.get("schema") or {}).get("tables") or []:
        table_name = table["name"]
        column_lines = []
        table_constraints = []
        for column in table.get("columns") or []:
            col = f"    {sql_ident(column['name'])} {column['type']}"
            if column.get("identity"):
                col += " IDENTITY(1,1)"
            if not column.get("nullable", True) or column.get("primary_key"):
                col += " NOT NULL"
            else:
                col += " NULL"
            column_lines.append(col)
            if column.get("primary_key"):
                table_constraints.append(
                    f"    CONSTRAINT PK_{table_name}_{column['name']} PRIMARY KEY ({sql_ident(column['name'])})"
                )
            if column.get("unique"):
                table_constraints.append(
                    f"    CONSTRAINT UQ_{table_name}_{column['name']} UNIQUE ({sql_ident(column['name'])})"
                )
            ref = column.get("references")
            if isinstance(ref, dict) and ref.get("table") and ref.get("column"):
                table_constraints.append(
                    f"    CONSTRAINT FK_{table_name}_{column['name']}_{ref['table']} "
                    f"FOREIGN KEY ({sql_ident(column['name'])}) REFERENCES {sql_ident(ref['table'])}({sql_ident(ref['column'])})"
                )
        lines.append(f"IF OBJECT_ID(N'dbo.{table_name}', N'U') IS NULL")
        lines.append("BEGIN")
        lines.append(f"CREATE TABLE dbo.{sql_ident(table_name)} (")
        lines.append(",\n".join(column_lines + table_constraints))
        lines.append(");")
        lines.append("END;")
        lines.append("GO")
        lines.append("")
    return "\n".join(lines)


def sql_literal(value: Any) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, (int, float)):
        return str(value)
    return "N'" + str(value).replace("'", "''") + "'"


def render_seed_sql(project: dict[str, Any]) -> str:
    database = (project.get("project") or {}).get("database") or "LabDB"
    lines = [f"USE {sql_ident(database)};", "GO", ""]
    for table in (project.get("schema") or {}).get("tables") or []:
        rows = table.get("seed_rows") or []
        if not rows:
            continue
        table_name = table["name"]
        for row in rows:
            columns = list(row.keys())
            values = [sql_literal(row[col]) for col in columns]
            lines.append(
                f"INSERT INTO dbo.{sql_ident(table_name)} ({', '.join(sql_ident(c) for c in columns)}) "
                f"VALUES ({', '.join(values)});"
            )
        lines.append("GO")
        lines.append("")
    if len(lines) == 3:
        lines.append("-- Seed-строки не настроены.")
    return "\n".join(lines)


def render_module_sql(project: dict[str, Any]) -> str:
    database = (project.get("project") or {}).get("database") or "LabDB"
    module_ids = enabled_module_ids(project)
    lines = [f"USE {sql_ident(database)};", "GO", ""]

    if "roles" in module_ids:
        lines += [
            "IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = N'app_readonly') CREATE ROLE app_readonly;",
            "IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = N'app_writer') CREATE ROLE app_writer;",
            "GRANT SELECT TO app_readonly;",
            "GRANT SELECT, INSERT, UPDATE, DELETE TO app_writer;",
            "GO",
            "",
        ]
    if "sql_audit" in module_ids:
        lines += [
            "-- Заготовка SQL Audit: при необходимости измените путь под ваш Docker volume.",
            "IF NOT EXISTS (SELECT 1 FROM sys.server_audits WHERE name = N'LabAudit')",
            "BEGIN",
            "    CREATE SERVER AUDIT LabAudit TO FILE (FILEPATH = '/var/opt/mssql/audit/');",
            "    ALTER SERVER AUDIT LabAudit WITH (STATE = ON);",
            "END;",
            "GO",
            "",
        ]
    if "extended_events" in module_ids:
        lines += [
            "IF NOT EXISTS (SELECT 1 FROM sys.server_event_sessions WHERE name = N'LabExtendedEvents')",
            "BEGIN",
            "    CREATE EVENT SESSION LabExtendedEvents ON SERVER",
            "    ADD EVENT sqlserver.sql_statement_completed",
            "    ADD TARGET package0.event_file(SET filename=N'/var/opt/mssql/xe/lab_events.xel');",
            "    ALTER EVENT SESSION LabExtendedEvents ON SERVER STATE = START;",
            "END;",
            "GO",
            "",
        ]
    if "tde" in module_ids:
        lines += [
            "-- Заготовка TDE: проверьте пароли и backup сертификата перед production-использованием.",
            "USE master;",
            "GO",
            "IF NOT EXISTS (SELECT 1 FROM sys.symmetric_keys WHERE name = N'##MS_DatabaseMasterKey##')",
            "    CREATE MASTER KEY ENCRYPTION BY PASSWORD = 'ChangeThisMasterKeyPassw0rd!';",
            "GO",
            "IF NOT EXISTS (SELECT 1 FROM sys.certificates WHERE name = N'TDE_Cert')",
            "    CREATE CERTIFICATE TDE_Cert WITH SUBJECT = 'DBMS Lab TDE Certificate';",
            "GO",
            f"USE {sql_ident(database)};",
            "GO",
            "IF NOT EXISTS (SELECT 1 FROM sys.dm_database_encryption_keys WHERE database_id = DB_ID())",
            "    CREATE DATABASE ENCRYPTION KEY WITH ALGORITHM = AES_256 ENCRYPTION BY SERVER CERTIFICATE TDE_Cert;",
            "GO",
            f"ALTER DATABASE {sql_ident(database)} SET ENCRYPTION ON;",
            "GO",
            "",
        ]
    if "backup_chain" in module_ids or "user_db_backup_jobs" in module_ids:
        lines += [
            f"BACKUP DATABASE {sql_ident(database)} TO DISK = N'/var/opt/mssql/backup/{database}_full.bak' WITH INIT, COMPRESSION;",
            "GO",
            "",
        ]
    if "checkdb_job" in module_ids:
        lines += ["DBCC CHECKDB WITH NO_INFOMSGS;", "GO", ""]
    if len(lines) == 3:
        lines.append("-- Для выбранных модулей не потребовался дополнительный SQL.")
    return "\n".join(lines)


def render_compose(project: dict[str, Any]) -> str:
    docker = project.get("docker") or {}
    containers = docker.get("containers") or [{"name": "sql1", "port": 14331}]
    password = docker.get("sa_password") or "YourStrongPassw0rd!"
    version = docker.get("sql_version") or "2022-latest"
    agent_enabled = bool(docker.get("agent_enabled") or enabled_module_ids(project) & {
        "sql_agent_jobs",
        "user_db_backup_jobs",
        "system_db_backup_job",
        "checkdb_job",
        "index_maintenance",
    })

    lines = ["services:"]
    for idx, container in enumerate(containers, start=1):
        name = container.get("name") or f"sql{idx}"
        port = container.get("port") or (14330 + idx)
        lines += [
            f"  {name}:",
            f"    image: mcr.microsoft.com/mssql/server:{version}",
            "    platform: linux/amd64",
            "    environment:",
            '      ACCEPT_EULA: "Y"',
            f'      MSSQL_SA_PASSWORD: "{password}"',
            '      MSSQL_PID: "Developer"',
            f'      MSSQL_AGENT_ENABLED: "{str(agent_enabled).lower()}"',
            "    ports:",
            f'      - "{port}:1433"',
            "    volumes:",
            f"      - {name}_data:/var/opt/mssql",
            "      - ./backup:/var/opt/mssql/backup",
            "      - ./audit:/var/opt/mssql/audit",
            "      - ./xe:/var/opt/mssql/xe",
            "    healthcheck:",
            f'      test: ["CMD-SHELL", "/opt/mssql-tools18/bin/sqlcmd -S localhost -U sa -P \'{password}\' -C -Q \'SELECT 1\' -b -o /dev/null || exit 1"]',
            "      interval: 10s",
            "      timeout: 5s",
            "      retries: 10",
            "      start_period: 30s",
            "",
        ]
    lines.append("volumes:")
    for idx, container in enumerate(containers, start=1):
        name = container.get("name") or f"sql{idx}"
        lines.append(f"  {name}_data:")
    return "\n".join(lines) + "\n"


def module_summary(project: dict[str, Any]) -> str:
    lines = ["# Сводка Модулей", ""]
    for module in enabled_modules(project):
        module_id = str(module.get("id"))
        info = KNOWN_MODULES.get(module_id, {"label": module_id, "purpose": "Пользовательский модуль"})
        lines += [f"## {info['label']}", "", info["purpose"], ""]
        params = module.get("params") or {}
        if params:
            lines.append("Параметры:")
            lines.extend(f"- `{key}`: `{value}`" for key, value in sorted(params.items()))
            lines.append("")
    return "\n".join(lines)


def ensure_scripts_executable(output_dir: Path) -> None:
    for path in (output_dir / "scripts").glob("*.sh"):
        path.chmod(path.stat().st_mode | 0o755)


def write_template(output_path: Path, template_name: str, context: dict[str, Any], templates_dir: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(render_template_file(templates_dir / template_name, context), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Сгенерировать готовый к запуску лабораторный проект по СУБД.")
    parser.add_argument("project_file", type=Path)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--force", action="store_true", help="Перезаписать существующую директорию вывода.")
    args = parser.parse_args()

    project = load_project(args.project_file)
    validation = validate_project_data(project)
    if validation.errors:
        for error in validation.errors:
            print(f"ОШИБКА: {error}")
        return 1

    meta = project.get("project") or {}
    output_dir = args.output or Path(meta.get("output_dir") or "generated-dbms-project")
    if output_dir.exists() and args.force:
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    script_dir = Path(__file__).resolve().parent
    templates_dir = script_dir.parent / "templates"
    context = template_context(project)
    context.update(
        {
            "er_diagram": er_diagram(project),
            "module_graph": module_graph(project),
            "module_summary": module_summary(project),
        }
    )

    (output_dir / "schema").mkdir(exist_ok=True)
    (output_dir / "scripts").mkdir(exist_ok=True)
    (output_dir / "docs").mkdir(exist_ok=True)
    (output_dir / "backup").mkdir(exist_ok=True)
    (output_dir / "audit").mkdir(exist_ok=True)
    (output_dir / "xe").mkdir(exist_ok=True)

    (output_dir / "dbms.project.yaml").write_text(dump_project(project), encoding="utf-8")
    (output_dir / ".env.example").write_text(f"MSSQL_SA_PASSWORD={context['sa_password']}\n", encoding="utf-8")
    (output_dir / "docker-compose.yml").write_text(render_compose(project), encoding="utf-8")
    (output_dir / "schema" / "schema.sql").write_text(render_schema_sql(project), encoding="utf-8")
    (output_dir / "schema" / "seed.sql").write_text(render_seed_sql(project), encoding="utf-8")
    (output_dir / "schema" / "modules.sql").write_text(render_module_sql(project), encoding="utf-8")
    (output_dir / "docs" / "module-summary.md").write_text(module_summary(project), encoding="utf-8")

    write_template(output_dir / "README.md", "README.md.j2", context, templates_dir)
    write_template(output_dir / "PROOF.md", "PROOF.md.j2", context, templates_dir)
    write_template(output_dir / "scripts" / "setup.sh", "setup.sh.j2", context, templates_dir)
    write_template(output_dir / "scripts" / "setup.bat", "setup.bat.j2", context, templates_dir)
    write_template(output_dir / "scripts" / "validate.sh", "validate.sh.j2", context, templates_dir)
    write_template(output_dir / "scripts" / "validate.bat", "validate.bat.j2", context, templates_dir)
    write_template(output_dir / "scripts" / "run-docker.sh", "run-docker.sh.j2", context, templates_dir)
    write_template(output_dir / "scripts" / "run-docker.bat", "run-docker.bat.j2", context, templates_dir)

    ensure_scripts_executable(output_dir)
    print(f"Проект записан: {output_dir.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
