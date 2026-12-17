# Інтерактивний музейний експонат

Лабораторна робота 1 з дисципліни «Архітектури мультимедійних та смартсистем». 
Виконала студентка групи КП-61мп Бистрик Марія.

Експонат реагує на присутність, жести й дотики відвідувача, показує 3D-модель предмета, озвучує пояснення та підсвічує деталі у вітрині. Жести розпізнаються на вузлі експоната, а сервер музею відповідає за контент і моніторинг.

## Структура

- [Вимоги](docs/requirements.md)
- [Сценарії атрибутів якості](docs/quality-scenarios.md)
- Архітектурні рішення: [ADR-0001](docs/adr/0001-rozpiznavannia-na-peryferii.md), [ADR-0002](docs/adr/0002-mqtt-ta-https.md), [ADR-0003](docs/adr/0003-lokalnyi-kesh-ta-bufer.md)
- Діаграми: [контекстна](docs/diagrams/context.svg), [компонентна](docs/diagrams/components.svg), [розгортання](docs/diagrams/deployment.svg)

## Як переглянути діаграми

Діаграми лежать у папці `docs/diagrams`. Файли `.svg` — готові картинки, вони відкриваються в браузері або прямо на GitHub. Файли `.mmd` — їхній вихідний код у Mermaid.

Щоб змінити діаграму, відредагуйте `.mmd`, вставте код на [mermaid.live](https://mermaid.live) і збережіть картинку через **Actions → SVG** під тією самою назвою.

## Лабораторна робота 2

- [Конвеєр оброблення медіаданих](docs/pipeline.md) — `pipeline/pipeline.py`, результати в `results/encoding.csv`
- [Адаптивне потокове передавання та QoE](docs/qoe.md) — `stream/`, результати в `results/qoe.csv`
- [ADR-0004](docs/adr/0004-parametry-dostavliannia.md) — параметри конвеєра й доставляння

## Лабораторна робота 3

- [Канал сенсорних даних](docs/telemetry.md) — теми MQTT, схема повідомлення, політика оброблення помилок, перевірка каналу
- [Розгортання edge–cloud](docs/deployment.md) — складники, шаблони, розрив зв'язку, навантаження, масштабованість, мова і стек
- Архітектурні рішення: [ADR-0005](docs/adr/0005-pubsub-ta-buferyzatsiia.md) — шаблони «публікація — підписка» та «буферизація на периферії»; [ADR-0006](docs/adr/0006-mova-shliuzu.md) — мова й стек шлюзу
- Код — `smart/`: емулятор сенсорів експоната (присутність, дотик, освітленість), шлюз із буфером SQLite, підписник, Docker Compose
- Результати — `results/load.csv`, [графік затримки й втрат](results/latency.png)

## ЛР 4. Інтелектуальний модуль і підсумковий архітектурний опис
 
Модель SSD-MobileNet v1 (ONNX Runtime) вбудовано в конвеєр ЛР 2: вона визначає, чи стоїть перед експонатом відвідувач. Виміряно чотири варіанти розміщення (вузол / сервер × float32 / int8) і точність на власній розмітці; обрано float32 на вузлі ([ADR-0007](docs/adr/0007-model-float32-na-vuzli.md)). Опис — [docs/inference.md](docs/inference.md).
 
Підсумковий архітектурний опис ЛР 1–4 — [docs/architecture.md](docs/architecture.md).
 
## Запуск складників
 
Команди виконуються з кореня репозиторію (Git Bash).
 
**Залежності й модель**
 
```bash
python -m venv .venv
source .venv/Scripts/activate
pip install -r ai/requirements.txt
```
 
Модель завантажити й перевірити за SHA-256 командами з [ai/models/README.md](ai/models/README.md), потім створити варіант int8:
 
```bash
python ai/quantize.py
```
 
Відео `data/source.mp4` у репозиторій не додається — його треба покласти вручну.
 
**Конвеєр і модель (ЛР 2, ЛР 4)**
 
```bash
python ai/detect.py                  # перевірка моделі на одному кадрі
python pipeline/pipeline.py          # конвеєр з моделлю → results/people.csv
python ai/bench.py edge float32      # вимірювання: edge|server, float32|int8
python ai/accuracy.py                # точність на results/labels.csv
python ai/summary.py                 # таблиця results/placement.csv
```
 
**Потік HLS / DASH (ЛР 2)**
 
```bash
bash stream/package.sh hls           # або dash
python -m http.server 8000           # http://localhost:8000/stream/player.html
```
 
**Канал телеметрії (ЛР 3)**
 
```bash
docker compose -f smart/docker-compose.yml up -d --build
docker compose -f smart/docker-compose.yml exec -T collector python stats.py
docker compose -f smart/docker-compose.yml down
```
 