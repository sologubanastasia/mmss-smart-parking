# Розумна парковка з визначенням вільних місць

Комплексна робота з дисципліни **«Архітектури мультимедійних та смартсистем»**:

| Лабораторна | Тема | Результати |
|---|---|---|
| ЛР1 | Аналіз предметної області та архітектурний опис за ISO/IEC/IEEE 42010:2022 | [requirements.md](docs/requirements.md), [діаграми](#діаграми), ADR-0001–0003, [сценарії якості](docs/quality-scenarios.md) |
| ЛР2 | Конвеєр оброблення та адаптивне потокове передавання | [pipeline.md](docs/pipeline.md), [qoe.md](docs/qoe.md), [ADR-0004](docs/adr/0004-stream-ladder.md), [розділ нижче](#лр2-конвеєр-і-потокове-передавання) |
| ЛР3 | Архітектура смартсистеми: сенсорні дані, розподілене розгортання та шаблони | [telemetry.md](docs/telemetry.md), [deployment.md](docs/deployment.md), [ADR-0005](docs/adr/0005-telemetry-patterns.md), [ADR-0006](docs/adr/0006-gateway-language-stack.md), [розділ нижче](#лр3-сенсорні-дані-та-розгортання-edgecloud) |
| ЛР4 | Інтелектуальне оброблення медіаданих на периферії, захист комплексної роботи | [inference.md](docs/inference.md), [ADR-0007](docs/adr/0007-inference-placement.md), **[architecture.md](docs/architecture.md) — підсумковий архітектурний опис**, [розділ нижче](#лр4-модель-на-периферії) |

Система визначає зайнятість 500 паркомісць за відео й ультразвуковими датчиками, розпізнає номери на в'їзді та виїзді, керує шлагбаумом і табло та показує водіям вільні місця. Ця предметна область зберігається в лабораторних роботах 1–4.

## Модальності та сенсорні канали

- відео 50 камер зон (основний потік 1080p, 15 кадр/с — для запису й аналізу 5 кадр/с за ADR-0007; допоміжний 360p — резервний);
- відео й кадри номерних знаків з 2 камер в'їзду/виїзду;
- числова телеметрія 500 ультразвукових датчиків (опитування 10 Гц);
- текстові результати розпізнавання номерів;
- дискретні події та команди шлагбаума, журнали й метрики.

## Архітектурна ідея

Контур «сприйняття — рішення — дія» замикається на edge-вузлі парковки. Відеоаналітика, об'єднання двох каналів, рішення про доступ, керування шлагбаумом і табло працюють без центрального сервера. Сервер надає API для водіїв і персоналу, довготривале зберігання, політики доступу, звітність і спостережуваність. Відео, телеметрія й команди мають окремі канали, а наскрізна затримка має явний бюджет із власником кожної частки.

## Документація

| Документ | Зміст |
|---|---|
| [docs/requirements.md](docs/requirements.md) | Призначення, межа, класифікація, сторони, реєстр даних і розрахунки, 10 FR, 6 NFR, бюджет затримки, подання та правила відповідності, матриця трасовності, принципи побудови |
| [docs/adr/0001-edge-processing.md](docs/adr/0001-edge-processing.md) | ADR-0001: розміщення обчислень і рішення про доступ на edge-вузлі |
| [docs/adr/0002-data-transport.md](docs/adr/0002-data-transport.md) | ADR-0002: окремі транспорти відео, телеметрії та команд |
| [docs/adr/0003-event-storage.md](docs/adr/0003-event-storage.md) | ADR-0003: подійне зберігання й розділення сховищ |
| [docs/quality-scenarios.md](docs/quality-scenarios.md) | Дерево корисності, QS-01 (швидкодія), QS-02 (доступність), результати спрощеного ATAM |
| [docs/defense-notes.md](docs/defense-notes.md) | Відповіді на контрольні запитання |

## ЛР2: конвеєр і потокове передавання

Потрібні FFmpeg 6+ (з `libx264` і `libsvtav1` або `libaom-av1`), Python 3.10+ і Node.js 18+ (лише для автоматизованого прогону QoE). Медіафайли (`data/`) і сегменти потоку в репозиторій не входять — їх відтворюють командами нижче.

```bash
python -m venv .venv && source .venv/Scripts/activate     # Linux, macOS: .venv/bin/activate
pip install -r pipeline/requirements.txt
python pipeline/pipeline.py      # еталон, 4 варіанти кодування → results/encoding.csv
python pipeline/sweep.py         # додатково: 8 точок і BD-rate → results/encoding_sweep.csv
bash stream/package.sh hls       # драбина 1080p/720p/360p → stream/hls/
bash stream/package.sh dash      # те саме для MPEG-DASH → stream/dash/
cd stream && python -m http.server 8000                    # http://localhost:8000/player.html
```

Показники QoE знімаються вручну в DevTools (Network → Throttling, профілі П1–П3) або тим самим механізмом автоматично: `cd tools/qoe && npm install && node measure_qoe.mjs` (сервер має працювати) → `results/qoe.csv`, `results/qoe_extra.csv`.

| Файл | Зміст |
|---|---|
| [pipeline/pipeline.py](pipeline/pipeline.py) | Декодування (OpenCV) → перетворення й `process()` → еталон без втрат → H.264/AV1 → PSNR, SSIM |
| [pipeline/sweep.py](pipeline/sweep.py) | Криві «бітрейт — якість» і BD-rate AV1 відносно H.264 |
| [stream/package.sh](stream/package.sh), [stream/player.html](stream/player.html) | Драбина якостей і сегменти HLS/DASH; плеєр hls.js/dash.js з обліком QoE |
| [results/](results) | `encoding.csv`, `encoding_sweep.csv`, `qoe.csv`, `qoe_extra.csv` |
| [docs/pipeline.md](docs/pipeline.md), [docs/qoe.md](docs/qoe.md) | Звіти занять 1 і 2 |
| [docs/adr/0004-stream-ladder.md](docs/adr/0004-stream-ladder.md) | Рішення щодо кодека, драбини, сегмента й початкового рівня |

## ЛР3: сенсорні дані та розгортання edge–cloud

Потрібні Docker Desktop (або Docker Engine з `docker compose` v2) і Python 3.10+ з `paho-mqtt==2.1.0` і `matplotlib`. Бази SQLite лежать у `data/` і томах Docker, у репозиторій не входять. У Windows команди виконуються в Git Bash.

```bash
source .venv/Scripts/activate && pip install paho-mqtt==2.1.0 matplotlib   # Linux, macOS: .venv/bin/activate
export COMPOSE_FILE=smart/docker-compose.yml

# Заняття 1: лише брокер з портом 127.0.0.1:1883 (роль брокера заняття 1), складники — на хості
docker compose up -d cloud-broker
python smart/collector.py                                                   # термінал 2
DROP=0.03 DUP=0.02 LATE=0.03 BAD=0.02 HZ=20 DURATION=30 python smart/sensors.py
python smart/stats.py

# Заняття 2: периферійний і серверний складники (підписника на хості спершу зупинити)
docker compose down && docker compose up -d --build
docker compose exec -T collector python stats.py
bash smart/loadtest.sh && THETA=550 python smart/plot.py                   # 9 ступенів → results/load.csv, latency.png
bash smart/bottleneck.sh                                                    # додатково: смуга чи процесор → results/bottleneck.csv
bash smart/bridgetest.sh                                                    # додатково: міст Mosquitto під час розриву → results/bridge.txt
```

| Файл | Зміст |
|---|---|
| [smart/sensors.py](smart/sensors.py) | Емулятор трьох ультразвукових датчиків зони A (D-05), внесення збоїв `DROP`, `DUP`, `LATE`, `BAD` |
| [smart/collector.py](smart/collector.py), [smart/stats.py](smart/stats.py) | Sensor Ingest: перевірка схеми, `readings`/`anomalies`/`rejected`; підсумок λ, ε, Lд |
| [smart/gateway.py](smart/gateway.py) | Sync Agent + Local Event Buffer: буфер SQLite, QoS 1, видалення після PUBACK |
| [smart/docker-compose.yml](smart/docker-compose.yml), [smart/Dockerfile](smart/Dockerfile), [smart/broker/mosquitto.conf](smart/broker/mosquitto.conf) | Мережі `edge` і `cloud`, ліміти периферії, томи |
| [smart/loadtest.sh](smart/loadtest.sh), [smart/plot.py](smart/plot.py) | Навантажувальне випробування і графік |
| [smart/bottleneck.sh](smart/bottleneck.sh), [smart/bridgetest.sh](smart/bridgetest.sh), [smart/docker-compose.bridge.yml](smart/docker-compose.bridge.yml) | Додаткові експерименти: вузьке місце шлюзу, міст Mosquitto |
| [docs/telemetry.md](docs/telemetry.md), [docs/deployment.md](docs/deployment.md) | Звіти занять 1 і 2 |
| [docs/adr/0005-telemetry-patterns.md](docs/adr/0005-telemetry-patterns.md), [docs/adr/0006-gateway-language-stack.md](docs/adr/0006-gateway-language-stack.md) | Рішення щодо шаблонів і щодо мови та стека шлюзу |

## ЛР4: модель на периферії

Потрібні Python 3.12+ (цього вимагає `numpy==2.5.5`; вимірювання виконано на 3.13.7), FFmpeg і `data/source.mp4` (ЛР2). Модель `.onnx` у репозиторій не входить: адресу, ліцензію й SHA-256 наведено в [ai/models/README.md](ai/models/README.md).

```bash
source .venv/Scripts/activate                              # Linux, macOS: .venv/bin/activate
pip install -r ai/requirements.txt                         # onnxruntime, onnx, opencv-python, numpy, psutil
curl -L -o ai/models/ssd_mobilenet_v1_12.onnx https://github.com/onnx/models/raw/main/validated/vision/object_detection_segmentation/ssd-mobilenetv1/model/ssd_mobilenet_v1_12.onnx
python ai/detect.py                                        # перевірка моделі: входи, виходи, зайняті місця в 10 кадрах
python ai/quantize.py                                      # float32 → int8 (10,2 МБ)
python pipeline/pipeline.py                                # модель у process() → data/reference.mkv, results/people.csv

# Вимірювання: вузол — 1 потік, канал 1 Мбіт/с і 50 мс; 3 прогони з чергуванням, процесор вільний
export EDGE_THREADS=1 UPLINK_KBPS=1000 RTT_MS=50
for run in 1 2 3; do for m in float32 int8; do for p in edge server; do python ai/bench.py $p $m; done; done; done

python ai/accuracy.py                                      # 1-й запуск: кадри data/eval/ і шаблон results/labels.csv; після розмітки — accuracy.csv
python ai/summary.py                                       # зведення й домінування → results/placement.csv
python ai/quantize_study.py                                # додатково: налаштування int8 → results/quantization.csv
python ai/frame_size.py                                    # додатково: менший кадр і C* → results/frame_size.csv
```

- `bench.py` **додає** рядок до `results/inference.csv`. Для нового набору вимірювань видаліть файл, інакше `summary.py` змішає прогони.
- `pipeline.py` перезаписує `results/encoding.csv`. Числа ЛР2 відновлює `git checkout results/encoding.csv`.

| Файл | Зміст |
|---|---|
| [ai/detect.py](ai/detect.py) | Модель: підготовка двох фрагментів, виведення, зіставлення авто з місцями P01–P06 |
| [ai/quantize.py](ai/quantize.py), [ai/quantize_study.py](ai/quantize_study.py) | Квантування int8 і дослід із його налаштуваннями |
| [ai/bench.py](ai/bench.py) | Латентність, пам'ять, процесор для edge і server |
| [ai/accuracy.py](ai/accuracy.py), [ai/summary.py](ai/summary.py), [ai/frame_size.py](ai/frame_size.py) | Точність на розмічених кадрах, домінування, менший кадр |
| [docs/inference.md](docs/inference.md), [docs/adr/0007-inference-placement.md](docs/adr/0007-inference-placement.md) | Звіт і рішення щодо розміщення |
| [docs/architecture.md](docs/architecture.md) | **Підсумковий архітектурний опис**: подання, рішення, показники якості, компроміси, напрями, сценарій демонстрації |

## Діаграми

| Подання | Точка зору | Джерело | Зображення |
|---|---|---|---|
| Контекстне | Межа системи (рівень 1 C4) | [context.mmd](docs/diagrams/context.mmd) | [context.svg](docs/diagrams/context.svg) |
| Компонентне | Функційна декомпозиція | [components.mmd](docs/diagrams/components.mmd) | [components.svg](docs/diagrams/components.svg) |
| Розгортання | Вузли, мережі, відмови | [deployment.mmd](docs/diagrams/deployment.mmd) | [deployment.svg](docs/diagrams/deployment.svg) |

Як переглянути:
- SVG відкриваються в браузері або прямо на GitHub;
- `.mmd` — у VS Code з розширенням Markdown Mermaid (`bierner.markdown-mermaid`) або на [mermaid.live](https://mermaid.live/).

Діаграми використовують розкладку ELK (`layout: elk`), яку підтримують mermaid-cli 11 і mermaid.live.

## Генерація SVG

Єдиним джерелом діаграм є файли `.mmd`; SVG генеруються з них і вручну не редагуються. Потрібен Node.js 18+:

```bash
cd docs/diagrams
for f in context components deployment; do
  npx -y @mermaid-js/mermaid-cli@11.4.2 -b white -i $f.mmd -o $f.svg
done
```

SVG компонентного подання й розгортання версії 1.2 згенеровано локально: mermaid із встановленого VS Code (розширення `mermaid-markdown-features`, ELK) у Chrome. Так нічого не довелося завантажувати; джерела `.mmd` і правила ті самі, а команда вище дає рівнозначний результат.

Якщо `mermaid-cli` не може завантажити Chromium, передайте шлях до встановленого браузера через файл налаштувань Puppeteer (`-p puppeteer.json` з полем `executablePath`) або збережіть SVG на mermaid.live під тими самими назвами.

## Перевірка узгодженості

```bash
python tools/validate_project.py
```

Скрипт перевіряє:
- комплектність файлів, кількість FR і NFR та їхні критерії;
- шкалу критичності в реєстрі даних і суму бюджету затримки з власниками часток;
- присутність кожної канонічної назви в `.mmd` і згенерованих `.svg` (правила відповідності R1–R5);
- згадування кожної NFR в ADR, повноту сценаріїв якості та кількість комітів;
- контрольні списки ЛР2, ЛР3 і ЛР4 (файли, стовпці CSV, розділи звітів, відсутність медіа й моделей у Git).

## Склад репозиторію

```text
mmss-lab/
├── README.md
├── docs/
│   ├── requirements.md
│   ├── quality-scenarios.md
│   ├── defense-notes.md
│   ├── adr/
│   │   ├── 0001-edge-processing.md
│   │   ├── 0002-data-transport.md
│   │   └── 0003-event-storage.md
│   ├── pipeline.md                  # ЛР2, заняття 1
│   ├── qoe.md                       # ЛР2, заняття 2
│   ├── adr/0004-stream-ladder.md    # ЛР2
│   ├── telemetry.md                 # ЛР3, заняття 1
│   ├── deployment.md                # ЛР3, заняття 2
│   ├── adr/0005-telemetry-patterns.md, adr/0006-gateway-language-stack.md   # ЛР3
│   ├── inference.md, adr/0007-inference-placement.md   # ЛР4, заняття 1
│   ├── architecture.md              # ЛР4: підсумковий архітектурний опис
│   └── diagrams/
│       ├── context.mmd      context.svg
│       ├── components.mmd   components.svg
│       └── deployment.mmd   deployment.svg
├── pipeline/                        # ЛР2: pipeline.py, sweep.py, requirements.txt
├── stream/                          # ЛР2: package.sh, player.html, vendor/, маніфести hls/ і dash/
├── smart/                           # ЛР3: sensors.py, collector.py, stats.py, gateway.py, Dockerfile,
│                                    #      docker-compose.yml, broker/, loadtest.sh, plot.py, додаткові сценарії
├── ai/                              # ЛР4: detect.py, quantize.py, bench.py, accuracy.py, summary.py, додаткові досліди, models/README.md
├── results/                         # ЛР2: encoding*.csv, qoe*.csv; ЛР3: load.csv, latency.png, bottleneck.csv, bridge.txt;
│                                    # ЛР4: inference.csv, labels.csv, accuracy*.csv, placement.csv, people.csv, quantization.csv, frame_size.csv
└── tools/
    ├── validate_project.py
    └── qoe/                         # ЛР2: автоматизований прогін QoE (Puppeteer)
```

## Історія версій опису

Архітектурний опис ведеться як елемент конфігурації: подані базові версії ЛР1 позначено тегами, далі версії розрізняються за комітами.

| Версія | Дата | Тег | Зміни |
|---|---|---|---|
| 1.0 | 2026-10-10 | `lab1-v1.0` | Версія, подана в Google Classroom |
| 1.1 | 2026-11-15 | `lab1-v1.1` | Самоперевірка за лекціями 1–4 (див. нижче) |
| 1.2 | 2026-12-03 | — | Складники ЛР2–ЛР4 у поданнях, перевірка рішень вимірюваннями, ADR-0007, QS-03, [architecture.md](docs/architecture.md) |

Що змінилося у версії 1.1:
- **Рішення про доступ.** Перевірка сценарієм QS-02 показала, що без сервера автоматичний в'їзд неможливий, тому рішення про доступ перенесено на edge-вузол (Edge Access Control, ADR-0001 ред. 2).
- **Синхронізація каналів.** NFR-04 узгоджено з частотою датчиків: опитування 10 Гц, публікація подій за зміною, бюджет розходження міток.
- **Бюджет затримки.** Отримав власників часток і запас 650 мс.
- **Діаграми.** SVG тепер генеруються mermaid-cli з `.mmd`, а резервний рендерер вилучено. Подання узгоджено між собою за правилами R1–R5.
- **Числа в ADR.** Додано пропускну здатність WAN, оцінку навантаження edge-вузла, таблиці критеріїв і окремий Control Broker.
- **Вимоги.** До реєстру даних додано правовий режим і службові витрати телеметрії; до вимог — пріоритезацію, NFR безпеки, принципи побудови й покриття трасовності.
