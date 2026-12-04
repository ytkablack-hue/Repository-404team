# GreenTech: интеграция алгоритмов (для backend и фронтенда)

Все расчёты — функции из `core/api.py`. Они принимают и возвращают обычный JSON (`dict`), ничего не хранят
и не бросают исключений на плохой ввод: при ошибке ответ `{"ok": false, "errors": [...]}`.

```python
import sys; sys.path.append("/путь/к/репозиторию")
from core import api

api.warmup()                                  # один раз при старте сервиса (загрузка нейросети, ~2–3 с)
r = api.plan(shift)                           # основной расчёт
api.validate(shift)                           # только проверка ввода
api.compare_modes(shift)                      # режимы A, B, C
api.restore(shift, previous_plan=last)        # как вернуть потерянную срочную точку
api.risk(shift, plan)                         # вероятность уложиться в лимиты
```

| Функция | Что делает | Типичное время |
|---|---|---|
| `validate(shift)` | проверяет ввод, ничего не считает | < 1 мс |
| `plan(shift, previous_plan=None)` | план рейсов: точная модель; если свободных точек > 40 или точная не уложилась в 300 мс — нейросеть v2 с бюджетом 1 с | 1–50 мс на сменах кейса; до ~1,3 с на крупных |
| `compare_modes(shift)` | режимы A / B / C на одном состоянии | как `plan` |
| `restore(shift, point_id=None, previous_plan=None)` | минимальное увеличение лимитов одной машины, чтобы срочная точка снова вошла в оптимальный план | 1–100 мс на сменах кейса; только смены до 25 свободных точек |
| `risk(shift, plan=None, ...)` | Монте-Карло: вероятность, что каждая машина и весь парк уложатся в лимиты | 20–50 мс (20 000 сценариев) |
| `warmup()` | загрузить и прогреть нейросеть | 2–3 с один раз |

Зависимости ядра: `numpy`, `scipy`; для нейросети — `torch` (без него крупные смены считаются эвристикой,
поле `model = "heuristic"`). Функции можно вызывать из нескольких потоков: состояние не хранится,
модель нейросети только читается.

---

## 1. Вход: смена (`shift`)

```json
{
  "urgent_threshold_pct": 85,
  "vehicles": [{"id": "V1", "mass_kg": 30, "time_min": 20}, {"id": "V2", "mass_kg": 45, "time_min": 35}],
  "points": [{"id": "A", "fill_pct": 90, "mass_kg": 30, "time_min": 15, "name": "Корпус 1", "material": "Бумага"}],
  "served": {"V1": ["A"]}
}
```

| Поле | Тип | Единицы | Правила | Смысл |
|---|---|---|---|---|
| `urgent_threshold_pct` | число, необязательно | % | 0–100, по умолчанию 85 | точка срочная, если `fill_pct ≥` порога (включительно) |
| `vehicles[]` | список, ≥ 1 | | | машины парка, порядок = номер машины |
| `vehicles[].id` | строка | | уникальная, не пустая | |
| `vehicles[].mass_kg` | число | кг | ≥ 0 | лимит массы на весь рейс |
| `vehicles[].time_min` | число | мин | ≥ 0 | лимит суммарного времени заездов |
| `points[]` | список | | | контейнеры |
| `points[].id` | строка | | уникальная, не пустая | при полной ничьей план выбирается по списку ID, первому по алфавиту (сравнение строк по кодам символов: `P10` < `P2`) |
| `points[].fill_pct` | число | % | 0–100 | заполнение |
| `points[].mass_kg` | число | кг | > 0 | масса партии (берётся только целиком) |
| `points[].time_min` | число | мин | > 0 | время отдельного заезда с возвратом на базу |
| `points[].name`, `material` | строка, необязательно | | | возвращаются как есть в `input` |
| `served` | объект, необязательно | | `{id машины: [id точек]}` | уже выполненные заезды: закреплены за машиной, тратят её лимиты, из плана не исчезают |

Для одной машины допустим старый формат `"limits": {"mass_kg": 50, "time_min": 35}` вместо `vehicles` —
он превращается в машину `V1`. Дробные значения (`12.5`) допустимы и считаются точно.

---

## 2. `plan(shift, previous_plan=None)` — основной расчёт

`previous_plan` — прошлый ответ `plan()` (или любой объект с полем `selected`, или список ID). Если передан,
в ответе появится `lost_urgent` — срочные точки, которые были в прошлом плане и выпали.

### Поля ответа и что показывать на экране

