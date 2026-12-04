# BACKEND_STATE — EcoDispatch / 404team

> Этот файл — постоянная память участника №2 (Backend & QA). Хранить в `docs/backend/BACKEND_STATE.md` в ветке `feature/backend-qa`. Читать первым в новой сессии, перед изменениями, после сжатия контекста и после получения изменений команды. После существенного действия сразу обновлять. Не переписывать историю молча. Не путать «написано» и «проверено».

## 0. Быстрое восстановление контекста

- Проект: EcoDispatch, **GreenTech — «План вывоза вторсырья»**, студенческая лига Co-Pilot.
- Репозиторий: https://github.com/ytkablack-hue/Repository-404team
- Рабочая ветка: `feature/backend-qa`; базовая: пока `main`, проверить актуальность.
- Участник №2: FastAPI, SQLite, API, хранение истории, независимый эталон, интеграция, воспроизводимость и README.
- №1 владеет основным ядром и режимами A/B/C; №3 — React Dashboard. Не перезаписывать чужие файлы и ветки без согласования.
- Источник истины: официальный Word `CoPilot-Student-Final-Balanced-2026 (1).docx`, GreenTech и общие правила.
- Основной приоритет: обязательные контрольные проверки. Никаких обязательных внешних сервисов. Реальный 2ГИС не требуется.
- Дедлайны по времени Астаны: 04.12 13:00 (кейс), 04.12 19:00 (промежуточная версия), 05.12 12:00 (сдача), 05.12 12:00–14:00 (защита). Работать только в разрешённые организаторами часы.

## 1. Текущая сводка (обновлять)

| Поле | Значение |
|---|---|
| Последнее обновление (Астана) | 04.12.2026 13:43 |
| Текущая фаза | Phase 3/4 VERIFIED: real kernel + React + SQLite + 36 runs; Phase 5 — передача |
| Рабочая ветка | feature/backend-qa; upstream origin/feature/backend-qa |
| SHA базы | db742c3 — стартовая база; выбранные файлы команды из origin/main=df9e8fcd079e452f65e38443626d3cef0119ebba |
| Последний опубликованный SHA кода | d206b5c649e241d74623fd5155f6b383c4f82db7; последующий коммит только памяти |
| Последний проверенный SHA/состояние | Интеграционные файлы поверх 3579735; 40 passed, build passed, real browser E2E passed; kernel source df9e8fc |
| Последний успешный тестовый запуск | 40 passed, 0 failed, 2.866 s; build + 27 examples + real HTTP/UI/restart + 36 runs passed |
| Текущий статус | VERIFIED: backend/kernel/frontend integration и обязательный эксперимент; официальная сдача не выполнялась |
| Следующее критическое действие | Опубликовать интеграционные commits и передать капитану SHA/README/результаты |
| Блокер | Технических блокеров интеграции нет; отдельного письменного подтверждения участников нет, совместимость проверена фактически |

Статусы: NOT RUN (не выполнялось), IN PROGRESS (в работе), VERIFIED (фактически проверено), FAILED (проверка не прошла), BLOCKED (указать конкретный блокер). READY не использовать без указания проверок.

## 2. Незыблемые правила

- Точка — отдельный заезд туда-обратно; время складывается. Партия целиком одной машине. Срочная при заполнении ≥85%.
- Выбирать максимальное число срочных, затем массу, затем минимальное время. Одна машина: при полном равенстве алфавитный порядок ID. Две: любой равный оптимум допустим.
- Исходные данные отдельно от алгоритма; жюри может менять значения.
- Валидация, сохранение последнего корректного результата при ошибке.
- Выполненные заезды и их затраты неизменны. Пересчёт только свободных точек; при превышении уже затраченного показать величину и запретить новые назначения на эту машину.
- Для отложенной срочной точки указать мешающие лимиты (масса и/или время) относительно текущего плана.
- No secrets, no force push, no main writes, no фальсификация результатов. В официальном журнале ИИ фиксируется каждый запрос/уточнение отдельно; не подменять журнал этим файлом.

## 3. Фактическая структура и контракт (заполнить после проверки)

| Компонент | Реальный путь / контракт / версия | Владелец |
|---|---|---|
| Основной оптимизатор | backend/greenpulse/optimizer.py, неизменный файл из df9e8fc | №1 |
| Адаптер к ядру | backend/planning.py: team_solver(Shift), остатки/Fraction/single slot | №2 |
| Pydantic модели / валидация | backend/models.py | №2 |
| FastAPI entrypoint | backend.api:create_app --factory | №2 |
| SQLite storage / схема | backend/storage.py; одна JSON-строка, CAS version | №2 |
| Стартовый набор | data/official.json, оригинальный A–D | команда |
| Эталонный скрипт | backend/reference.py; независимо от ядра | №2 |
| Контрольные тесты | tests/test_backend.py, tests/test_experiment.py, tests/smoke_http.py | №2 |
| Эксперимент / входы / результаты | backend/experiment.py; docs/backend/experiment: 36 JSON/CSV строк, summary/provenance/controls-results | №1 + №2 |
| React / API-клиент | frontend/src из df9e8fc; api.ts и интеграционные правки, Vite /api proxy | №3 + интеграция №2 |
| README / команды запуска | README.md | №2 + капитан |

