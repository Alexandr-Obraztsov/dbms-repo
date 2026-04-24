# Каталог Модулей

Модули — это детерминированные дополнения к схеме базы данных. Агент может рекомендовать модули, но совместимость всегда проверяет `scripts/validate_project.py`.

## Правила Совместимости

- `replication` конфликтует с `mirroring`.
- `log_shipping`, `replication` и `mirroring` требуют минимум два контейнера SQL Server.
- `sql_agent_jobs`, `checkdb_job`, `index_maintenance`, `user_db_backup_jobs` и `system_db_backup_job` требуют включенный SQL Agent.
- `tde` требует volume для backup и путей экспорта certificate/private key.
- `sql_audit` и `extended_events` требуют директории log/audit, видимые с хоста.

## Безопасность И Аудит

### `tde`

Демонстрация Transparent Data Encryption с экспортом сертификата, backup зашифрованной базы и восстановлением на втором экземпляре.

Параметры по умолчанию:

- `certificate_name`: `TDE_Cert`
- `algorithm`: `AES_256`
- `backup_filename`: `<database>_tde.bak`
- `certificate_file`: `TDE_Cert.cer`
- `private_key_file`: `TDE_Cert.pvk`

### `sql_audit`

SQL Server Audit со server/database audit specification и директорией вывода audit-файлов.

Параметры по умолчанию:

- `audit_name`: `LabAudit`
- `audit_dir`: `/audit`
- `audit_actions`: `DATABASE_OBJECT_CHANGE_GROUP`, `SCHEMA_OBJECT_ACCESS_GROUP`

### `extended_events`

Extended Events session для диагностики запросов и активности.

Параметры по умолчанию:

- `session_name`: `LabExtendedEvents`
- `xe_file`: `/xe/lab_events.xel`

### `roles`

Создает роли приложения, logins, users и примеры permissions для проверки least privilege.

Параметры по умолчанию:

- `readonly_role`: `app_readonly`
- `writer_role`: `app_writer`
- `admin_role`: `app_admin`

## Backup И Восстановление

### `backup_chain`

Цепочка full, differential и log backup для сгенерированной базы.

Параметры по умолчанию:

- `backup_dir`: `/var/opt/mssql/backup`
- `full_backup`: `<database>_full.bak`
- `diff_backup`: `<database>_diff.bak`
- `log_backup`: `<database>_log.trn`

### `restore_chain`

Последовательность restore для backup-файлов, созданных `backup_chain`.

Зависимости:

- Обычно используется вместе с `backup_chain`.

### `master_recovery`

Демонстрация backup/recovery системной базы.

Параметры по умолчанию:

- `system_backup_dir`: `/var/opt/mssql/backup/system`

## Репликация И Отказоустойчивость

### `log_shipping`

Primary/secondary сценарий backup-copy-restore.

Требования:

- минимум два контейнера SQL Server;
- общий backup volume.

### `replication`

Демонстрация replication в стиле publisher, distributor и subscriber.

Конфликты:

- `mirroring`

### `mirroring`

Топология principal, mirror и опциональный witness.

Конфликты:

- `replication`

## Задания Обслуживания

### `sql_agent_jobs`

Включает SQL Server Agent и подготавливает общую инфраструктуру jobs.

### `user_db_backup_jobs`

SQL Agent jobs для backup пользовательских баз.

Требует:

- `sql_agent_jobs`

### `system_db_backup_job`

SQL Agent job для backup системной базы.

Требует:

- `sql_agent_jobs`

### `checkdb_job`

SQL Agent job для `DBCC CHECKDB`.

Требует:

- `sql_agent_jobs`

### `index_maintenance`

SQL Agent job для index rebuild/reorganize обслуживания.

Требует:

- `sql_agent_jobs`