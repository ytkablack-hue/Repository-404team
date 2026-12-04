> Исторический контракт backend-qa. Актуальная командная интеграция: [TEAM_INTEGRATION.md](../team/TEAM_INTEGRATION.md).

# EcoDispatch / GREENPULSE — интеграционный контракт

## Участник №1: реальное ядро

Источник: origin/main `df9e8fcd079e452f65e38443626d3cef0119ebba`,
`backend/greenpulse/optimizer.py`, перенесён без изменения.
Не перенесены второй backend, его SQLite/окружение, готовый benchmark и ошибочный experiments harness.

Фактическая сигнатура: `optimize(points: Iterable[Point], vehicles: Iterable[Vehicle], *, fixed_assignments=None) -> Plan`.
Тонкий адаптер — `backend.planning.team_solver(Shift) -> {truck_id: [новые point_id]}`.
Примеры его JSON входа/выхода: `api-examples/optimizer.request.json`, `optimizer.response.json`.

| Shift API | Класс ядра |
|---|---|
| point.fill | Point.fill_percent |
| point.mass, point.time | Point.mass_kg, Point.trip_minutes; передаются Fraction |
| truck.id | Vehicle.id |
| mass_limit минус завершённые массы | Vehicle.max_mass_kg |
| time_limit минус завершённые времена | Vehicle.max_minutes |
| превышение факта | Vehicle.available=False, остатки 0 |

В ядро идут только свободные точки. История, фактические расходы и превышения остаются в API/SQLite.
Для одной машины добавляется отключённый технический slot (он не попадает в ответ).
Обратный порядок ID на входе реализует одиночный алфавитный tie-break среди равных решений,
списки результата сортируются. Ядро не изменено и не заменено эталоном.

## Участник №3: JSON и ошибки

Единственный сервер: `backend.api:create_app --factory`. Vite proxy `/api` → `127.0.0.1:8000`.
Клиент `frontend/src/api.ts` переводит исходные поля UI в Shift API и обратно.
Не запускайте одновременно исходный greenpulse.api: у него другая БД и другой контракт.

Примеры в `api-examples/` получены настоящими запросами FastAPI с реальным ядром,
во временной SQLite; `index.json` содержит HTTP method/path/status. Заглушки не используются.
Последовательность файлов 01–12 — один воспроизводимый сценарий с растущей version.
При повторении на другой БД подставляйте текущую version из ответа, а не номер из примера.

| Пример | Назначение |
|---|---|
| 00-health.response.json | Процесс жив; optimizer_ready подтверждает импорт callable ядра |
| 01-reset-single.request/response.json | Явный reset и A+B=50 кг/35 мин |
| 02-get-shift.response.json | Сохранённые `{shift, plan}` |
| 03-plan-fleet.request/response.json | Чистый расчёт A; B+C, без записи |
| 04-complete-A.request/response.json | Фактические затраты, снимок и новая version |
| 05-replan-time-30.request/response.json | PUT полного Shift: A сохранена, новый D |
| 06-mass-below-actual.request/response.json | 5 кг превышения, новых заездов нет |
| 07-invalid-fill.request/response.json | 422 с loc/msg/type, сохранённый ответ неизменен |
| 08-already-completed.request/response.json | 409 при повторном завершении |
| 09-stale-version.request/response.json | 409, перечитать GET /api/shift |
| 10–12 | Fleet reset, факт A, поломка M2=25 → C+D, всего 65 кг/40 мин |
| 13–14 | Read-only recovery +10мин и отдельный PUT применения с version; прогноз75/50/3urgent |

CompleteRequest: обязательны version/point_id/truck_id, optional actual_mass/actual_time
положительные конечные числа. Без них фиксируются значения назначенной точки.
После ошибки сохраняйте последний успешный план; покажите detail пользователю.
При 409 не повторяйте автоматически старый PUT поверх новой версии.
Историю нельзя менять через PUT. Reset явно удаляет историю и увеличивает version.
500 не считается успешной записью; 502 означает ошибку ядра/его ответа, 503 — недоступность ядра/SQLite.

## Сценарий сквозного тестирования

Используйте отдельную тестовую SQLite и свободные порты; не сбрасывайте рабочую смену.

