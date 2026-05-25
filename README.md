# Internal File Storage

Внутреннее файловое хранилище с авторизацией, папками, загрузкой файлов в MinIO, ссылками на просмотр и управлением пользователями.

## Стек

- Backend: FastAPI
- Frontend: React + Vite
- Database: PostgreSQL
- Object storage: MinIO
- Reverse proxy: Nginx
- Runtime: Docker Compose

## Требования

- Docker
- Docker Compose v2
- Свободный порт для Nginx, по умолчанию `8080`

Для локальной разработки frontend без Docker дополнительно нужны Node.js и npm.

## Настройка `.env`

Создайте `.env` из примера:

```bash
cp .env.example .env
```

Минимально проверьте и измените значения:

```env
POSTGRES_DB=file_storage
POSTGRES_USER=file_storage
POSTGRES_PASSWORD=change_me

APP_BASE_URL=http://localhost:8080

MINIO_ACCESS_KEY=minioadmin
MINIO_SECRET_KEY=change_me_minio
MINIO_BUCKET=files
MINIO_SECURE=false
FILE_VIEW_TOKEN_EXPIRE_SECONDS=3600

JWT_SECRET_KEY=change_me_to_a_long_random_secret_32_chars_min
JWT_ALGORITHM=HS256
JWT_ACCESS_TOKEN_EXPIRE_MINUTES=60

ADMIN_EMAIL=admin@example.com
ADMIN_USERNAME=admin
ADMIN_PASSWORD=change_me_admin

NGINX_PORT=8080
BACKEND_CORS_ORIGINS=http://localhost:8080
```

Для production:

- замените все пароли и `JWT_SECRET_KEY`
- `JWT_SECRET_KEY` должен быть длинной случайной строкой
- `APP_BASE_URL` укажите как внутренний домен хранилища
- `BACKEND_CORS_ORIGINS` укажите только для внутреннего домена, например `https://storage.internal.example.com`

## Запуск

```bash
docker compose up --build
```

Backend при старте автоматически применяет Alembic-миграции и проверяет, что bucket MinIO существует.
Frontend собирается в Docker-образ и отдается как статические файлы через Nginx.

Остановить:

```bash
docker compose down
```

## Как Открыть UI

Откройте в браузере:

```text
http://localhost:8080
```

Если вы изменили `NGINX_PORT`, используйте этот порт.

Доступ к UI идет через Nginx. PostgreSQL и MinIO наружу не публикуются.

## Первый Админ

Первый администратор создается автоматически при старте backend из переменных:

```env
ADMIN_EMAIL=admin@example.com
ADMIN_USERNAME=admin
ADMIN_PASSWORD=change_me_admin
```

Войти можно по `ADMIN_USERNAME` или `ADMIN_EMAIL` и паролю `ADMIN_PASSWORD`.

Если пользователь с ролью `admin` уже существует, повторно первый админ не создается.

## Загрузка Файлов

1. Войдите в UI.
2. Откройте раздел `Файлы`.
3. При необходимости нажмите `Создать папку`.
4. Зайдите в нужную папку.
5. Нажмите `Загрузить файл`.
6. Выберите файл на компьютере.

Поддерживаются любые форматы файлов, включая фото и видео.

## Ссылка На Видео

1. Загрузите видео в разделе `Файлы`.
2. Найдите видео в списке.
3. Нажмите кнопку копирования ссылки рядом с файлом.
4. Передайте ссылку пользователю, которому нужен просмотр.

Ссылка ведет на внутренний endpoint просмотра файла и содержит короткоживущий token только для этого файла.
Backend читает объект из MinIO и отдает его через HTTP с поддержкой `Range`, поэтому видео можно открывать и перематывать в браузере без публикации MinIO наружу.
Время жизни таких ссылок задается `FILE_VIEW_TOKEN_EXPIRE_SECONDS`.

## Роли

`admin`:

- видит раздел `Пользователи`
- создает пользователей
- меняет роли `admin/user`
- деактивирует пользователей
- удаляет файлы
- удаляет папки
- выполняет все действия обычного пользователя

`user`:

- входит в систему
- видит папки и файлы
- создает папки
- загружает файлы
- открывает файлы
- копирует ссылки на файлы
- не видит раздел `Пользователи`
- не видит кнопку удаления файлов

## Полезные URL

- UI: `http://localhost:8080`
- Healthcheck: `http://localhost:8080/api/health`
- Login API: `POST /api/auth/login`
- Current user API: `GET /api/auth/me`

## Безопасность

- JWT secret берется только из `.env`
- пароли хранятся через bcrypt
- доступ к admin-действиям проверяется через role-based access control
- audit log пишется для `upload`, `delete`, `user_create`
- MinIO и PostgreSQL доступны только внутри Docker-сети
- просмотр файлов идет через backend; браузер не обращается к MinIO напрямую
- Nginx поддерживает загрузки до `10G`

## Production Checklist

- используйте внутренний DNS и HTTPS перед Nginx или на Nginx
- задайте `APP_BASE_URL` как production URL, например `https://storage.internal.example.com`
- задайте `BACKEND_CORS_ORIGINS` только для production URL
- замените все demo-пароли и ключи в `.env`
- не публикуйте порты PostgreSQL и MinIO наружу

## Production Deploy

