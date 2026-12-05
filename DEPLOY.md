# Публичная ссылка для защиты

## Текущее развёртывание Render (05.12.2026)

**VERIFIED: https://greenpulse-404team.onrender.com/**. NN загружена,9/9,33HTTPS,3D/рейсы/restore проверены. Реальные метрики в docs/team/RENDER_MEMORY_CHECK.json,отчёт docs/team/RENDER_DEPLOYMENT.md.

`render.yaml` задаёт Docker Web Service, ветку `feature/team-integration`, регион Frankfurt,
только `plan: free`, health `/api/health`. Нейросеть включена Dockerfile (`WITH_NN=1` по умолчанию).
Для подключения публичного репозитория не нужно предоставлять доступ ко всем приватным GitHub-репозиториям.
SQLite находится в `/tmp`; бесплатный диск временный, смены могут сбрасываться после перезапуска/деплоя.

Перед передачей ссылки жюри проверить не только HTML, но и `health.neural.nn_available=true`,
`/api/control-runs` 9/9, реальный сценарий100 (`model=nn_v2`), exact/heuristic, поломку/restore+10,
выполнение заезда и 3D. Проверить память на Render Free (512MB) при warmup и NN100.
При OOM сообщить владельцу и не отключать NN или переходить на платный тариф без разрешения.
Free-сервис засыпает без запросов; холодный запуск может задержать первое открытие.

Временный туннель проверен отдельно; он зависит от ноутбука и не заменяет облачный сервис.
Наличие render.yaml не означает, что Render уже развёрнут: фактический URL и проверки фиксируются
в docs/backend/BACKEND_STATE.md только после успешного облачного запуска.

Сначала проверьте локальную программу. Интерфейс и API раздаются одним сервером из `frontend/dist`.
Это учебный MVP без авторизации: любой посетитель публичного экземпляра может изменить его общие демонстрационные данные. Не используйте реальные/личные данные. Публичная база отделена от рабочей базы локального запуска. Не публикуйте токены, `.env`, рабочие базы или логи.

## 1. Быстрый показ по ссылке — Cloudflare Quick Tunnel

1. Установите Python 3.12 и Node.js 20+. Один раз запустите `Start-GreenPulse.cmd`, чтобы установить зависимости, и убедитесь, что демонстрация проходит 9/9.
2. Установите cloudflared, если его нет: Windows `winget install --id Cloudflare.cloudflared`, macOS `brew install cloudflared`.
3. В PowerShell из корня проекта запустите:
   ```powershell
   .\.venv\Scripts\python.exe serve_public.py --port 8080
   ```
   На Linux/macOS используйте `.venv/bin/python serve_public.py --port 8080`.
   Это создаёт отдельную `greenpulse-public.sqlite3` (и её demo-базу), а не трогает `greenpulse.sqlite3` локального запуска. Сервер слушает только loopback и может работать одновременно с локальной программой на 8000/5173.
4. В другом окне запустите:
   ```powershell
   cloudflared tunnel --url http://127.0.0.1:8080
   ```
5. Скопируйте выданный `https://…trycloudflare.com`, проверьте на телефоне через мобильный интернет: страница, `/api/health`, «Демонстрация → Прогнать все» (9/9), сценарий поломки. Не закрывайте два окна и не переводите ноутбук в сон до окончания защиты.

Quick Tunnel предназначен для тестирования, не имеет гарантии доступности, а при перезапуске ссылка меняется. Делитесь ею только с жюри и остановите после защиты (`Ctrl+C`). Не используйте её как промышленный сервис. Резерв — рабочий локальный MVP и записанное видео. Документация: https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/.

## 2. Hugging Face Spaces (Docker, независимый от ноутбука экземпляр)

Создайте Space с SDK Docker и доступом Public только для публичной демонстрации. Взяв чистую копию финального коммита (без рабочих баз/секретов), установите `huggingface_hub` и войдите с токеном с правом записи в этот Space. Токен не сохраняйте в файлах репозитория.

```powershell
python -m pip install -U huggingface_hub
hf auth login
hf upload ИМЯ/greenpulse . . --repo-type space --exclude ".git/**" ".venv/**" "**/node_modules/**" "**/dist/**" "**/__pycache__/**" "*.sqlite3*" "**/*.sqlite3*" ".env*" "**/.env*" ".greenpulse-logs/**" "release/**" "backend/vendor/greentech/data/train_big.jsonl"
hf upload ИМЯ/greenpulse deploy/huggingface/README.md README.md --repo-type space
```
Вторая команда записывает метаданные Spaces (`sdk: docker`, `app_port: 8000`). Дождитесь успешного билда, затем проверьте ссылку вида `https://ИМЯ-greenpulse.hf.space` с другого устройства. Срок сборки, квоты и доступность зависят от провайдера. Если установку PyTorch не удаётся завершить, используйте образ без нейросети (`ARG WITH_NN=0`): эвристика честно маркируется как приближённая. Документация CLI: https://huggingface.co/docs/huggingface_hub/en/guides/cli.

## 3. Docker на локальном компьютере/сервере

```shell
docker build -t greenpulse .
docker run --rm -p 127.0.0.1:8080:8000 greenpulse
```
В браузере: `http://127.0.0.1:8080`. Для образа без нейросети: `docker build --build-arg WITH_NN=0 -t greenpulse .`.

Публикация на облачной площадке и запуск туннеля — отдельные операции; наличие Dockerfile не означает, что уже существует публичная ссылка. Docker-развёртывание следует проверить в конкретной среде.