API shift-v1 описан в README.md, INTEGRATION.md, /docs и 27 api-examples; совместимость с перенесённым UI подтверждена браузером.

Запуск: python -m uvicorn backend.api:create_app --factory + frontend/npm run dev. Тесты: unittest discover. Эксперимент: python -m backend.experiment (36 реальных строк). Vite proxy /api, CORS закрыт.
Не считать предложенный контракт согласованным, пока это не подтверждено командой.

## 4. Матрица обязательных проверок

Заполнять колонку «Доказательство» фактическим путём теста, командой и ожидаемым/фактическим результатом (при необходимости ссылка на результат). Изменять VERIFIED на FAILED при регрессии. Все стартовые статусы намеренно NOT RUN.

| ID | Проверка и ожидаемый результат | Статус | Доказательство |
|---|---|---|---|
| O1 | 50 кг/35 мин → A+B; 2 срочные, 50 кг, 35 мин | VERIFIED | RealAPIChecks/TeamKernelChecks + tests/test_audit.py; 40 passed; controls-results.json |
| O2 | 50 кг/30 мин → A+D; 1 срочная, 40 кг, 25 мин | VERIFIED | RealAPIChecks/TeamKernelChecks + tests/test_audit.py; 40 passed; controls-results.json |
| O3 | 50 кг/9 мин → пустой план с объяснением; нулевые итоги | VERIFIED | RealAPIChecks/TeamKernelChecks + tests/test_audit.py; 40 passed; controls-results.json |
| O4 | Выполнить A при 50/35, снизить время до 30 → A+D; A в истории, 40 кг/25 мин | VERIFIED | RealAPIChecks/TeamKernelChecks + tests/test_audit.py; 40 passed; controls-results.json |
| O5 | После O4 снизить массу до 25 → факт A 30 кг, превышение 5 кг, новых нет | VERIFIED | RealAPIChecks/TeamKernelChecks + tests/test_audit.py; 40 passed; controls-results.json |
| O6 | 45 кг/35 мин: базовый A+D (1 срочная) против C B+C (2 срочные); 50/35 — оба A+B | VERIFIED | RealAPIChecks/TeamKernelChecks + tests/test_audit.py; 40 passed; controls-results.json |
| O7 | Граница 85%, тай-брейк по массе/времени/ID | VERIFIED | RealAPIChecks/TeamKernelChecks + tests/test_audit.py; 40 passed; controls-results.json |
| F1 | 30 кг/20 мин и 45 кг/35 мин: 1:A, 2:B+C; 3 срочные, 75 кг, 50 мин | VERIFIED | RealAPIChecks/TeamKernelChecks + tests/test_audit.py; 40 passed; controls-results.json |
| F2 | Выполнить A, лимит времени M2=25 → M2:C+D, итого 2 срочные, 65 кг, 40 мин | VERIFIED | RealAPIChecks/TeamKernelChecks + tests/test_audit.py; 40 passed; controls-results.json |
| F3 | Проверенный собственный пример проигрыша B перед C | VERIFIED | RealAPIChecks/TeamKernelChecks + tests/test_audit.py; 40 passed; controls-results.json |
| F4 | Две машины: каждый лимит отдельно, нет двойных назначений | VERIFIED | RealAPIChecks/TeamKernelChecks + tests/test_audit.py; 40 passed; controls-results.json |
| V1 | Дубли ID/пустые ID/0–100% валидация | VERIFIED | RealAPIChecks/TeamKernelChecks + tests/test_audit.py; 40 passed; controls-results.json |
| V2 | Неположительные масса/время точек, нечисловые/нефинитные значения, неверные лимиты | VERIFIED | RealAPIChecks/TeamKernelChecks + tests/test_audit.py; 40 passed; controls-results.json |
| V3 | Ошибка ввода → понятное поле, последний корректный результат неизменен | VERIFIED | RealAPIChecks/TeamKernelChecks + tests/test_audit.py; 40 passed; controls-results.json |
| V4 | Причина отложения срочной точки (масса/время/оба) | VERIFIED | RealAPIChecks/TeamKernelChecks + tests/test_audit.py; 40 passed; controls-results.json |
| S1 | После перезапуска сохраняются смена и история | VERIFIED | RealAPIChecks/TeamKernelChecks + tests/test_audit.py; 40 passed; controls-results.json |
| S2 | Завершение точки один раз; дубль/некорректный заезд не меняет фактическую массу/время | VERIFIED | RealAPIChecks/TeamKernelChecks + tests/test_audit.py; 40 passed; controls-results.json |
| S3 | Фактическая история неизменна при изменении входных данных | VERIFIED | RealAPIChecks/TeamKernelChecks + tests/test_audit.py; 40 passed; controls-results.json |
| S4 | API принимает реальные валидные данные, отдаёт реальные расчёты, ошибки корректны | VERIFIED | RealAPIChecks/TeamKernelChecks + tests/test_audit.py; 40 passed; controls-results.json |
| E1 | Независимый эталон перебирает 0/1/2, не импортирует C | VERIFIED | tests/test_experiment.py::test_independent_reference_has_no_core_import |
| E2 | 4 набора по 5–8 точек × 3 состояния = 12; одинаковые входы для A/B/C | VERIFIED | experiment/results.json + results.csv + summary.json + provenance.json; 36 real rows; C12/12, zero errors |
| E3 | 36 строк: сценарий, режим, ожидание/факт, метрики, время | VERIFIED | experiment/results.json + results.csv + summary.json + provenance.json; 36 real rows; C12/12, zero errors |
| E4 | Сводка совпадений с эталоном, нарушений лимитов/дублей, разбор проигрыша | VERIFIED | experiment/results.json + results.csv + summary.json + provenance.json; 36 real rows; C12/12, zero errors |
| E5 | Входы, эталоны, результаты и команда воспроизводимого эксперимента сохранены | VERIFIED | experiment/results.json + results.csv + summary.json + provenance.json; 36 real rows; C12/12, zero errors |
| I1 | Frontend → рабочий API → ядро → SQLite → UI | VERIFIED | Реальный browser/Vite/Uvicorn/kernel/SQLite; E2E_RESULT.json, INTEGRATION.md |
| R1 | README, зависимости, команда запуска, контрольный сценарий | VERIFIED | README.md; tests/smoke_http.py: HTTP 200/404/503 |
| X1 | Дополнительно: counterfactual после F2, +10 мин M2 → возврат 3 срочных | NOT RUN | — |