| Поле | Тип | Смысл | Что показывать на экране |
|---|---|---|---|
| `ok` | bool | расчёт выполнен | при `false` — показать `errors`, план не менять |
| `api_version` | строка | версия контракта | не показывать |
| `model` | `"exact"` / `"nn_v2"` / `"heuristic"` | какая модель посчитала | значок: «точный план» / «быстрый план (нейросеть)» / «приближённый план» |
| `model_reason` | строка | почему выбрана модель | подсказка при наведении на значок |
| `optimal_guaranteed` | bool | план доказанно оптимален | если `false` — пометка «план не гарантированно лучший» |
| `calc_ms` | число, мс | время расчёта | мелко внизу (для защиты и отладки) |
| `vehicles[]` | список | план по машинам, в порядке входа | **карточка на каждую машину** (поля ниже) |
| `selected` | [строка] | все точки плана (включая выполненные), по алфавиту | подсветить на карте / в таблице точек |
| `urgent` | целое | срочных точек в плане (по всему парку) | итог: «срочных вывезено: N» |
| `mass_kg` | число, кг | масса всего плана | итог: «вывезено: N кг» |
| `time_min` | число, мин | **сумма** времени заездов всех машин (машины едут параллельно — это не длительность смены) | итог: «время заездов: N мин» |
| `deferred[]` | список | свободные точки, не вошедшие в план | **список «Отложено»**: срочные — сверху и выделены |
| `deferred[].id` | строка | точка | |
| `deferred[].urgent` | bool | срочная ли | красный значок для срочных |
| `deferred[].blocked_by` | `{id машины: [код причины]}` | почему не взята — для каждой машины | можно не показывать, если показываете `explanation` |
| `deferred[].explanation` | строка | то же человеческим языком | текст под точкой: «V1: не хватает остатка по массе; V2: …» |
| `empty` | bool | в плане нет ни одной точки | вместо карточек — сообщение `empty_reason` |
| `empty_reason` | строка / null | почему план пуст | «Нет доступных заездов: …» |
| `input` | объект | вход, как его понял расчёт (одна машина → `vehicles`) | «исходные условия» рядом с результатом (требование кейса) |
| `lost_urgent` | [строка], только с `previous_plan` | срочные, выпавшие после изменения условий | предупреждение «Потеряна срочная точка B» + кнопка «Как вернуть?» → `restore` |

### Карточка машины `vehicles[i]`

| Поле | Тип, единицы | Смысл | На экране |
|---|---|---|---|
| `id` | строка | машина | заголовок карточки |
| `limits` | `{mass_kg, time_min}` кг, мин | текущие лимиты | «лимит 30 кг / 20 мин» |
| `selected` | [строка] | все точки машины: выполненные + новые | список точек рейса |
| `served` | [строка] | уже выполненные заезды | в списке — с галочкой «выполнено», без возможности убрать |
| `added` | [строка] | новые заезды, которые предстоит сделать | в списке — обычные строки |
| `urgent` | целое | срочных у этой машины | значок рядом с заголовком |
| `mass_kg`, `time_min` | кг, мин | загрузка машины по плану | полоски заполнения «30 из 30 кг», «15 из 20 мин» |
| `left` | `{mass_kg, time_min}` | остаток лимитов после всего плана (может быть < 0 при превышении) | «остаток: 0 кг / 5 мин» |
| `remaining_after_served` | `{mass_kg, time_min}` | остаток после уже выполненных заездов — столько доступно новым | показывать, когда есть `served` |
| `overflow` | `{mass_kg, time_min}`, ≥ 0 | на сколько выполненные заезды уже превысили новый лимит | при > 0 — красная плашка «Превышение: 5 кг» |
| `additions_blocked` | bool | лимит превышен → новые заезды этой машине запрещены | карточка в красной рамке, надпись «Новые заезды запрещены» |
| `notes` | [строка] | пояснения к превышению | текст в плашке |

### Коды причин в `deferred[].blocked_by`

| Код | Текст для экрана (`explanation`) |
|---|---|
| `mass` | не хватает остатка по массе (в уже составленный план машины) |
| `time` | не хватает остатка по времени |
| `alone_mass` | тяжелее остатка лимита массы даже без других новых точек |
| `alone_time` | дольше остатка лимита времени даже без других новых точек |
| `limit_exceeded` | лимит машины уже превышен выполненными заездами — новые заезды запрещены |
| `not_selected` | помещается, но приближённая модель её не взяла (только при `model ≠ "exact"`) |

---

## 3. Ошибки ввода (любая функция)

```json
{"ok": false, "api_version": "1.0", "errors": [{"field": "points[4] (A).fill_pct", "message": "заполнение должно быть в диапазоне 0–100%"}]}
```

`field` указывает, что исправить: `points[i] (ID).поле`, `vehicles[i] (ID).поле`, `served.ID_машины`,
`urgent_threshold_pct`, `points`, `vehicles`, `shift`, а также `plan.ID`, `point_id`, `parameters`
у `risk`/`restore`. Проверяется: повтор ID точек и машин, заполнение вне 0–100%, масса и время заезда ≤ 0,
отрицательные лимиты, пустой парк, выполненные заезды с несуществующими точками или машинами,
одна точка выполнена дважды. **На экране:** подсветить поле, показать `message`, оставить на экране
последний корректный план (его хранит backend, см. раздел 6).

---

## 4. Остальные функции

### `compare_modes(shift)`
`modes.A`, `modes.B`, `modes.C` — каждый: `vehicles[] {id, selected, mass_kg, time_min}`, `selected`, `urgent`,
`mass_kg`, `time_min`, `calc_ms`, `loss_vs_C {urgent, mass_kg, time_min}` (сколько режим проиграл режиму C;
`time_min` — лишнее время). У C дополнительно `model`. `best` — лучший режим (при равенстве — C),
`description` — что делает каждый режим. **На экране:** три колонки рядом, проигрыш C — красным.

