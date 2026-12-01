# Инструкция по работе с портативным PostgreSQL

База данных находится в папке проекта `pgdata/`, исполняемые файлы — в `pgsql/bin/`.

## 1. Важное требование к `.env`
Портативный сервер в этом проекте настроен на порт **5432**. Убедитесь, что в файле `.env` указано именно это значение:
```env
REGISTER_DATABASE_URL=postgresql+psycopg://kip_register:KipReg_2026%21@localhost:5432/kip_register
```

## 2. Управление сервером (выполнять в корне проекта)

**Запуск сервера:**
```powershell
.\pgsql\bin\pg_ctl.exe -D .\pgdata -l .\pgdata\postgres.log start
```
*(Ожидаемый ответ: `waiting for server to start.... done` / `server started`)*

**Остановка сервера:**
```powershell
.\pgsql\bin\pg_ctl.exe -D .\pgdata -l .\pgdata\postgres.log stop
```

**Проверка статуса:**
```powershell
.\pgsql\bin\pg_ctl.exe -D .\pgdata status
```

**Принудительная остановка (если сервер завис):**
```powershell
Stop-Process -Name postgres -Force -ErrorAction SilentlyContinue
Remove-Item .\pgdata\postmaster.pid -ErrorAction SilentlyContinue
```

## 3. Подключение через psql

**Подключение как суперпользователь (postgres):**
Пароль: `PortReg_2026!`
```powershell
$env:PGPASSWORD='PortReg_2026!'; .\pgsql\bin\psql.exe -U postgres -p 5432 -d kip_register
```

**Подключение как пользователь приложения (kip_register):**
Пароль: `KipReg_2026!`
```powershell
$env:PGPASSWORD='KipReg_2026!'; .\pgsql\bin\psql.exe -U kip_register -p 5432 -d kip_register
```

## 4. Полная очистка БД (для тестовой среды)
Если нужно полностью пересоздать схему с нуля (удаляет все таблицы и данные):
```powershell
$env:PGPASSWORD='PortReg_2026!'; .\pgsql\bin\psql.exe -U postgres -p 5432 -d kip_register -c "DROP SCHEMA public CASCADE; CREATE SCHEMA public; GRANT ALL ON SCHEMA public TO kip_register; GRANT ALL ON SCHEMA public TO public;"
```
После этого можно запускать `python reset_db.py` или `alembic upgrade head`.