## 5. Официальный демонстрационный набор (не менять оригинал)

| ID | Наименование | Материал | Заполнение | кг | мин |
|---|---|---|---:|---:|---:|
| A | Корпус 1 | Бумага | 90% | 30 | 15 |
| B | Столовая | Пластик | 95% | 20 | 20 |
| C | Общежитие | Стекло | 88% | 25 | 15 |
| D | Корпус 2 | Бумага | 60% | 10 | 10 |

Одна машина: старт 50 кг/35 мин. Две: M1=30 кг/20 мин, M2=45 кг/35 мин. Источник: Word, раздел GreenTech.

## 6. Интеграция команды (после каждого fetch)

| Дата/время | Ветка или PR | SHA | Файлы/функции | Решение (использовать/отложить/отклонить) и причина | Проверка/конфликт |
|---|---|---|---|---|---|
| 04.12 12:31 | origin/main, origin/feature/backend-qa | db742c3, e27842c | main: README; наша ветка: backend/QA | Новых веток C/React нет | Интеграция BLOCKED отсутствием кода |

Не выдавать факт fetch за интеграцию. Указать точный источник при переносе коммита, версию адаптера, результат тестов.

## 7. Журнал запусков тестов

| Дата/время (Астана) | SHA или рабочая версия | Команда/сценарий | Итог (число passed/failed) | Фактическое доказательство / замечание |
|---|---|---|---|---|
| 04.12 12:32 | e27842c + audit changes | unittest discover + real HTTP smoke + experiment --prepare | 28 passed, 0 failed; smoke passed; 12 refs, 0 C rows | AUDIT.md, tests/test_audit.py; 160 route-pair cases внутри одного теста |

Записывать каждую значимую проверку, в том числе провал, исправление и повторный прогон. Сохранять полный отчёт при необходимости отдельным файлом; не загромождать этот документ всей консолью.

## 8. История решений и действий

| Дата/время | Фаза | Что реально сделано / решение | Причина | Файлы, commit SHA и проверка |
|---|---|---|---|---|
| — | 0 | Шаблон памяти подготовлен | Стартовый журнал | NOT RUN |

## 9. Блокеры и открытые вопросы

| Приоритет | Блокер / вопрос | Что уже попробовано | Следующее действие / владелец | Статус |
|---|---|---|---|---|
| P0 | Согласовать интерфейс ядра и API с №1/№3 | Пока не выполнено | Backend & QA | NOT RUN |

## 10. Следующие 1–3 конкретных шага

1. Передать капитану опубликованный HEAD, README, INTEGRATION.md и experiment/summary.json.
2. При новых изменениях ядра/UI выполнить fetch, сравнение SHA/контрактов, целевую регрессию и повтор эксперимента.
3. Подготовку/отправку официальных материалов капитан выполняет отдельно; не менять конкурсную версию после дедлайна.

## 11. Передача капитану (заполнить к сдаче)