### `restore(shift, point_id=None, previous_plan=None)`
Для каких точек: `point_id`; иначе потерянные относительно `previous_plan`; иначе все срочные вне плана.
Ответ: `current` (текущий план кратко), `points[]`: `{id, already_in_plan, vehicles[]}`, где для каждой машины:

| Поле | Смысл |
|---|---|
| `time_only` | минимальная добавка только времени: `{add_mass_kg: 0, add_time_min, new_limits, plan, checked_below}` или `null` |
| `time_only_reason` | почему невозможно (если `null`) |
| `mass_only`, `mass_only_reason` | то же только по массе |
| `pareto[]` | все минимальные комбинации `{add_mass_kg, add_time_min, new_limits, plan}`: ни одну добавку нельзя уменьшить, не увеличив другую |
| `checked_below[]` | доказательство: меньшие проверенные значения и план при них (точки там нет) |

Минимум — по каждой машине отдельно; точка должна попасть в **оптимальный** план после полного пересчёта
(а не просто «поместиться»). **На экране:** таблица «машина → +время / +масса / комбинации», по клику —
предпросмотр `plan`; кнопка «применить» отправляет смену с `new_limits` в `plan`.

### `risk(shift, plan=None, scenarios=20000, seed=2026, time_cv=0.15, mass_rel_error=0.10, traffic_common_share=0.0)`
`plan` — ответ `plan()` или `{id машины: [id точек]}`; не задан — считается `plan(shift)`. Модель: время заезда ×
логнормальный множитель (среднее 1, разброс `time_cv`), масса × U(1 ± `mass_rel_error`), выполненные заезды
известны точно. Ответ: `p_all_ok` (вероятность, что весь парк уложится в лимиты), `ci95`,
`vehicles[] {vehicle, p_mass_ok, p_time_ok, p_ok, mass_kg_p95, time_min_p95, limits}`,
`weakest {vehicle, limit: "mass"|"time", p_ok}`, `model` (параметры). **На экране:** «надёжность плана 13%»,
цвет (≥ 90% зелёный, 50–90% жёлтый, < 50% красный), подсказка «слабое место: V1, масса — 50%».

### `validate(shift)`
`{"ok": true, "errors": []}` или ответ-ошибка (раздел 3). Удобно вызывать при каждом изменении формы.

---

## 5. Примеры на данных кейса (реальные ответы `api.py`)

Полные файлы — `docs/examples/*.json` (пересоздаются командой `python docs/make_examples.py`).
Поле `calc_ms` в примерах зафиксировано, остальное — как есть.

### 5.1. Стартовая смена: одна машина, 50 кг / 35 мин
Запрос:

```json
{
  "shift": {
    "urgent_threshold_pct": 85,
    "vehicles": [{"id": "V1", "mass_kg": 50, "time_min": 35}],
    "points": [
      {"id": "A", "name": "Корпус 1", "material": "Бумага", "fill_pct": 90, "mass_kg": 30, "time_min": 15},
      {"id": "B", "name": "Столовая", "material": "Пластик", "fill_pct": 95, "mass_kg": 20, "time_min": 20},
      {"id": "C", "name": "Общежитие", "material": "Стекло", "fill_pct": 88, "mass_kg": 25, "time_min": 15},
      {"id": "D", "name": "Корпус 2", "material": "Бумага", "fill_pct": 60, "mass_kg": 10, "time_min": 10}
    ]
  }
}
```

Ответ:

```json
{
  "ok": true,
  "api_version": "1.0",
  "model": "exact",
  "model_reason": "точная модель: полный перебор с отсечениями, уложилась в 300 мс",
  "optimal_guaranteed": true,
  "calc_ms": 0.4,
  "vehicles": [
    {
      "id": "V1",
      "limits": {"mass_kg": 50, "time_min": 35},
      "selected": ["A", "B"],
      "served": [],
      "added": ["A", "B"],
      "urgent": 2,
      "mass_kg": 50,
      "time_min": 35,
      "left": {"mass_kg": 0, "time_min": 0},
      "remaining_after_served": {"mass_kg": 50, "time_min": 35},
      "overflow": {"mass_kg": 0, "time_min": 0},
      "additions_blocked": false,
      "notes": []
    }
  ],
  "selected": ["A", "B"],
  "urgent": 2,
  "mass_kg": 50,
  "time_min": 35,
  "deferred": [
    {
      "id": "C",
      "urgent": true,
      "blocked_by": {"V1": ["mass", "time"]},
      "explanation": "V1: не хватает остатка по массе, не хватает остатка по времени"
    },
    {
      "id": "D",
      "urgent": false,
      "blocked_by": {"V1": ["mass", "time"]},
      "explanation": "V1: не хватает остатка по массе, не хватает остатка по времени"
    }
  ],
  "empty": false,
  "empty_reason": null,
  "input": {
    "points": [
      {"id": "A", "name": "Корпус 1", "material": "Бумага", "fill_pct": 90, "mass_kg": 30, "time_min": 15},
      {"id": "B", "name": "Столовая", "material": "Пластик", "fill_pct": 95, "mass_kg": 20, "time_min": 20},
      {"id": "C", "name": "Общежитие", "material": "Стекло", "fill_pct": 88, "mass_kg": 25, "time_min": 15},
      {"id": "D", "name": "Корпус 2", "material": "Бумага", "fill_pct": 60, "mass_kg": 10, "time_min": 10}
    ],
    "vehicles": [{"id": "V1", "mass_kg": 50, "time_min": 35}],
    "served": {},
    "urgent_threshold_pct": 85
  }
}
```

