# EcoDispatch / GREENPULSE — 404team

Интегрированы командные React и математическое ядро из origin/main
`df9e8fcd079e452f65e38443626d3cef0119ebba` с проверенным FastAPI/SQLite backend.
Все наши изменения — только `feature/backend-qa`. Исходник ядра перенесён без изменений;
окружения, node_modules, SQLite и сборка из чужого коммита не копировались.

## Запуск (Windows PowerShell)

Python 3.12, Node.js 20+. Из корня репозитория:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe -m uvicorn backend.api:create_app --factory --host 127.0.0.1 --port 8000
```

В другом терминале:

```powershell
cd frontend
npm ci
npm run dev -- --host 127.0.0.1
```

Открыть http://127.0.0.1:5173. Vite направляет `/api` на 127.0.0.1:8000.
В текущем окружении проверено с CPython 3.12.14 из Codex runtime, окружение лежит
в `../.venv`: замените `.venv` на `../.venv` в Python-командах. Системный Python alias здесь не работает.
SQLite по умолчанию `ecodispatch.sqlite3`, отдельный путь задаётся `ECODISPATCH_DB`.
На первой загрузке UI создаёт официальный fleet только если сохранённой смены ещё нет.
Не запускайте второй `greenpulse.api` из origin/main: у него другая база/контракт.

## Проверки и воспроизводимость

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe tests/smoke_http.py
.\.venv\Scripts\python.exe -m backend.export_api_examples --check
.\.venv\Scripts\python.exe -m backend.experiment
cd frontend
npm run build
```

Результат эксперимента: 12 сценариев × A/B/C = 36 фактических строк.
A совпал с независимым эталоном в 4/12, B в 10/12, C в 12/12;
ошибок/недопустимых планов 0 для всех режимов. JSON/CSV, summary, controls-results,
входы/эталоны и provenance находятся в `docs/backend/experiment/`.
B дважды вызывает реальное ядро для одиночных рейсов; C — совместный расчёт.
Эталон не импортирует ядро и дополнительно сверён другим способом перебора на 160 сменах.
`--prepare` выполняет только независимую подготовку, не заменяет полный эксперимент.

Пример проигрыша B: M1=6/6, M2=10/10; срочные A=4/4, B=6/6, C=5/5, D=5/5,
несрочная E=30/30. B: M2:A+B, M1:C → 3 срочные/15 кг/15 мин.
Реальный C: M1:B, M2:C+D → 3 срочные/16 кг/16 мин; преимущество 1 кг.

## API и примеры для команды

Полный контракт и сквозной сценарий: `docs/backend/INTEGRATION.md`.
27 JSON-файлов реальных запросов/ответов: `docs/backend/api-examples/`; порядок и статусы в index.json.
OpenAPI: http://127.0.0.1:8000/docs.

| Метод и путь | Действие |
|---|---|
| GET /api/health | Процесс + optimizer_ready (импорт callable, не доказательство оптимальности) |
| GET /api/shift | Сохранённые {shift, plan}; 404 до первого reset/PUT |
| POST /api/shift/reset | {version, mode:single или fleet}, явный сброс истории |
| PUT /api/shift | Полный Shift с текущей version и неизменной completed |
| POST /api/shift/complete | {version, point_id, truck_id, actual_mass?, actual_time?} |
| POST /api/plan | Расчёт Shift без записи |
| GET /api/experiments | Реальные 36 строк сохранённого эксперимента |

Каждая запись увеличивает version, включая reset. 422 — неверное поле/ввод;
409 — устаревшая версия, повтор/неверное назначение или подмена истории;
502 — сбой/неверный ответ ядра; 503 — недоступное ядро/SQLite.
Ошибка не сохраняет новый план. Завершение фиксирует actual_mass/actual_time либо показанные
значения точки; редактирование исходных показаний не меняет снимок.
План включает inputs, факт/прогноз/остатки/превышения по машинам, итоги и причины deferred.
Причины относятся к добавлению в существующий план, не к любой возможной перестановке.

## Демонстрация

Dashboard: M1:A=30/15, M2:B+C=45/35, всего 3 срочные/75 кг/50 мин.
Simulation → complete A; M2 Time=25 → Apply limits: C+D, всего 2 срочные/65 кг/40 мин.
M1 Capacity=25 → превышение 5 кг, факт A остаётся, новых M1 не получает.
Fill=101 → понятный отказ; после reload восстановится последний корректный ввод/план.
Analytics показывает фактические результаты; History — неизменяемые снимки завершений.
Проверено в браузере через Vite proxy с реальным ядром и SQLite, включая перезапуск API.
Подтверждение: `docs/backend/E2E_RESULT.json`.

## Архитектура и ограничения

`backend/models.py`, `api.py`, `storage.py`: строгий ввод, immutable history, JSON-строка SQLite,
BEGIN IMMEDIATE + compare-and-swap version. `planning.py`: адаптер свободных точек/остатков;
ядро `greenpulse/optimizer.py` неизменно. Single использует отключённый технический второй slot.
Суммы/сравнения в adapter, oracle и baseline точные (Fraction от принятых конечных float).
JSON-отображение округляется; эксперимент сравнивает exact_metrics до округления.
Суммарное переполнение диапазона конечных float отклоняется с 422.

Локальный учебный прототип: одна общая смена, без авторизации; исходный набор отдельно в
`data/official.json`. Ядро экспоненциальное, предназначено для малых учебных смен; QA oracle ≤10 свободных точек.
Counterfactual и завершение всей смены из исходного UI не подключены, кнопки убраны;
обязательные функции работают через единственный backend. GPS/городские API не используются.
Кабинет хакатона, описание/слайды/видео и официальная сдача капитаном здесь не выполнялись.
Использованы Python stdlib, FastAPI/Pydantic/Uvicorn/HTTPX, командные React/Vite и Codex;
источники и ограничения раскрыть в материалах команды.

Постоянная память: `docs/backend/BACKEND_STATE.md`. Аудит до интеграции: `docs/backend/AUDIT.md`
(исторические BLOCKED сняты записью интеграции в памяти). Заготовки ИИ-журнала: `docs/backend/AI_LOG_DRAFT.md`.
