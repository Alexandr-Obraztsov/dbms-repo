# Roadmap

## v1: Skill-First

- Cursor Skill ведет интервью.
- Детерминированные Python-скрипты рендерят предпросмотр и итоговый результат проекта.
- README-предпросмотр работает как контрольная поверхность.
- Docker proof фиксирует доказательства проверки.

## v2: MCP Tools

Открыть тот же runtime через MCP tools:

- `list_modules`
- `validate_project`
- `render_preview`
- `render_project`
- `run_docker`

MCP server должен вызывать существующие scripts или ту же internal library, а не дублировать логику генерации.

## v3: Visual UI

Добавить опциональную graph-style панель настройки:

- schema node;
- lab module nodes;
- правый inspector параметров;
- live-статус совместимости;
- действия предпросмотра и экспорта.