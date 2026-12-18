# IntelengerAI Cloud
Платформа автоматизации дизайна в контексте бренда. Творческие решения остаются за дизайнером.

## Workspace
- **Lite** — упрощённая оболочка: AI-чат, брендбуки, проекты, библиотека файлов и команда.
- **Полная** — все основные функции плюс редактор и предпросмотр SVG/HTML, сохранение версий, текстовые вложения AI Studio.
- Версия выбирается владельцем при создании организации. Сотрудник наследует её по приглашению. Владелец может изменить её в «Команда»; существующие организации остаются на полной версии.

## Локальный запуск (macOS, Python 3.12)
 ```bash
git switch dev
git pull origin dev
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp -n .env.example .env
```

Для встроенного MLX на Apple Silicon установите дополнительно:
```bash
python -m pip install mlx-lm
bash start.sh
```
Откройте http://127.0.0.1:8001. Первый запуск модели может занять время; проверяйте /health и /health/ai.
Миграции выполняются автоматически. Локальный секрет сохраняется в instance/secret.key, если SECRET_KEY не задан. Не удаляйте instance без резервной копии.

### Режимы ИИ в .env
1. **Локальный MLX**: AI_MODE=local, AI_AUTOSTART=true. AI_BASE_URL=http://127.0.0.1:8080/v1; AI_MODEL — идентификатор установленной модели.
2. **Уже запущенная локальная модель**: AI_MODE=local, AI_AUTOSTART=false. Укажите адрес /v1 и точный идентификатор модели, напр. у Ollama/LM Studio.
3. **Внешняя модель**: AI_MODE=remote, AI_AUTOSTART=false. Не требуется MLX.
```dotenv
AI_MODE=remote
AI_AUTOSTART=false
AI_REMOTE_BASE_URL=https://openrouter.ai/api/v1
AI_REMOTE_API_KEY=YOUR_API_KEY
AI_REMOTE_MODELS=YOUR_MODEL_ID
```
4. **Оба варианта**: AI_MODE=both; задайте локальные и внешние параметры. Выбор доступен в AI Studio.
Список AI_REMOTE_MODELS разделяется запятыми. API-ключ никогда не отправляется в браузер; запросы и выбранный бренд-контекст передаются выбранному провайдеру. Не используйте конфиденциальные данные с внешним провайдером без разрешения организации.

## Production (Coolify / Docker)
Используйте ветку dev для staging, Dockerfile, порт 8001 и PostgreSQL. Для настоящего production задайте переменные окружения, не добавляйте их в Git:
```dotenv
APP_ENV=production
HOST=0.0.0.0
PORT=8001
SECRET_KEY=REPLACE_WITH_RANDOM_PERSISTENT_SECRET
DATABASE_URL=postgresql+psycopg://USER:PASSWORD@DB_HOST:5432/DB_NAME
TRUST_PROXY=true
AI_MODE=remote
AI_AUTOSTART=false
AI_REMOTE_BASE_URL=https://YOUR_PROVIDER/v1
AI_REMOTE_API_KEY=YOUR_API_KEY
AI_REMOTE_MODELS=YOUR_MODEL_ID
WEB_WORKERS=2
WEB_THREADS=4
```
Сгенерируйте SECRET_KEY командой `python -c "import secrets; print(secrets.token_hex(32))"`.
TRUST_PROXY=true только при одном доверенном reverse proxy и закрытом прямом доступе к контейнеру. Настройте TLS, поддержку потоковых ответов без буферизации и подходящие таймауты прокси. В production SQLite и отсутствующий стабильный секрет запрещены. Не меняйте ключ между воркерами/рестартами.
Перед миграцией сохраните резервную копию существующей БД, включая бинарные материалы. Проверяйте восстановление. Не запускайте миграции одновременно на нескольких репликах; первый запуск выполняйте одной репликой. Для больших материалов планируется отдельное объектное хранилище, текущий лимит 5 МиБ на файл. Для локального AI в production подключите отдельно запущенный OpenAI-совместимый сервер в приватной сети.

## Проверка
```bash
python -m pytest -q
python -m flask --app app db upgrade
```
CI проверяет Python 3.12, миграции SQLite, тесты, PostgreSQL и production-запуск через Gunicorn.

### Восстановление пароля оператором
На доверенном сервере администратор приложения может выполнить:
```bash
python -m flask --app app reset-password user@example.com
```
Введите новый пароль по защищённому запросу CLI. Старые сеансы будут отозваны. Не передавайте пароль в командной строке; проверяйте личность владельца через согласованный канал. Сброс доступен только операторам с серверным доступом.

 Перед публичным релизом выполните браузерную проверку обеих редакций и реальный запрос к выбранной модели. Требуются проверка восстановления из резервной копии, MFA и самостоятельное восстановление аккаунта, нагрузочное тестирование и аудит безопасности.
