#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path

from _common import docker_compose_cmd, run_command, utc_now


def fenced(text: str) -> str:
    cleaned = text.strip() or "(нет вывода)"
    return f"```text\n{cleaned}\n```"


def append_proof(project_dir: Path, sections: list[str]) -> None:
    proof_path = project_dir / "PROOF.md"
    existing = proof_path.read_text(encoding="utf-8") if proof_path.exists() else "# Доказательство Работы\n"
    text = existing.rstrip() + "\n\n## Запуск Проверки: " + utc_now() + "\n\n" + "\n\n".join(sections) + "\n"
    proof_path.write_text(text, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Запустить Docker и собрать proof для сгенерированного проекта СУБД.")
    parser.add_argument("project_dir", type=Path)
    parser.add_argument("--skip-up", action="store_true", help="Не запускать контейнеры; выполнить только static proof.")
    parser.add_argument("--timeout", type=int, default=180)
    args = parser.parse_args()

    project_dir = args.project_dir
    sections: list[str] = []

    if not project_dir.is_dir():
        print(f"ОШИБКА: директория проекта не найдена: {project_dir}")
        return 1

    compose = docker_compose_cmd()
    if compose is None:
        sections.append("### Доступность Docker\n\nКоманда docker compose не найдена в PATH.")
        append_proof(project_dir, sections)
        print("Команда docker compose не найдена. Статический PROOF.md обновлен.")
        return 2

    code, output = run_command(compose + ["config"], cwd=project_dir, timeout=60)
    sections.append(f"### docker compose config\n\nКод выхода: `{code}`\n\n{fenced(output)}")
    if code != 0:
        append_proof(project_dir, sections)
        print("docker compose config завершился ошибкой. PROOF.md обновлен.")
        return code

    if not args.skip_up:
        code, output = run_command(compose + ["up", "-d"], cwd=project_dir, timeout=args.timeout)
        sections.append(f"### docker compose up -d\n\nКод выхода: `{code}`\n\n{fenced(output)}")
        if code != 0:
            append_proof(project_dir, sections)
            print("docker compose up завершился ошибкой. PROOF.md обновлен.")
            return code

        code, output = run_command(compose + ["ps"], cwd=project_dir, timeout=60)
        sections.append(f"### docker compose ps\n\nКод выхода: `{code}`\n\n{fenced(output)}")

        validate_script = project_dir / "scripts" / "validate.sh"
        if validate_script.exists():
            code, output = run_command(["bash", str(validate_script)], cwd=project_dir, timeout=args.timeout)
            sections.append(f"### scripts/validate.sh\n\nКод выхода: `{code}`\n\n{fenced(output)}")
        else:
            sections.append("### scripts/validate.sh\n\nValidation script не найден.")
    else:
        sections.append("### docker compose up -d\n\nПропущено из-за `--skip-up`.")

    append_proof(project_dir, sections)
    print(f"Доказательство обновлено: {(project_dir / 'PROOF.md').resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