```powershell
$env:ECODISPATCH_DB = 'e2e.sqlite3'
..\.venv\Scripts\python.exe -m uvicorn backend.api:create_app --factory --host 127.0.0.1 --port 8000
# Второй терминал: cd frontend; npm ci; npm run dev
```

1. Открыть React на localhost:5173. Network должен показывать `/api/shift` через proxy;
   при пустой БД клиент создаёт официальный fleet один раз. На Dashboard: 3 срочные, 75 кг,
   M1:A=30/15, M2:B+C=45/35. Reload должен восстановить тот же сохранённый план.
2. Simulation → complete A/M1 (фиксируются показанные 30/15). В БД и ответе появляется единственный
   completed snapshot; UI показывает DONE. Повторный HTTP complete с актуальной version →409.
3. У M2 задать Time=25, Apply limits. Сеть: PUT `/api/shift` с актуальной version.
   Факт A остаётся; M2:C+D=35/25, всего 2 срочные, 65 кг/40 мин.
4. У M1 задать Capacity=25. Показать excess_mass=5; M1 без новых точек, история A неизменна.
5. Изменить fill на 101 и сохранить: 422 и причина с полем. GET shift/план/SQLite не меняются.
   Восстановить поле, обновить страницу, убедиться в корректном сохранённом результате.
6. Перезапустить сервер с той же SQLite, обновить UI: история, версия, лимиты и последний план
   совпадают. В SQLite `SELECT version,payload FROM shift WHERE id=1` соответствует GET.
7. Analytics показывает сохранённые реальные 36 строк; summary A=4/12, B=10/12, C=12/12
   для текущих входов, ошибок/нарушений 0. Это результаты эксперимента, не живые городские данные.
8. Отдельный single reset проверить примерами 01–09; полный автоматический набор — unittest.

History показывает реальные снимки завершений; временные метки не выдумываются.
Counterfactual теперь реализован отдельно в backend/recovery.py и RecoveryPanel;
старую экспериментальную функцию ядра не вызываем. Кнопка завершения всей смены не подключена.
Режим выбирается глобальным select с подтверждением reset; точки редактируются в отдельном draft.
API/входная модель ограничены8 свободными точками (история не входит); подробности FINAL_VERIFICATION.md.
Вся часть работает через один backend. Визуальный тест отдельно подтверждает UI,
TestClient сам по себе не доказывает браузерную интеграцию.

## Воспроизведение JSON и эксперимента

```powershell
..\.venv\Scripts\python.exe -m backend.export_api_examples
..\.venv\Scripts\python.exe -m backend.export_api_examples --check
..\.venv\Scripts\python.exe -m backend.experiment
..\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Полный эксперимент использует настоящее ядро для C и двух одиночных оптимизаций B;
A — требуемый обход ID. Эталон независим и не импортирует ядро.
`experiment/provenance.json` фиксирует время запуска, метод измерения и SHA256 ядра/адаптера/входов.
--prepare нужен только для отдельной подготовки и не подтверждает реальные 36 результатов.


## Точный прогноз восстановления

POST /api/recovery принимает {version}, возвращает current_urgent, deferred_urgent и
recommendations.time_limit / recommendations.mass_limit. Каждый элемент: truck_id, dimension,
increase, increase_exact, new_limit, unit, plan. Все остальные ограничения и completed фиксированы.
Перебор допустимых распределений определяет минимальную границу одного ограничения для хотя бы
одной дополнительной срочной точки; реальное ядро C строит лексикографически лучший прогноз.
Ни preview, ни выбор/отмена в UI не меняют version/SQLite. Применение — обычный PUT с исходной
version и изменением только выбранного лимита, после отдельного подтверждения.

F2: A выполнено, M2=25 → единственный временной вариант M2+10=35, прогноз75кг/50мин/3urgent.
Для пробки single: после A повысить время B20→30 → отдельно +10мин (A+B50/45) и +5кг (A+C55/30).
Эти варианты не ранжируются общим баллом. Если требуется менять сразу два ограничения, одинарных
вариантов нет — это ожидаемый ответ. Результаты UI и clean-start: FINAL_UI_CHECKS.json, CLEAN_ENVIRONMENT.json.