### 5.2. Две машины (обязательное испытание)
Запрос:

```json
{
  "shift": {
    "urgent_threshold_pct": 85,
    "vehicles": [{"id": "V1", "mass_kg": 30, "time_min": 20}, {"id": "V2", "mass_kg": 45, "time_min": 35}],
    "points": [
      {"id": "A", "name": "Корпус 1", "material": "Бумага", "fill_pct": 90, "mass_kg": 30, "time_min": 15},
      {"id": "B", "name": "Столовая", "material": "Пластик", "fill_pct": 95, "mass_kg": 20, "time_min": 20},
      {"id": "C", "name": "Общежитие", "material": "Стекло", "fill_pct": 88, "mass_kg": 25, "time_min": 15},
      {"id": "D", "name": "Корпус 2", "material": "Бумага", "fill_pct": 60, "mass_kg": 10, "time_min": 10}
    ]
  }
}
```

Ответ:

```json
{
  "ok": true,
  "api_version": "1.0",
  "model": "exact",
  "model_reason": "точная модель: полный перебор с отсечениями, уложилась в 300 мс",
  "optimal_guaranteed": true,
  "calc_ms": 0.4,
  "vehicles": [
    {
      "id": "V1",
      "limits": {"mass_kg": 30, "time_min": 20},
      "selected": ["A"],
      "served": [],
      "added": ["A"],
      "urgent": 1,
      "mass_kg": 30,
      "time_min": 15,
      "left": {"mass_kg": 0, "time_min": 5},
      "remaining_after_served": {"mass_kg": 30, "time_min": 20},
      "overflow": {"mass_kg": 0, "time_min": 0},
      "additions_blocked": false,
      "notes": []
    },
    {
      "id": "V2",
      "limits": {"mass_kg": 45, "time_min": 35},
      "selected": ["B", "C"],
      "served": [],
      "added": ["B", "C"],
      "urgent": 2,
      "mass_kg": 45,
      "time_min": 35,
      "left": {"mass_kg": 0, "time_min": 0},
      "remaining_after_served": {"mass_kg": 45, "time_min": 35},
      "overflow": {"mass_kg": 0, "time_min": 0},
      "additions_blocked": false,
      "notes": []
    }
  ],
  "selected": ["A", "B", "C"],
  "urgent": 3,
  "mass_kg": 75,
  "time_min": 50,
  "deferred": [
    {
      "id": "D",
      "urgent": false,
      "blocked_by": {"V1": ["mass", "time"], "V2": ["mass", "time"]},
      "explanation": "V1: не хватает остатка по массе, не хватает остатка по времени; V2: не хватает остатка по массе, не хватает остатка по времени"
    }
  ],
  "empty": false,
  "empty_reason": null,
  "input": {
    "points": [
      {"id": "A", "name": "Корпус 1", "material": "Бумага", "fill_pct": 90, "mass_kg": 30, "time_min": 15},
      {"id": "B", "name": "Столовая", "material": "Пластик", "fill_pct": 95, "mass_kg": 20, "time_min": 20},
      {"id": "C", "name": "Общежитие", "material": "Стекло", "fill_pct": 88, "mass_kg": 25, "time_min": 15},
      {"id": "D", "name": "Корпус 2", "material": "Бумага", "fill_pct": 60, "mass_kg": 10, "time_min": 10}
    ],
    "vehicles": [{"id": "V1", "mass_kg": 30, "time_min": 20}, {"id": "V2", "mass_kg": 45, "time_min": 35}],
    "served": {},
    "urgent_threshold_pct": 85
  }
}
```

### 5.3. Поломка после старта: A у V1 выполнен, V2 сокращена до 25 мин
Запрос:

```json
{
  "shift": {
    "urgent_threshold_pct": 85,
    "vehicles": [{"id": "V1", "mass_kg": 30, "time_min": 20}, {"id": "V2", "mass_kg": 45, "time_min": 25}],
    "points": [
      {"id": "A", "name": "Корпус 1", "material": "Бумага", "fill_pct": 90, "mass_kg": 30, "time_min": 15},
      {"id": "B", "name": "Столовая", "material": "Пластик", "fill_pct": 95, "mass_kg": 20, "time_min": 20},
      {"id": "C", "name": "Общежитие", "material": "Стекло", "fill_pct": 88, "mass_kg": 25, "time_min": 15},
      {"id": "D", "name": "Корпус 2", "material": "Бумага", "fill_pct": 60, "mass_kg": 10, "time_min": 10}
    ],
    "served": {"V1": ["A"]}
  },
  "previous_plan": {"selected": ["A", "B", "C"]}
}
```

Ответ:

