# DBMS Lab Builder Skill

DBMS Lab Builder — это Cursor Skill для создания готовых к запуску лабораторных проектов по СУБД из схемы базы данных и выбранных лабораторных модулей.

Skill оставляет Cursor chat главным интерфейсом: расспрашивает пользователя, фиксирует схему, выбирает совместимые модули, генерирует Markdown-preview, детерминированно создает файлы проекта, запускает Docker и записывает доказательство, что проект работает.

## Что Генерируется

```text
generated-dbms-project/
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
    module-summary.md
```

## Установка

Склонируйте репозиторий и скопируйте или создайте symlink `skills/dbms-lab-builder` в директорию Cursor skills:

```bash
mkdir -p ~/.cursor/skills
ln -s "$(pwd)/skills/dbms-lab-builder" ~/.cursor/skills/dbms-lab-builder
```

Для локального использования внутри конкретного проекта скопируйте skill в `.cursor/skills/dbms-lab-builder/` целевого проекта.

## Использование

В Cursor chat можно обратиться естественным языком:

```text
Создай лабораторный проект по СУБД для интернет-магазина. Сгенерируй схему,
добавь TDE, SQL Audit, backup jobs и index maintenance, затем покажи preview
и запусти Docker.
```

Skill спросит недостающие детали и создаст `dbms.project.yaml` перед генерацией файлов.

## Локальный Smoke Test Скриптов

```bash
python3 skills/dbms-lab-builder/scripts/validate_project.py examples/shop/dbms.project.yaml
python3 skills/dbms-lab-builder/scripts/render_preview.py examples/shop/dbms.project.yaml --output out/PREVIEW.md
python3 skills/dbms-lab-builder/scripts/render_project.py examples/shop/dbms.project.yaml --output out/generated-dbms-project
```

Доказательство через Docker требует Docker Desktop или совместимый Docker engine:

```bash
python3 skills/dbms-lab-builder/scripts/run_docker.py out/generated-dbms-project --skip-up
```

## Roadmap

- Добавить MCP-сервер, который откроет те же детерминированные скрипты как tools.
- Добавить более богатые наборы модулей для SQL Server, PostgreSQL и MySQL.
- Добавить опциональную Cursor/MCP UI-панель для редактирования модулей в graph-стиле.