Production-конфигурация рассчитана на один отдельный внутренний сервер. Внешние облака не используются: PostgreSQL, MinIO, backend, frontend и Nginx работают в Docker Compose на этом сервере.

Production-файлы:

- `docker-compose.prod.yml`
- `.env.production.example`
- `nginx/storage.local.conf`

### DNS

Настройте внутренний DNS или запись hosts так, чтобы домен указывал на IP сервера:

```text
storage.local -> <internal-server-ip>
```

Приложение публикуется только через Nginx:

```text
http://storage.local
```

PostgreSQL, backend, frontend, MinIO API и MinIO console не публикуются наружу напрямую. В `docker-compose.prod.yml` наружу открыт только порт Nginx `${NGINX_HTTP_PORT:-80}:80`.

### Подготовка `.env`

На сервере создайте production env:

```bash
cp .env.production.example .env.production
```

Обязательно замените:

- `POSTGRES_PASSWORD`
- `MINIO_ACCESS_KEY`
- `MINIO_SECRET_KEY`
- `JWT_SECRET_KEY`
- `ADMIN_PASSWORD`

Минимальные production-значения для домена `storage.local`:

```env
APP_BASE_URL=http://storage.local
BACKEND_CORS_ORIGINS=http://storage.local
NGINX_HTTP_PORT=80
```

`JWT_SECRET_KEY` должен быть случайной строкой длиной не меньше 32 символов.

### Запуск

```bash
docker compose --env-file .env.production -f docker-compose.prod.yml up --build -d
```

Проверить состояние:

```bash
docker compose --env-file .env.production -f docker-compose.prod.yml ps
curl -i http://storage.local/api/health
```

Ожидаемый healthcheck:

```json
{"status":"ok"}
```

### Остановка

```bash
docker compose --env-file .env.production -f docker-compose.prod.yml down
```

Данные при этом сохраняются в Docker volumes:

- `storage_postgres_data`
- `storage_minio_data`

Не используйте `docker compose down -v`, если не хотите удалить данные.

### Healthchecks

В production compose настроены healthchecks:

- PostgreSQL: `pg_isready`
- MinIO: `/minio/health/live` внутри Docker-сети
- Backend: `/api/health`
- Nginx: `/api/health` через reverse proxy

### Persistent Volumes

PostgreSQL хранит данные в volume:

```text
storage_postgres_data:/var/lib/postgresql/data
```

MinIO хранит объекты в volume:

```text
storage_minio_data:/data
```

Эти volumes должны входить в регулярный backup сервера.

## Backup

Создайте директорию для backup на сервере:

```bash
mkdir -p backups/postgres backups/minio
```

### PostgreSQL Backup

Логический backup базы:

```bash
docker compose --env-file .env.production -f docker-compose.prod.yml exec -T postgres \
  sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' \
  > backups/postgres/file_storage_$(date +%F_%H-%M-%S).dump
```

Проверить, что файл создан:

```bash
ls -lh backups/postgres
```

### MinIO Backup

Для MinIO backup проще всего копировать данные из volume через временный контейнер:

```bash
docker run --rm \
  -v storage_minio_data:/data:ro \
  -v "$PWD/backups/minio:/backup" \
  alpine \
  tar czf /backup/minio_$(date +%F_%H-%M-%S).tar.gz -C /data .
```

Проверить backup:

```bash
ls -lh backups/minio
```

## Restore

Перед restore остановите приложение или убедитесь, что никто не пишет новые данные.

```bash
docker compose --env-file .env.production -f docker-compose.prod.yml down
```

### PostgreSQL Restore

Поднимите только PostgreSQL:

```bash
docker compose --env-file .env.production -f docker-compose.prod.yml up -d postgres
```

Восстановите dump:

```bash
cat backups/postgres/<backup-file>.dump | docker compose --env-file .env.production -f docker-compose.prod.yml exec -T postgres \
  sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists'
```

После restore поднимите весь проект:

```bash
docker compose --env-file .env.production -f docker-compose.prod.yml up -d
```

### MinIO Restore

Остановите сервисы:

```bash
docker compose --env-file .env.production -f docker-compose.prod.yml down
```

Очистите текущий MinIO volume и распакуйте backup:

```bash
docker run --rm \
  -v storage_minio_data:/data \
  alpine \
  sh -c "rm -rf /data/*"

docker run --rm \
  -v storage_minio_data:/data \
  -v "$PWD/backups/minio:/backup:ro" \
  alpine \
  tar xzf /backup/<backup-file>.tar.gz -C /data
```

Поднимите проект:

```bash
docker compose --env-file .env.production -f docker-compose.prod.yml up -d
```

## Обновление Проекта На Сервере

1. Сделайте backup PostgreSQL и MinIO.
2. Получите новую версию проекта на сервере.
3. Проверьте `.env.production`: новые переменные из `.env.production.example` нужно добавить вручную.
4. Пересоберите и перезапустите сервисы:

```bash
docker compose --env-file .env.production -f docker-compose.prod.yml up --build -d
```

5. Проверьте healthcheck:

```bash
curl -i http://storage.local/api/health
docker compose --env-file .env.production -f docker-compose.prod.yml ps
```

Backend при старте автоматически применяет Alembic-миграции. Если обновление неудачное, остановите проект и восстановите PostgreSQL/MinIO из backup.