- Ссылка на нашу ветку: https://github.com/ytkablack-hue/Repository-404team/tree/feature/backend-qa (опубликована).
- Промежуточный SHA: 0d227815e6149f31da06e75c927abfadb4851253, API/SQLite/валидация/независимый эталон, 13 тестов + HTTP smoke. Следующая QA-поправка: 14 passed; точный HEAD получить git rev-parse HEAD.
- Финальный конкурсный SHA ещё не назначен. Инструкции запуска: README.md.
- Контрольные прогоны: O1–O7/F1/F2 проверены эталоном/API injection; реальный C не интегрирован.
- Эксперимент: python -m backend.experiment; docs/backend/experiment/{results.json,results.csv,summary.json,provenance.json,controls-results.json}; 36 строк, A4/B10/C12 из12, нарушений/ошибок0.
- Реальная интеграция UI: VERIFIED, командный React → Vite proxy → наш API → real kernel → SQLite, включая restart. E2E_RESULT.json.
- Ограничения: без auth, одна общая локальная смена; экспоненциальное ядро для малых входов; reference ≤10; optional counterfactual/finish-shift не подключены. JSON-отображение float, сравнение целей exact.
- Использованы Python stdlib, FastAPI, Pydantic, Uvicorn, HTTPX, Codex (Ponytail/Documents). Исходно только README. Раскрыть на чекпоинте 01; заготовки журнала в AI_LOG_DRAFT.md.

**Напоминание:** это внутренний рабочий файл. В официальном кабинете каждый участник отдельно фиксирует каждый запрос ИИ (включая уточнения), с задачей, исполнителем, инструментом, запросом, фактическим результатом, решением и проверкой; минимум 5 содержательных записей на команду. Не записывать выдуманные результаты.


## Сессия 04.12.2026, 12:12 Астана — Phase 0
- VERIFIED: clone/fetch, origin/main = db742c36ea0428a66cdeedf7e3b11dda34d05056; работаем feature/backend-qa. Других удалённых веток нет. Только README; AGENTS.md в репозитории/проверенных родительских каталогах не найден.
- Официальный Word прочитан: общие правила, журнал ИИ, защита и весь GreenTech. Противоречий контрольным числам ТЗ нет. Матрица O1–E5 выше соответствует кейсу; X1 дополнительный. Старт 04.12 10:30; несовершеннолетним остановить агентов в 19:00 до 05.12 09:00; финальная версия до 05.12 12:00. Сейчас разрешённое дневное окно.
- Официальная сдача также требует описание до 5 стр., PDF 5–7 слайдов, видео до 3 мин.; капитан сдаёт чекпоинты. Сайт и отправка материалов не выполнялись. Каждый запрос/уточнение отдельно в журнале ИИ; минимум 5 на команду.
- Python alias не работает; найден bundled CPython 3.12.14, Node 26.13.0. FastAPI отсутствует. Git clone/fetch требуют сетевого разрешения; clone и повторный fetch успешны.
- IN PROGRESS: Phase 1, модели/независимый эталон. Основное ядро №1 и frontend №3 отсутствуют: интеграция BLOCKED. Контракт будет предложенным, не согласованным. Не подменять эксперимент C сравнением эталона с собой.
- Память ведётся здесь, исходный Downloads/BACKEND_STATE.md сохранён без изменений.

## Phase 1/2 — реализация, первый запуск
- Добавлены backend/models.py (строгие числовые поля, конечность, уникальность ID/ссылок истории), data/official.json, независимый backend/reference.py (перебор назначений 0/1/2, максимум 10 свободных точек).
- Добавлены backend/planning.py (предложенный адаптер optimizer.solve(dict), проверка назначений, объяснения), backend/storage.py (SQLite JSON + BEGIN IMMEDIATE + версия), backend/api.py (health/shift/reset/complete/plan/experiments/OpenAPI).
- История может меняться только через complete/reset, снимок фиксируется из сохранённого входа; PUT сохраняет историю; последний результат пишется только после успешного расчёта. Нет ядра => 503, неверный ответ ядра => 502.
- Установлены FastAPI 0.115.6/Pydantic 2.10.6/Uvicorn 0.34.0/HTTPX 0.28.1 в ../.venv (окружение вне Git-репозитория). Полный lock будет снят после проверки.
- Запущено ../.venv/Scripts/python.exe -m unittest discover -s tests -v; IN PROGRESS, результат ещё не получен. API тестируется только с явно внедрённым QA reference; это НЕ подтверждение ядра/интеграции.
- Первый sandbox TestClient завис (процесс будет остановлен); повтор вне sandbox завершился: 10 тестов, 5 errors при очистке временной SQLite на Windows. Найдена причина: sqlite3 context manager завершает транзакцию, но не закрывает соединение. Исправлено через contextlib.closing; регрессия далее.
- Повторный fetch после реализации: всё ещё только origin/main=db742c3, ядро/UI отсутствуют. Никакие чужие коммиты не переносились.
- VERIFIED: повтор ../.venv/Scripts/python.exe -m unittest discover -s tests -v вне sandbox: 10 passed, 0 failed, 0.431 s. Sandbox-процесс остановлен Ctrl-C. Все соединения SQLite закрываются явно.
- O1/O2/O3/O7/F1/F2/V4: подтверждены независимым эталоном, НЕ ядром №1. O4/O5/V1/V2/V3/S1/S2/S3/S4: подтверждены API+SQLite с QA solver injection. Реальная интеграция ядра и UI NOT RUN/BLOCKED; E2–E5 результаты не заявлены.
- Полные установленные версии сохранены requirements-lock.txt.

