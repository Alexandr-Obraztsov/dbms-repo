# Пример Интернет-Магазина

Этот пример проверяет DBMS Lab Builder skill без живого интервью.

```bash
python3 ../../skills/dbms-lab-builder/scripts/validate_project.py dbms.project.yaml
python3 ../../skills/dbms-lab-builder/scripts/render_preview.py dbms.project.yaml --output PREVIEW.md
python3 ../../skills/dbms-lab-builder/scripts/render_project.py dbms.project.yaml --output generated-dbms-project
```

После этого сгенерированный проект можно проверить статически:

```bash
python3 ../../skills/dbms-lab-builder/scripts/run_docker.py generated-dbms-project --skip-up
```
