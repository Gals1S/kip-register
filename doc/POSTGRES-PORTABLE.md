# Инструкция по работе с портативным PostgreSQL

База данных находится в папке проекта `pgdata/`, исполняемые файлы — в `pgsql/bin/`.

## 1. Важное требование к `.env`

Портативный сервер в этом проекте настроен на порт **5433**. В файле `.env` должен быть указан именно этот порт и адрес `127.0.0.1` (не `localhost`, чтобы избежать проблем с резолвингом IPv6):

```
REGISTER_DATABASE_URL=postgresql+psycopg://kip_register:KipReg_2026%21@127.0.0.1:5433/kip_register
```

> **Примечание:** пароль в URL закодирован: `%21` = `!`. При прямом использовании в `psql` или `psycopg.connect()` пароль указывается как `KipReg_2026!` (без URL-кодирования).

## 2. Управление сервером (выполнять в корне проекта)

### Запуск сервера (рекомендуемый способ)
Всегда явно указывайте порт через `-o "-p 5433"`, чтобы избежать конфликта с системным PostgreSQL на порту 5432:

```powershell
.\pgsql\bin\pg_ctl.exe -D .\pgdata -l .\pgdata\postgres.log -o "-p 5433" start
```

Ожидаемый ответ:
```
waiting for server to start.... done
server started
```

### Остановка сервера
```powershell
.\pgsql\bin\pg_ctl.exe -D .\pgdata -l .\pgdata\postgres.log stop
```

### Проверка статуса
```powershell
.\pgsql\bin\pg_ctl.exe -D .\pgdata status
```

### Принудительная остановка (если сервер завис)
```powershell
Stop-Process -Name postgres -Force -ErrorAction SilentlyContinue
Remove-Item .\pgdata\postmaster.pid -ErrorAction SilentlyContinue
```

## 3. Подключение через psql

### Подключение как суперпользователь (postgres)
Пароль: `PortReg_2026!`

```powershell
$env:PGPASSWORD='PortReg_2026!'; .\pgsql\bin\psql.exe -h 127.0.0.1 -p 5433 -U postgres -d kip_register
```

### Подключение как пользователь приложения (kip_register)
Пароль: `KipReg_2026!`

```powershell
$env:PGPASSWORD='KipReg_2026!'; .\pgsql\bin\psql.exe -h 127.0.0.1 -p 5433 -U kip_register -d kip_register
```

> **Примечание:** При вводе пароля в `psql` символы не отображаются (даже звёздочки) — это нормальное поведение Windows. Набирайте пароль вслепую и нажимайте `Enter`.

## 4. Полная очистка БД (для тестовой среды)

Если нужно полностью пересоздать схему с нуля (удаляет все таблицы и данные):

```powershell
$env:PGPASSWORD='PortReg_2026!'; .\pgsql\bin\psql.exe -h 127.0.0.1 -p 5433 -U postgres -d kip_register -c "DROP SCHEMA public CASCADE; CREATE SCHEMA public; GRANT ALL ON SCHEMA public TO kip_register; GRANT ALL ON SCHEMA public TO public;"
```

После этого можно запускать `python reset_db.py` или `alembic upgrade head`.

## 5. Запуск тестов (pytest)

### Подготовка переменных окружения

Перед запуском тестов необходимо установить переменные окружения. Тесты используют отдельную переменную `REGISTER_TEST_DATABASE_URL`:

```powershell
# Установить URL для тестовой БД (использует ту же БД, что и приложение)
$env:REGISTER_TEST_DATABASE_URL = "postgresql+psycopg://kip_register:KipReg_2026%21@127.0.0.1:5433/kip_register"
```

> **Важно:** если `REGISTER_TEST_DATABASE_URL` не установлена, `conftest.py` автоматически берёт `REGISTER_DATABASE_URL` и заменяет имя базы на `kip_register_test`. Если такой базы не существует — тесты зависнут на подключении.

### Запуск тестов

```powershell
# Запустить все тесты
pytest -q

# Запустить только независимые тесты (Уровень 2)
pytest tests/independent/ -q

# Запустить конкретный файл
pytest tests/independent/test_devices_api.py -q
```

> **Предупреждение:** тесты очищают все таблицы в тестовой БД перед каждым тестом (фикстура `_clean_tables` с `autouse=True`). Если в базе есть важные данные — используйте отдельную тестовую БД или сделайте резервную копию.

## 6. Диагностика проблем

### Сервер не запускается ("could not start server")
1. Проверьте лог:
   ```powershell
   Get-Content .\pgdata\postgres.log -Tail 20
   ```
2. Удалите файл блокировки и повторите запуск:
   ```powershell
   Remove-Item .\pgdata\postmaster.pid -ErrorAction SilentlyContinue
   .\pgsql\bin\pg_ctl.exe -D .\pgdata -l .\pgdata\postgres.log -o "-p 5433" start
   ```

### Тесты зависают на подключении ("KeyboardInterrupt" в psycopg)
1. Убедитесь, что сервер запущен:
   ```powershell
   netstat -ano | findstr ":5433"
   ```
   Должна быть строка со статусом `LISTENING`.

2. Проверьте, что переменная окружения установлена правильно (с `127.0.0.1`, а не `localhost`):
   ```powershell
   $env:REGISTER_TEST_DATABASE_URL
   ```

3. Проверьте прямое подключение через Python:
   ```powershell
   python -c "import psycopg; conn = psycopg.connect(host='127.0.0.1', port=5433, dbname='kip_register', user='kip_register', password='KipReg_2026!'); print('УСПЕХ'); conn.close()"
   ```

### Конфликт с системным PostgreSQL на порту 5432
Если в системе установлен другой PostgreSQL (например, от другого проекта), он может занимать порт 5432. Наш портативный сервер всегда должен запускаться на порту **5433** (через `-o "-p 5433"`), чтобы избежать конфликта.

## 7. Резюме для арбитра (быстрый старт)

Для развёртывания среды и запуска тестов выполните следующие команды в указанном порядке:

```powershell
# 1. Запустить портативный PostgreSQL на порту 5433
.\pgsql\bin\pg_ctl.exe -D .\pgdata -l .\pgdata\postgres.log -o "-p 5433" start

# 2. Проверить, что порт слушается
netstat -ano | findstr ":5433"

# 3. Установить переменные окружения для тестов
$env:REGISTER_TEST_DATABASE_URL = "postgresql+psycopg://kip_register:KipReg_2026%21@127.0.0.1:5433/kip_register"

# 4. Запустить тесты
pytest -q
```

Ожидаемый результат: все тесты проходят (например, `315 passed`).