## Phase 4 — подготовка эксперимента и передача
- Добавлены data/experiment_sets.json (4 набора по 5 точек), backend/experiment.py и tests/test_experiment.py. --prepare реально создал 12 входов и 12 независимых эталонов в docs/backend/experiment; 0 строк A/B/C, results.json отсутствует намеренно. Полный запуск требует командный C.
- Собственный пример: exact_sequential_loss/initial, B: M1:C M2:A+B => (3,15,15), независимый оптимум M1:B M2:C+D => (3,16,16), разница 1 кг. Подтверждено тестом, с командным C пока НЕ сравнено.
- Регрессия вне sandbox: 13 passed, 0 failed, 0.470 s. Команда ../.venv/Scripts/python.exe -m unittest discover -s tests -v. Покрыты подготовка 12 сценариев, допустимость A/B и одно-машинные сравнения 45/35 и 50/35.
- README описывает реальный статус, Windows install/run/test, предлагаемый контракт/API, ограничения и демонстрацию ПОСЛЕ интеграции. docs/backend/AI_LOG_DRAFT.md — одна фактическая заготовка для сайта, не отправлена.
- Первый git commit не состоялся: в окружении отсутствует user.name/user.email. Авторство у пользователя запрошено; настройки глобально не менять. Изменения staged, коммита/push пока нет.
- Первый реальный HTTP smoke завершился ConnectTimeout при ожидании старта Uvicorn; обработчик готовности расширен на ConnectTimeout. Результат FAILED до повторного запуска.


## Итог проверки 04.12.2026 12:16 Астана
- VERIFIED: реальный Uvicorn HTTP smoke после исправления ожидания старта: health/docs/OpenAPI 200, нет смены 404, расчёт без ядра 503; процесс остановлен, временная БД удалена. Команда: ../.venv/Scripts/python.exe tests/smoke_http.py.
- Последний fetch: только origin/main=db742c3; optimizer.py и React по-прежнему отсутствуют. main и чужие ветки нами не менялись. HEAD остаётся базовым, поскольку Git author не настроен.
- O1–O7, F1/F2, V1–V4, S1–S4 проверены с независимым QA oracle/API injection (см. tests). Это не подтверждение оптимальности командного C.
- E1 VERIFIED: tests/test_experiment.py проверяет независимость импортов. E2 IN PROGRESS: 12 входов/эталонов подготовлены, реальные A/B/C вместе не запускались. E3/E4/E5, I1 BLOCKED отсутствующим ядром/UI; X1 NOT RUN. F3 подтверждён для B против независимого оптимума, сравнение с C NOT RUN.
- R1: README и команды готовы, реальный Windows startup проверен. Экспериментальные результаты C и отправки в кабинет не выдумывались.
- Следующие шаги: (1) получить от пользователя локальный Git author, создать зелёный commit и push -u origin feature/backend-qa; (2) согласовать proposed-v1 с №1/№3, адаптировать реальное ядро; (3) выполнить 36 строк, регрессию и реальный UI-сценарий, обновить память и опубликовать проверенный SHA.
- Публикация нашей ветки ещё не состоялась; капитану пока передавать только локальную проверенную реализацию и перечисленные ограничения.
- Финальная регрессия после обновления API/документации: 13 passed, 0 failed, 0.536 s; реальный HTTP smoke повторно passed (health/docs/OpenAPI 200, shift 404 до reset, отсутствующее ядро 503). Обе команды завершились успешно.
- Матрица актуализирована с явным scope QA: VERIFIED не означает интеграцию C. Git diff --cached --check пройден; все проектные изменения подготовлены к коммиту в feature/backend-qa, ожидается имя/email автора. Публичная ветка/финальный SHA пока отсутствуют.

