# GreenTech — планирование рейсов вывоза вторсырья (алгоритмы и математика)

Часть участника №1: расчёт плана рейсов для парка машин по правилам кейса
(сначала максимум срочных точек, затем массы, затем минимум времени; при полной ничьей — список ID,
первый по алфавиту), перепланирование начатого рейса, сравнение режимов A/B/C, минимальное изменение
лимитов для возврата срочной точки, оценка риска Монте-Карло и запасная нейросеть для крупных смен.

**Backend и фронтенду нужны только `core/api.py` и [INTEGRATION.md](INTEGRATION.md)** — формат данных,
примеры запросов и ответов, что показывать на экране, пример FastAPI. Шпаргалка к защите — [DEFENSE.md](DEFENSE.md).

## Установка и запуск

```bash
python -m venv .venv && source .venv/bin/activate      # Python 3.11+
pip install -r requirements.txt                       # ядру нужны только numpy и scipy (+ torch для нейросети)

python tests/run_checks.py                            # контрольные прогоны кейса
python tests/smoke_test.py                            # связка api.py: все прогоны + проверка контракта
python core/plan.py data/shift_fleet.json             # план для любой смены из JSON
uvicorn examples.fastapi_app:app --port 8000          # пример backend (pip install fastapi uvicorn)
```

```python
from core import api
api.plan({"vehicles": [{"id": "V1", "mass_kg": 50, "time_min": 35}],
          "points": [{"id": "A", "fill_pct": 90, "mass_kg": 30, "time_min": 15}]})
```

Все скрипты запускаются из любой папки: общий `paths.py` подключает папки проекта к импорту.

## Файлы

