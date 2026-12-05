# GreenPulse — фактическое развёртывание Render Free,05.12.2026

Постоянный HTTPS адрес: https://greenpulse-404team.onrender.com/
Работает на Render независимо от ноутбука. ПланFree/$0,512MiB,Frankfurt,Docker.
Развёрнутый код:4cb8a694fe209d6b84cba955c91c3a54adbbeb1c (feature/team-integration).
Service:srv-dc9qgf3rjlhs73ft6n70;успешныйdeploy:dep-dc9qjauk1f9s73fqfuog.
Исходные main/COIN/backend-qa не изменялись;merge/force push не выполнялись.

## Фактически проверено

- Docker-сборка на Render завершилась;CPU PyTorch2.15.0+cpu установлен,weights загружены,healthNNavailabletrue.
- 71/71 backend-тест локально после добавления read-only /api/runtime.
- 33/33 реальных HTTPS smoke после последнего деплоя:4demo,100NN,9controls,completeA,recovery+10,
  risk,invalidinput,SQLite сохранение,world/routes/start/pause. Основная смена не менялась.
- Все solver exact/heuristic/nn/auto вызваны через реальный облачный API и вернули соответствующую модель.
- В браузере наonrender:9/9,две машины,completeA,поломка65кг,preview/confirm+10→3urgent75кг,
  город/3Dмодели,движение обеих машин,V1stop/waiting/resume,пауза обеих машин. JavaScripterrors0.
- Нейросеть сохранена:3NN100прогона6179.3/7160.5/6789.1мс,56urgent479кг,безOOM.
  Это приближённый расчёт,оптимальность не гарантируется. Результат зависит и от доступного бюджета CPU.
- После этих3прогонов peakcontainer218042368bytes≈207.94MiB из536870912bytes=512MiB;
  peakRSSпроцесса295723008bytes≈282.02MiB. ФинальныйснимокпоследальнейшегоHTTP/UI — RENDER_MEMORY_CHECK.json.

Доказательства:RENDER_HTTP_CHECK.json,RENDER_MEMORY_CHECK.json,RENDER_SOLVER_CHECK.json.
Временная Cloudflare ссылка также проверена:PUBLIC_TUNNEL_CHECK.json;она не заменяет Render и зависит от ноутбука.

## Ограничения бесплатного показа

Free засыпает без активности:первое открытие после простоя может занять около минуты или дольше.
SQLite временная:смены могут сбрасываться при рестарте/новомдеплое;официальные demo загружаются кнопками.
Одна общая рабочая и одна demo-смена без авторизации. Планирование до200free/8машин,interactive compare/restore8.
3Dучебная:время задаётся отдельными заездами из официального кейса. NN/heuristic безгарантииоптимума.
Оставленоdemo2/auto;движение на паузе,его можно запустить в «Маршруты».
Платные тарифы/диски/сервисы не подключались. Отдельно физическое выключение ноутбука не выполнялось;
независимость обеспечена реально запущенным контейнером Render,а не проксированием localhost.