```json
{
  "ok": true,
  "api_version": "1.0",
  "model": "exact",
  "model_reason": "точная модель: полный перебор с отсечениями, уложилась в 300 мс",
  "optimal_guaranteed": true,
  "calc_ms": 0.4,
  "vehicles": [
    {
      "id": "V1",
      "limits": {"mass_kg": 30, "time_min": 20},
      "selected": ["A"],
      "served": ["A"],
      "added": [],
      "urgent": 1,
      "mass_kg": 30,
      "time_min": 15,
      "left": {"mass_kg": 0, "time_min": 5},
      "remaining_after_served": {"mass_kg": 0, "time_min": 5},
      "overflow": {"mass_kg": 0, "time_min": 0},
      "additions_blocked": false,
      "notes": []
    },
    {
      "id": "V2",
      "limits": {"mass_kg": 45, "time_min": 25},
      "selected": ["C", "D"],
      "served": [],
      "added": ["C", "D"],
      "urgent": 1,
      "mass_kg": 35,
      "time_min": 25,
      "left": {"mass_kg": 10, "time_min": 0},
      "remaining_after_served": {"mass_kg": 45, "time_min": 25},
      "overflow": {"mass_kg": 0, "time_min": 0},
      "additions_blocked": false,
      "notes": []
    }
  ],
  "selected": ["A", "C", "D"],
  "urgent": 2,
  "mass_kg": 65,
  "time_min": 40,
  "deferred": [
    {
      "id": "B",
      "urgent": true,
      "blocked_by": {"V1": ["alone_mass", "alone_time"], "V2": ["mass", "time"]},
      "explanation": "V1: тяжелее остатка лимита массы даже без других новых точек, дольше остатка лимита времени даже без других новых точек; V2: не хватает остатка по массе, не хватает остатка по времени"
    }
  ],
  "empty": false,
  "empty_reason": null,
  "input": {
    "points": [
      {"id": "A", "name": "Корпус 1", "material": "Бумага", "fill_pct": 90, "mass_kg": 30, "time_min": 15},
      {"id": "B", "name": "Столовая", "material": "Пластик", "fill_pct": 95, "mass_kg": 20, "time_min": 20},
      {"id": "C", "name": "Общежитие", "material": "Стекло", "fill_pct": 88, "mass_kg": 25, "time_min": 15},
      {"id": "D", "name": "Корпус 2", "material": "Бумага", "fill_pct": 60, "mass_kg": 10, "time_min": 10}
    ],
    "vehicles": [{"id": "V1", "mass_kg": 30, "time_min": 20}, {"id": "V2", "mass_kg": 45, "time_min": 25}],
    "served": {"V1": ["A"]},
    "urgent_threshold_pct": 85
  },
  "lost_urgent": ["B"]
}
```

### 5.4. Превышение: после поломки лимит V1 снижен до 25 кг
Запрос:

```json
{
  "shift": {
    "urgent_threshold_pct": 85,
    "vehicles": [{"id": "V1", "mass_kg": 25, "time_min": 20}, {"id": "V2", "mass_kg": 45, "time_min": 25}],
    "points": [
      {"id": "A", "name": "Корпус 1", "material": "Бумага", "fill_pct": 90, "mass_kg": 30, "time_min": 15},
      {"id": "B", "name": "Столовая", "material": "Пластик", "fill_pct": 95, "mass_kg": 20, "time_min": 20},
      {"id": "C", "name": "Общежитие", "material": "Стекло", "fill_pct": 88, "mass_kg": 25, "time_min": 15},
      {"id": "D", "name": "Корпус 2", "material": "Бумага", "fill_pct": 60, "mass_kg": 10, "time_min": 10}
    ],
    "served": {"V1": ["A"]}
  }
}
```

Ответ:

```json
{
  "ok": true,
  "api_version": "1.0",
  "model": "exact",
  "model_reason": "точная модель: полный перебор с отсечениями, уложилась в 300 мс",
  "optimal_guaranteed": true,
  "calc_ms": 0.4,
  "vehicles": [
    {
      "id": "V1",
      "limits": {"mass_kg": 25, "time_min": 20},
      "selected": ["A"],
      "served": ["A"],
      "added": [],
      "urgent": 1,
      "mass_kg": 30,
      "time_min": 15,
      "left": {"mass_kg": -5, "time_min": 5},
      "remaining_after_served": {"mass_kg": -5, "time_min": 5},
      "overflow": {"mass_kg": 5, "time_min": 0},
      "additions_blocked": true,
      "notes": ["превышение массы: загружено 30 кг при лимите 25 кг (+5 кг)", "новые заезды запрещены"]
    },
    {
      "id": "V2",
      "limits": {"mass_kg": 45, "time_min": 25},
      "selected": ["C", "D"],
      "served": [],
      "added": ["C", "D"],
      "urgent": 1,
      "mass_kg": 35,
      "time_min": 25,
      "left": {"mass_kg": 10, "time_min": 0},
      "remaining_after_served": {"mass_kg": 45, "time_min": 25},
      "overflow": {"mass_kg": 0, "time_min": 0},
      "additions_blocked": false,
      "notes": []
    }
  ],
  "selected": ["A", "C", "D"],
  "urgent": 2,
  "mass_kg": 65,
  "time_min": 40,
  "deferred": [
    {
      "id": "B",
      "urgent": true,
      "blocked_by": {"V1": ["limit_exceeded"], "V2": ["mass", "time"]},
      "explanation": "V1: лимит машины уже превышен выполненными заездами — новые заезды запрещены; V2: не хватает остатка по массе, не хватает остатка по времени"
    }
  ],
  "empty": false,
  "empty_reason": null,
  "input": {
    "points": [
      {"id": "A", "name": "Корпус 1", "material": "Бумага", "fill_pct": 90, "mass_kg": 30, "time_min": 15},
      {"id": "B", "name": "Столовая", "material": "Пластик", "fill_pct": 95, "mass_kg": 20, "time_min": 20},
      {"id": "C", "name": "Общежитие", "material": "Стекло", "fill_pct": 88, "mass_kg": 25, "time_min": 15},
      {"id": "D", "name": "Корпус 2", "material": "Бумага", "fill_pct": 60, "mass_kg": 10, "time_min": 10}
    ],
    "vehicles": [{"id": "V1", "mass_kg": 25, "time_min": 20}, {"id": "V2", "mass_kg": 45, "time_min": 25}],
    "served": {"V1": ["A"]},
    "urgent_threshold_pct": 85
  }
}
```

