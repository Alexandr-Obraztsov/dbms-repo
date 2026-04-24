# Шаблон Вывода

`dbms.project.yaml` — источник истины. Агент может обсуждать идеи в чате, но генерация обязана читать этот файл.

## Минимальная Структура

```yaml
project:
  name: generated-dbms-project
  dbms: sqlserver
  database: ShopLabDB
  output_dir: generated-dbms-project

docker:
  sa_password: YourStrongPassw0rd!
  sql_version: "2022-latest"
  containers:
    - name: sql1
      port: 14331
    - name: sql2
      port: 14332

schema:
  description: База данных интернет-магазина
  tables:
    - name: customers
      columns:
        - { name: customer_id, type: INT, primary_key: true, identity: true }
        - { name: email, type: NVARCHAR(255), nullable: false, unique: true }
      seed_rows:
        - { email: "alice@example.com" }

modules:
  - id: tde
    enabled: true
    params:
      certificate_name: TDE_Cert
  - id: sql_audit
    enabled: true
    params: {}
```

## Поля Project

- `project.name`: читаемое имя проекта и имя папки по умолчанию.
- `project.dbms`: сейчас `sqlserver`.
- `project.database`: имя SQL database.
- `project.output_dir`: цель генерации относительно текущего workspace.

## Поля Docker

- `docker.sa_password`: пароль SQL Server SA. Используй сильное значение по умолчанию и разрешай переопределение.
- `docker.sql_version`: suffix образа SQL Server.
- `docker.containers`: список контейнеров SQL Server с host-портами.

## Поля Schema

Используй модель tables/columns, чтобы скрипты стабильно рендерили SQL и Mermaid.

Поля column:

- `name`
- `type`
- `primary_key`
- `identity`
- `nullable`
- `unique`
- `references`: `{ table: other_table, column: id }`

## Поля Module

Каждый module entry использует:

- `id`: id модуля из `module-catalog.md`;
- `enabled`: boolean, по умолчанию true;
- `params`: значения конкретного модуля.

## Сгенерированный Результат

Финальный проект должен содержать:

```text
README.md
PROOF.md
dbms.project.yaml
docker-compose.yml
.env.example
schema/schema.sql
schema/seed.sql
scripts/setup.sh
scripts/setup.bat
scripts/validate.sh
scripts/validate.bat
scripts/run-docker.sh
scripts/run-docker.bat
docs/module-summary.md
```