## Продолжение — Git author подтверждён пользователем
- Авторство настроено только git config --local в этом репозитории: Zhanbolat Alpysbayev, 346340527+zhantik562-create@users.noreply.github.com. Глобальная конфигурация не менялась.
- Пользователь явно поручил commit/push в feature/backend-qa и продолжение ТЗ. Перед коммитом ветка и diff --cached --check проверены; последний прогон 13 passed + HTTP smoke passed.
- VERIFIED: первый зелёный commit 0d227815e6149f31da06e75c927abfadb4851253 опубликован git push -u origin feature/backend-qa. Upstream теперь origin/feature/backend-qa. PR не создавался. После fetch иных веток по-прежнему нет.
- Продолжена QA-подготовка: в общий набор артефактов добавлены одно-машинные контроли и разбор проигрыша B. Найдена и исправлена ошибка harness: фактический прогон должен фиксировать первый заезд из исходного C, а не эталона. --prepare явно остаётся эталонной подготовкой; полный запуск пересоздаёт входы из C. A/B/C получают отдельные копии одного состояния для защиты сравнения от мутации входа решателем. Новая проверка фиксирует порядок первого заезда заданного solver. Регрессия далее.

- Регрессия QA-поправки: 14 passed, 0 failed, 0.478 s (python -m unittest discover -s tests -v), реальный HTTP smoke passed. --prepare пересоздал 12 входов/12 эталонов и controls-reference.json; 0 вымышленных C-строк.
- После фазы выполнен git fetch --all --prune: origin/main=db742c3, origin/feature/backend-qa=0d22781; иных веток/кода команды нет. Интеграционные блокеры сохраняются. Git author подтверждён, этот блокер снят.


## Подтверждённая публикация QA-версии
- git push origin feature/backend-qa успешно опубликовал f20f53448fb0af426d3ebfc3f21e67aa1fa14057; локальный HEAD и origin/feature/backend-qa совпали, рабочее дерево было чистым.
- Коммиты 0d22781 (backend) и f20f534 (QA-отчёт/исправление harness) созданы с подтверждённым локальным авторством. main не менялся; PR не создавался.
- Этот завершающий коммит обновляет только память публикации; код/результаты проверки остаются версией f20f534. Полный финальный HEAD доступен git rev-parse HEAD.
- Дальнейшая работа по Phase 3 требует ветку или файлы ядра №1 и React №3; они отсутствуют в доступном origin. Доступные независимые действия по backend/QA выполнены, production расчёт и 36 строк C по-прежнему BLOCKED.

## Дополнительный аудит — 04.12.2026 12:25 Астана
- По запросу пользователя выполняется аудит каждого обязательного требования, границ/ошибок и независимого эталона; ядро/React не дублируются. Fetch: origin/main=db742c3, наша=e27842c; иных веток пока нет. Интеграция/36 реальных прогонов ожидают код команды.
- Воспроизведён FAILED decimal-case: два срочных заезда массой 0.1+0.2 при лимите 0.3. Эталон выбирает только B; adapter отклоняет A+B. Причина: binary float sum >0.3. Начато исправление через точную рациональную арифметику десятичного представления входа (stdlib Fraction), без epsilon.
- Проверяются также ошибки solver/SQLite, stale version до расчёта, конкурентный CAS, обе стороны превышения, история и schema границы. Пишется отдельный аудит docs/backend/AUDIT.md с привязкой к каждому обязательному требованию.
- Исправления написаны: Fraction-суммы/сравнения в независимом reference, adapter и QA baseline A; solver получает копию Shift. Агрегатное переполнение диапазона JSON float отклоняется моделью с полем mass/time. Сбой solver =>502, SQLite error =>503, stale version проверяется до вычисления и повторно CAS в транзакции.
- Первый аудит-прогон: 24 теста, 1 error в cleanup нового теста (тест сам оставил SQLite connection открытым); функциональные assertions прошли. Исправлено явное закрытие тестового подключения. Результат пока FAILED до повторного запуска.
- Независимая перекрёстная проверка reference: 160 воспроизводимых случайных смен через другую схему перечисления (сначала допустимые подмножества каждого рейса, затем непересекающиеся пары). Основной C не используется и не реализуется.
- Повтор аудита: 24 passed, 0 failed, 1.724 s; HTTP smoke passed; --prepare =>12 входов/12 эталонов/0 реальных строк C. Дробное точное заполнение исправлено; реальное минимальное превышение .29999999999999993 всё ещё запрещается.
- Независимая route-pair проверка 160 смен (seed=404), CAS двух потоков, rollback отказа INSERT и ошибки JSON serialization прошли. Добавлены отдельные проверки приоритета срочности над большой массой, трёх вариантов причин отложения и снимков fill/time при изменении исходных показаний; далее повтор тестов.
- Регрессия после расширения контроля: 26 passed, 0 failed, 1.431 s; HTTP smoke passed. Повторный fetch: новых веток команды нет.
- Дополнительно найден риск ложного optimal в эксперименте: итоговые JSON float могут округлить разные цели до одинаковых чисел (например 1e16 + 0.1). Добавлено сравнение exact_metrics до округления; отчёт хранит expected_exact/actual_exact. Ошибка solver в отдельном прогоне теперь записывается в строку, не прерывает все остальные прогоны. Отсутствие первого заезда в исходном плане даёт явную ошибку с ID набора. Проверки далее.
- Регрессия точных целей: 27 passed, 0 failed, 1.594 s; --prepare пересоздал 12 входов/эталонов, добавлены exact_metrics. Полных C-результатов нет.
- Создан docs/backend/AUDIT.md: полная матрица обязательных требований кейса, дефекты/исправления, границы, метод независимой сверки и конкретные блокеры. Результаты solver errors отделены от недопустимых возвращённых планов; единица violations явно определена как число прогонов с invalid plan. Добавлен изолированный тест записи ошибки одного режима без потери остальных результатов (временные файлы с меткой unit-test, НЕ реальный эксперимент C).