### 5.5. Ошибка ввода
Запрос:

```json
{
  "shift": {
    "urgent_threshold_pct": 85,
    "vehicles": [{"id": "V1", "mass_kg": 30, "time_min": 20}, {"id": "V2", "mass_kg": 45, "time_min": -5}],
    "points": [
      {"id": "A", "name": "Корпус 1", "material": "Бумага", "fill_pct": 90, "mass_kg": 30, "time_min": 15},
      {"id": "B", "name": "Столовая", "material": "Пластик", "fill_pct": 95, "mass_kg": 20, "time_min": 20},
      {"id": "C", "name": "Общежитие", "material": "Стекло", "fill_pct": 88, "mass_kg": 25, "time_min": 15},
      {"id": "D", "name": "Корпус 2", "material": "Бумага", "fill_pct": 60, "mass_kg": 10, "time_min": 10},
      {"id": "A", "fill_pct": 120, "mass_kg": 0, "time_min": 10}
    ]
  }
}
```

Ответ:

```json
{
  "ok": false,
  "api_version": "1.0",
  "errors": [
    {"field": "points[4] (A).id", "message": "повтор ID «A»"},
    {"field": "points[4] (A).fill_pct", "message": "заполнение должно быть в диапазоне 0–100%"},
    {"field": "points[4] (A).mass_kg", "message": "масса партии должна быть больше 0"}
  ]
}
```

### 5.6. Режимы A / B / C (одна машина, 45 кг / 35 мин)
Запрос:

```json
{
  "shift": {
    "urgent_threshold_pct": 85,
    "vehicles": [{"id": "V1", "mass_kg": 45, "time_min": 35}],
    "points": [
      {"id": "A", "name": "Корпус 1", "material": "Бумага", "fill_pct": 90, "mass_kg": 30, "time_min": 15},
      {"id": "B", "name": "Столовая", "material": "Пластик", "fill_pct": 95, "mass_kg": 20, "time_min": 20},
      {"id": "C", "name": "Общежитие", "material": "Стекло", "fill_pct": 88, "mass_kg": 25, "time_min": 15},
      {"id": "D", "name": "Корпус 2", "material": "Бумага", "fill_pct": 60, "mass_kg": 10, "time_min": 10}
    ]
  }
}
```

Ответ:

```json
{
  "ok": true,
  "api_version": "1.0",
  "modes": {
    "A": {
      "vehicles": [{"id": "V1", "selected": ["A", "D"], "mass_kg": 40, "time_min": 25}],
      "selected": ["A", "D"],
      "urgent": 1,
      "mass_kg": 40,
      "time_min": 25,
      "calc_ms": 0.3,
      "loss_vs_C": {"urgent": 1, "mass_kg": 5, "time_min": -10}
    },
    "B": {
      "vehicles": [{"id": "V1", "selected": ["B", "C"], "mass_kg": 45, "time_min": 35}],
      "selected": ["B", "C"],
      "urgent": 2,
      "mass_kg": 45,
      "time_min": 35,
      "calc_ms": 0.3,
      "loss_vs_C": {"urgent": 0, "mass_kg": 0, "time_min": 0}
    },
    "C": {
      "vehicles": [{"id": "V1", "selected": ["B", "C"], "mass_kg": 45, "time_min": 35}],
      "selected": ["B", "C"],
      "urgent": 2,
      "mass_kg": 45,
      "time_min": 35,
      "calc_ms": 0.3,
      "model": "exact",
      "loss_vs_C": {"urgent": 0, "mass_kg": 0, "time_min": 0}
    }
  },
  "best": "C",
  "description": {
    "A": "точки по порядку ID, каждая — первой машине, где хватает обоих лимитов",
    "B": "сначала лучший рейс последней машины, затем предыдущей по оставшимся точкам",
    "C": "совместная оптимизация всех машин (как plan)"
  }
}
```

### 5.7. Как вернуть потерянную срочную точку (поломка)
Запрос:

```json
{
  "shift": {
    "urgent_threshold_pct": 85,
    "vehicles": [{"id": "V1", "mass_kg": 30, "time_min": 20}, {"id": "V2", "mass_kg": 45, "time_min": 25}],
    "points": [
      {"id": "A", "name": "Корпус 1", "material": "Бумага", "fill_pct": 90, "mass_kg": 30, "time_min": 15},
      {"id": "B", "name": "Столовая", "material": "Пластик", "fill_pct": 95, "mass_kg": 20, "time_min": 20},
      {"id": "C", "name": "Общежитие", "material": "Стекло", "fill_pct": 88, "mass_kg": 25, "time_min": 15},
      {"id": "D", "name": "Корпус 2", "material": "Бумага", "fill_pct": 60, "mass_kg": 10, "time_min": 10}
    ],
    "served": {"V1": ["A"]}
  },
  "previous_plan": {"selected": ["A", "B", "C"]}
}
```

Ответ:

```json
{
  "ok": true,
  "api_version": "1.0",
  "current": {
    "vehicles": [
      {"id": "V1", "selected": ["A"], "mass_kg": 30, "time_min": 15},
      {"id": "V2", "selected": ["C", "D"], "mass_kg": 35, "time_min": 25}
    ],
    "selected": ["A", "C", "D"],
    "urgent": 2,
    "mass_kg": 65,
    "time_min": 40
  },
  "points": [
    {
      "id": "B",
      "already_in_plan": false,
      "vehicles": [
        {
          "vehicle": "V1",
          "time_only": null,
          "time_only_reason": "невозможно: проверены все 8 точек излома; дальше набор допустимых планов не меняется",
          "mass_only": null,
          "mass_only_reason": "невозможно: проверены все 8 точек излома; дальше набор допустимых планов не меняется",
          "pareto": [
            {
              "add_mass_kg": 20,
              "add_time_min": 15,
              "new_limits": {"mass_kg": 50, "time_min": 35},
              "plan": {
                "vehicles": [
                  {"id": "V1", "selected": ["A", "B"], "mass_kg": 50, "time_min": 35},
                  {"id": "V2", "selected": ["C", "D"], "mass_kg": 35, "time_min": 25}
                ],
                "selected": ["A", "B", "C", "D"],
                "urgent": 3,
                "mass_kg": 85,
                "time_min": 60
              }
            },
            {
              "add_mass_kg": 25,
              "add_time_min": 10,
              "new_limits": {"mass_kg": 55, "time_min": 30},
              "plan": {
                "vehicles": [
                  {"id": "V1", "selected": ["A", "C"], "mass_kg": 55, "time_min": 30},
                  {"id": "V2", "selected": ["B"], "mass_kg": 20, "time_min": 20}
                ],
                "selected": ["A", "B", "C"],
                "urgent": 3,
                "mass_kg": 75,
                "time_min": 50
              }
            }
          ]
        },
        {
          "vehicle": "V2",
          "time_only": {
            "add_mass_kg": 0,
            "add_time_min": 10,
            "new_limits": {"mass_kg": 45, "time_min": 35},
            "plan": {
              "vehicles": [
                {"id": "V1", "selected": ["A"], "mass_kg": 30, "time_min": 15},
                {"id": "V2", "selected": ["B", "C"], "mass_kg": 45, "time_min": 35}
              ],
              "selected": ["A", "B", "C"],
              "urgent": 3,
              "mass_kg": 75,
              "time_min": 50
            },
            "checked_below": [{"add": 0, "selected": ["A", "C", "D"]}, {"add": 5, "selected": ["A", "C", "D"]}]
          },
          "mass_only": null,
          "mass_only_reason": "невозможно: проверены все 2 точек излома; дальше набор допустимых планов не меняется",
          "pareto": [
            {
              "add_mass_kg": 0,
              "add_time_min": 10,
              "new_limits": {"mass_kg": 45, "time_min": 35},
              "plan": {
                "vehicles": [
                  {"id": "V1", "selected": ["A"], "mass_kg": 30, "time_min": 15},
                  {"id": "V2", "selected": ["B", "C"], "mass_kg": 45, "time_min": 35}
                ],
                "selected": ["A", "B", "C"],
                "urgent": 3,
                "mass_kg": 75,
                "time_min": 50
              }
            }
          ]
        }
      ]
    }
  ],
  "calc_ms": 0.4,
  "note": "минимум по каждой машине отдельно; точка должна попасть в ОПТИМАЛЬНЫЙ план после полного пересчёта"
}
```

### 5.8. Риск плана двух машин
Запрос:

```json
{
  "shift": {
    "urgent_threshold_pct": 85,
    "vehicles": [{"id": "V1", "mass_kg": 30, "time_min": 20}, {"id": "V2", "mass_kg": 45, "time_min": 35}],
    "points": [
      {"id": "A", "name": "Корпус 1", "material": "Бумага", "fill_pct": 90, "mass_kg": 30, "time_min": 15},
      {"id": "B", "name": "Столовая", "material": "Пластик", "fill_pct": 95, "mass_kg": 20, "time_min": 20},
      {"id": "C", "name": "Общежитие", "material": "Стекло", "fill_pct": 88, "mass_kg": 25, "time_min": 15},
      {"id": "D", "name": "Корпус 2", "material": "Бумага", "fill_pct": 60, "mass_kg": 10, "time_min": 10}
    ]
  },
  "plan": {"V1": ["A"], "V2": ["B", "C"]}
}
```