| Файл | За что отвечает | Как запускать |
|---|---|---|
| **core/** — ядро | | |
| `core/api.py` | единая точка входа: `plan`, `compare_modes`, `restore`, `risk`, `validate`, `warmup` (JSON на входе и выходе) | `from core import api` |
| `core/optimizer.py` | точная модель: проверка ввода, оптимизатор парка (перебор с отсечениями), диспетчер смены с перепланированием и превышениями | библиотека |
| `core/modes.py` | режимы A (по порядку ID), B (сначала последняя машина), C (совместно) | библиотека |
| `core/restore.py` | минимальное увеличение лимитов, возвращающее срочную точку в оптимальный план | `python core/restore.py data/shift_breakdown.json` |
| `core/risk.py` | Монте-Карло для одного плана: вероятность уложиться в лимиты | библиотека |
| `core/plan.py` | расчёт плана из файла смены в консоли | `python core/plan.py data/shift_fleet.json [--json]` |
| **experiments/** — эксперимент кейса и эталоны | | |
| `experiments/experiment.py` | режимы A/B/C на 4 сменах × 3 прогона против эталона → `results/report.md` | `python experiments/experiment.py` |
| `experiments/reference.py` | независимый эталон полным перебором (без общего кода с оптимизатором) | `python experiments/reference.py state.json` |
| `experiments/cpsat_ref.py` | эталон для крупных смен: OR-Tools CP-SAT по этапам | библиотека (нужен ortools) |
| **nn/** — нейросеть (запасная модель) | | |
| `nn/nn_planner.py` | сеть-планировщик (трансформер, ходы «точка → машина», запрещённые ходы маскируются), обучение v1 | `python nn/nn_planner.py train` / `test` |
| `nn/fast_ls.py` | быстрая доводка плана перестановками (расчёт по разнице) | библиотека |
| `nn/local_search.py` | простая доводка для малых смен | библиотека |
| `nn/gen_labels.py` | разметка крупных смен CP-SAT для дообучения → `data/train_big.jsonl` | `python nn/gen_labels.py 1000` (~50 мин) |
| `nn/nn_finetune.py` | дообучение v2 на крупных + малых сменах → `models/nn_planner_v2.pt` | `python nn/nn_finetune.py 6` (~17 мин) |
| `nn/nn_compare.py` | сравнение v1 и v2 на малых, старых и новых крупных сменах | `python nn/nn_compare.py` (~25 мин) |
| **research/** — исследования и замеры | | |
| `research/monte_carlo.py` | надёжность всех допустимых планов при неточных времени и массе | `python research/monte_carlo.py` |
| `research/bench_pruning.py` | замер отсечений точной модели (уровни 0/1/2) | `python research/bench_pruning.py 5 2026` |
| `research/bigbench.py` | нейросеть против CP-SAT на 30–200 точках | `python research/bigbench.py 12` (~40 мин) |
| `research/bigshift.py` | генератор крупных смен | библиотека |
| `research/nn_select.py` | первая гипотеза «сеть выбирает точки» (отрицательный результат) | `python research/nn_select.py 8000` |
| `research/nn_collect.py` | «вывозить сегодня или ждать»: правило 85%, порог, RL, точный оптимум | `python research/nn_collect.py` |
| `research/restore_naive_check.py` | почему в restore нужен полный проход, а не двоичный поиск | `python research/restore_naive_check.py` |
| **tests/** — проверки | | |
| `tests/run_checks.py` | контрольные прогоны кейса через диспетчер | `python tests/run_checks.py` |
| `tests/smoke_test.py` | связка через api.py или HTTP + проверка контракта | `python tests/smoke_test.py [--url URL] [--stateful]` |
| `tests/test_optimizer.py` | сверка с перебором, ничьи, разное число машин, ошибки ввода | `python tests/test_optimizer.py` |
| `tests/stress_test.py` | диспетчер против независимого перебора на тысячах случайных смен | `python tests/stress_test.py 4000 1 [--ties]` |
| `tests/mutation_test.py` | проверка самого стресс-теста: 16 внесённых ошибок | `python tests/mutation_test.py` (~10 мин) |
| `tests/prove_restore.py` | доказательство минимальности restore перебором по сетке | `python tests/prove_restore.py --random 400` |
| **прочее** | | |
| `examples/fastapi_app.py` | пример backend: эндпоинты + SQLite с последним корректным планом | `uvicorn examples.fastapi_app:app` |
| `docs/make_examples.py` | пересобирает примеры ответов и INTEGRATION.md из шаблона | `python docs/make_examples.py` |
| `data/*.json` | смены кейса (`shift_base`, `shift_fleet`, `shift_breakdown`), контрольные прогоны, смены эксперимента, параметры неопределённости | — |
| `models/nn_planner.pt`, `models/nn_planner_v2.pt` | веса нейросети v1 и v2 (v2 используется в `api.plan`) | — |
| `results/` | отчёты всех экспериментов (`*.md`) и сырые результаты | — |

## Как переобучить нейросеть

Нужны `torch`, `ortools`, `scikit-learn`; всё считается на процессоре.

```bash
python nn/nn_planner.py train          # 1) базовая v1 на сменах 6–16 точек, точная разметка (~9 мин)
python nn/gen_labels.py 1000           # 2) разметка 1000 крупных смен CP-SAT 2+1+0,5 с со стартом от v1 (~50 мин)
python nn/nn_finetune.py 6             # 3) дообучение v2 (~17 мин); сохраняется лучшая эпоха,
                                       #    при которой малые смены не просели больше чем на 1 п.п.
python nn/nn_compare.py                # 4) до/после: малые, 60 старых и 25 новых крупных смен (~25 мин)
python tests/smoke_test.py             # 5) связка не сломалась
```

`api.plan` подхватывает `models/nn_planner_v2.pt` автоматически. Шаг 2 продолжает с места остановки,
если его прервать. Когда переобучать: поменялся характер смен (размеры, типы машин, доля срочных) —
признак в `nn/nn_compare.py`: доля срочных от верхней границы на ваших сменах заметно ниже 97%.