- Финальный аудит-прогон: 28 passed, 0 failed, 1.695 s; HTTP smoke passed; git diff --check passed. AUDIT.md содержит отдельные разделы по требованиям, границам/ошибкам, эталону и интеграции. Ни ядро, ни React не дублировались.


## Подтверждение публикации дополнительного аудита
- Commit d206b5c649e241d74623fd5155f6b383c4f82db7 опубликован в origin/feature/backend-qa; рабочее дерево после push чистое.
- Последний fetch после публикации: origin/main=db742c3, origin/feature/backend-qa=d206b5c; ветки ядра/React отсутствуют. Интеграция и реальные 36 прогонов остаются BLOCKED внешней зависимостью, не подменены QA fixture.
- Проверенная область: 28 тестов (в том числе 160 cross-check смен в одном тесте), реальный Uvicorn smoke, 12 подготовленных входов/эталонов; полный отчёт AUDIT.md. Основное ядро и UI не дублировались.
- Сохраняется порядок следующей работы: fetch → прочитать новые исходники и SHA/контракты → тонкий адаптер C → O/F и 36 прогонов → разбор violations/errors/exact optimality → UI/SQLite smoke → память/commit/push только нашей ветки.
- Этот docs-only коммит фиксирует фактическую публикацию d206b5c, без изменений проверенного кода. Финальный HEAD определяется git rev-parse HEAD.