Ответ:

```json
{
  "ok": true,
  "api_version": "1.0",
  "plan": {"V1": ["A"], "V2": ["B", "C"]},
  "p_all_ok": 0.13155,
  "ci95": [0.1268655467461186, 0.1362344532538814],
  "vehicles": [
    {
      "vehicle": "V1",
      "p_mass_ok": 0.5031,
      "p_time_ok": 0.97695,
      "p_ok": 0.49105,
      "mass_kg_p95": 32.70000996081856,
      "time_min_p95": 18.961789680040884,
      "limits": {"mass_kg": 30.0, "time_min": 20.0}
    },
    {
      "vehicle": "V2",
      "p_mass_ok": 0.50345,
      "p_time_ok": 0.5205,
      "p_ok": 0.26275,
      "mass_kg_p95": 48.07016108634572,
      "time_min_p95": 41.5309297076388,
      "limits": {"mass_kg": 45.0, "time_min": 35.0}
    }
  ],
  "weakest": {"vehicle": "V1", "limit": "mass", "p_ok": 0.5031},
  "model": {
    "scenarios": 20000,
    "seed": 2026,
    "time_cv": 0.15,
    "mass_rel_error": 0.1,
    "traffic_common_share": 0.0,
    "served_known_exactly": true
  },
  "calc_ms": 0.4
}
```

---

## 6. Backend: FastAPI + SQLite

Готовый пример — `examples/fastapi_app.py` (запуск: `uvicorn examples.fastapi_app:app --port 8000` из корня).
Каждый эндпоинт — несколько строк; тело запроса `{"shift": ..., ...}`, ответ — ровно то, что вернула функция,
статус 200 при `ok: true` и 422 при `ok: false`.

```python
from fastapi import Body, FastAPI
from fastapi.responses import JSONResponse
from core import api

app = FastAPI()
reply = lambda r: JSONResponse(r, status_code=200 if r.get("ok") else 422)

@app.post("/plan")
def plan(body: dict = Body(...)):
    return reply(api.plan(body.get("shift"), body.get("previous_plan")))

@app.post("/compare-modes")
def compare_modes(body: dict = Body(...)):
    return reply(api.compare_modes(body.get("shift")))

@app.post("/restore")
def restore(body: dict = Body(...)):
    return reply(api.restore(body.get("shift"), body.get("point_id"), body.get("previous_plan")))

@app.post("/risk")
def risk(body: dict = Body(...)):
    return reply(api.risk(body.get("shift"), body.get("plan")))

@app.post("/validate")
def validate(body: dict = Body(...)):
    return reply(api.validate(body.get("shift")))
```

**Последний корректный план при ошибочном вводе** (требование кейса): храните план по `shift_id` и
перезаписывайте его только при `ok: true`.

```python
@app.post("/shifts/{shift_id}/plan")
def plan_and_store(shift_id: str, body: dict = Body(...)):
    with db() as c:                                                    # sqlite3.connect(...)
        row = c.execute("select plan from plans where shift_id = ?", (shift_id,)).fetchone()
        last = json.loads(row[0]) if row else None
        r = api.plan(body.get("shift"), previous_plan=last)            # previous_plan → lost_urgent
        if not r["ok"]:                                                # ошибка ввода: ничего не перезаписываем
            return JSONResponse({**r, "last_valid_plan": last}, status_code=422)
        c.execute("insert into plans(shift_id, shift, plan) values (?, ?, ?) "
                  "on conflict(shift_id) do update set shift = excluded.shift, plan = excluded.plan",
                  (shift_id, json.dumps(body["shift"]), json.dumps(r)))
        return r
```

При старте сервиса вызовите `api.warmup()` (в примере — через `lifespan`), иначе первый расчёт крупной смены
будет на 2–5 с дольше.

---

## 7. Проверка связки

```bash
python tests/smoke_test.py                                          # напрямую через api.py
python tests/smoke_test.py --url http://localhost:8000              # через ваш HTTP API
python tests/smoke_test.py --url http://localhost:8000 --stateful   # + /shifts/{id}/plan и last_valid_plan
```

Скрипт прогоняет все контрольные прогоны кейса (одна машина, перепланирование, две машины, поломка,
сравнение режимов), ошибку ввода, `restore`, `risk` и крупную смену (200 точек) и для каждого шага печатает
«вход → ожидалось → получилось», а также проверяет каждый ответ на соответствие этому контракту
(поля, типы, коды причин, отсутствие превышений и двойных назначений). Код возврата 0 — всё прошло.

## 8. Ограничения, о которых стоит знать

- Модель рейса учебная: время заездов складывается, разгрузка одна в конце; порядок объезда не строится.
- `plan` для смен больше 40 свободных точек (или если точная модель не уложилась в 300 мс) отдаёт план
  нейросети: лимиты соблюдены всегда, но оптимальность не гарантирована (`optimal_guaranteed: false`).
- `restore` считается точно и доступен для смен до 25 свободных точек; меняет лимиты одной машины за раз.
- `risk` использует учебные параметры неопределённости; для реальных выводов их нужно оценить по журналу рейсов.