## Продолжение интеграции — 04.12.2026 12:55 Астана
- Запрошены fetch, JSON-примеры, проверка подключения optimizer и сценарий Frontend→API→ядро→SQLite, реальные 36 прогонов. Изучены текущие adapter/API/harness; дерево чистое, ветка feature/backend-qa.
- Fetch запущен; сетевой запрос пока не вернул результат. Параллельно готовятся примеры контракта и реальные интеграционные проверки без QA solver в production.
- Найден интеграционный долг: health сейчас не проверяет доступность optimizer.solve; smoke/missing-core тесты предполагают вечное отсутствие ядра и должны учитывать его будущее подключение. Начата доработка readiness + проверки callable и тестов контракта.
- Fetch завершился: origin/main продвинулся на df9e8fcd079e452f65e38443626d3cef0119ebba (04.12 12:37), содержит greenpulse optimizer/API/experiments и React. Изучены исходники, не только commit message.
- Выборочно перенесены БЕЗ правок backend/greenpulse/{__init__,optimizer}.py и исходники/config/lock React. Не перенесены .venv, node_modules, dist, SQLite, готовый benchmark, второй backend/API.
- Несовместимости ядра: ровно две машины; fixed assignments ниже нового лимита дают ValueError; суммы float; нет одиночного алфавитного tie-break. Решение в тонком adapter: только свободные точки, остатки по immutable history, отключённый технический второй slot для single, Fraction-параметры и обратный ID-порядок для tie-break. Исходник ядра остаётся неизменным.
- Чужой experiments.py не используется: уменьшает время обеих машин, фиксирует первый заезд после снижения, B применяет greedy для первой и не учитывает остатки второй. Наш независимый oracle/harness сохраняются; production B будет вызывать реальное ядро по одному рейсу дважды.
- React использует другой REST-контракт; выполняется адаптация API-клиента к одному действующему backend/SQLite. Это интеграция существующего UI, не разработка нового интерфейса.
- VERIFIED: реальный kernel подключён backend/planning.py → backend.greenpulse.optimizer.optimize. Исходник ядра не изменён; adapter передаёт Fraction и только остаточную задачу. Health теперь показывает optimizer_ready.
- Фактически выполнено python -m backend.experiment: 12 входов, 12 независимых эталонов, 36 строк A/B/C; A optimal=4/12, B=10/12, C=12/12; violations=0/errors=0 для каждого. B использует реальное ядро дважды для одиночных рейсов, reference остаётся независимым.
- Регрессия подключения: 32 passed, 0 failed, 1.956 s, включая отдельные TeamKernelChecks на официальных single/fleet контролях и tie-break. UI клиент переведён на /api/shift с version, Vite proxy; optional неподключённые counterfactual/finish-shift действия убраны, не имитируются.
- Добавлены optional actual_mass/actual_time в CompleteRequest для фактических затрат из существующего UI; значения остаются снимками. Далее тесты реального API, сборка и сквозная проверка.
- VERIFIED: 27 JSON-файлов запросов/ответов экспортированы через настоящий FastAPI + реальный kernel + временную SQLite (backend/export_api_examples.py), затем --check подтвердил соответствие. Они не сгенерированы заглушкой. docs/backend/INTEGRATION.md описывает контракт для №1/№3 и пошаговый UI→API→kernel→SQLite сценарий.
- Регрессия с реальным API: 38 passed, 0 failed, 2.298 s; отдельные RealAPIChecks и TeamKernelChecks, 160 random cross-check теперь также сверяют реальный adapter с независимым oracle. Реальный Uvicorn HTTP smoke: optimizer_ready=True, reset 200, официальный single=50 кг.
- npm ci из командного lockfile выполнен (72 пакета); node_modules не отслеживается. Идёт build React. Production-заглушек нет.
- VERIFIED build: npm run build (tsc + Vite) успешен. Начат реальный браузерный сценарий с отдельной docs/backend/e2e.sqlite3; UI показал 75 кг и корректные M1/M2.
- В браузере найдены два интеграционных дефекта UI: React StrictMode вызывает два initial-load и даёт лишний 409 reset; window.prompt не открывает рабочий поток в IAB. Исправления: при конкурирующей первичной инициализации читать уже созданную смену; completion теперь фиксирует показанные массу/время без модальных prompt, назначение фактических чисел через API по-прежнему доступно. Далее повтор UI.
- VERIFIED реальный браузерный сценарий (IAB): 75 кг/3 срочные на старте; complete A через React; M2 time=25 → 65 кг/2 срочные, M2:C+D; M1 mass_limit=25 → UI показывает excess_mass=5, факт A сохранён. Fill=101 → видимый 422 с полем; reload восстановил fill=90 и последний корректный план.
- Analytics в браузере показывает настоящие 12 сценариев с A=4/12, B=10/12, C=12/12, ошибок/нарушений 0. Прямой API, ответ через Vite /api и содержимое SQLite побайтно по JSON совпали, version=4; ожидается проверка перезапуска.
- VERIFIED перезапуск: после остановки Uvicorn и запуска с той же SQLite прямой API, Vite proxy и SQLite по JSON полностью совпадают с состоянием до остановки; version=4, факт A=30/15, итоги65/40, excess_mass=5. Browser reload после рестарта также показал ту же смену. E2E_RESULT.json сохранён.
- Диагностический print при первой сверке упал из-за Unicode-стрелки в cp1251 уже после успешных assertions/сохранения снимка; повторная проверка после рестарта завершилась успешно. Промежуточный снимок удалён, тестовая SQLite игнорируется Git.
- README переписан по фактической интегрированной версии, указан источник df9e8fc и ограничения. В experiment/provenance.json будут фиксироваться source commit и SHA256 файлов для воспроизводимости. Далее финальные build/tests/36 и fetch.
- Финальная регрессия после UI/actual-cost интеграции: 40 passed, 0 failed, 2.866 s; 27 API-примеров --check совпали. npm run build после правок UI снова успешен (tsc + Vite).
- Финальный полный эксперимент повторён: ровно36 уникальных пар сценарий/режим, C=12/12, A=4/12, B=10/12, violations/errors=0 у всех; provenance.json содержит SHA256 ядра/адаптера/harness/reference/входов и метод времени.
- Проверена неизменность kernel-файла относительно git blob df9e8fc (нормализация LF/CRLF); исходная логика не переписывалась. Последний fetch: origin/main=df9e8fc, новых изменений после выбранной версии нет.
- VERIFIED fresh DB повтор после исправления StrictMode: браузер дождался PLANNED, 75 кг/3 срочные без уведомления 409; в новой SQLite ровноversion=1. E2E_RESULT.json дополнен. Backend/Vite тестовые процессы остановлены после проверок.


## Итог интеграции для капитана
- Источник компонентов №1/№3: origin/main=df9e8fc. Ядро взято без изменения, UI адаптирован к единственному Shift API. .venv/node_modules/dist/исходная SQLite не переносились и не публикуются.
- 40 тестов passed (2.866 s), frontend tsc+Vite build passed, 27 JSON-примеров actual API passed, реальный browser E2E и restart passed. Отдельная свежая БД проверила StrictMode init version=1 без ошибочного уведомления.
- 36 обязательных прогонов выполнены реальным kernel: A4/12, B10/12, C12/12; violations/errors=0. Полные входы/эталоны/строки/контроли/provenance сохранены, пример проигрыша B подтверждён C.
- Новых изменений origin/main после df9e8fc по последнему fetch нет. Все изменения готовятся к commit/push исключительно feature/backend-qa. PR и официальная сдача не выполняются.
- Создан backend commit c775addaaef55a5bd05c3290e9672246201833a4: неизменное ядро команды, адаптер, actual-cost API, реальные 36 результатов/provenance и JSON-примеры. Далее отдельный логический commit UI/документации. Dev host ограничен 127.0.0.1; никаких внешних сервисов/платных API не добавлено.
