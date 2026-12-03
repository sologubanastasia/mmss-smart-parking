"""Перевірка комплектності та узгодженості репозиторію ЛР1 без зовнішніх залежностей.

Запуск: python tools/validate_project.py [--skip-git]
"""

from pathlib import Path
import re
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
DIAGRAMS = DOCS / "diagrams"
VIEWS = ("context", "components", "deployment")
errors: list[str] = []


def check(condition: bool, message: str) -> None:
    if not condition:
        errors.append(message)


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def section(text: str, heading: str) -> str:
    """Текст від заголовка до наступного заголовка будь-якого рівня."""
    start = text.find(heading)
    if start < 0:
        return ""
    rest = text[start + len(heading):]
    match = re.search(r"^#+ ", rest, re.MULTILINE)
    return rest[: match.start()] if match else rest


def table_rows(text: str) -> list[list[str]]:
    rows = []
    for line in text.splitlines():
        if line.startswith("|") and not re.match(r"^\|[\s:|-]+\|$", line):
            rows.append([cell.strip() for cell in line.strip().strip("|").split("|")])
    return rows[1:]  # без рядка заголовків


def validate_required_files() -> None:
    required = [
        "README.md",
        "docs/requirements.md",
        "docs/quality-scenarios.md",
        *(f"docs/diagrams/{view}.{ext}" for view in VIEWS for ext in ("mmd", "svg")),
    ]
    for name in required:
        check((ROOT / name).is_file(), f"Немає обов'язкового файлу {name}")
    adrs = sorted((DOCS / "adr").glob("000[1-3]-*.md"))
    check(len(adrs) == 3, f"Очікується три ADR 0001–0003, знайдено {len(adrs)}")


def validate_requirements() -> None:
    text = read(DOCS / "requirements.md")
    for heading in ("## 1. Призначення", "## 3. Класифікація", "## 4. Зацікавлені сторони", "## 6. Реєстр даних"):
        check(heading in text, f"requirements.md: немає розділу «{heading}»")

    stakeholders = table_rows(section(text, "## 4. Зацікавлені сторони"))
    check(len(stakeholders) >= 4, "Потрібно щонайменше 4 зацікавлені сторони")

    register = [row for row in table_rows(section(text, "## 6. Реєстр даних")) if row and row[0].startswith("D-")]
    check(len(register) >= 5, "Реєстр даних має містити щонайменше 5 рядків")
    for row in register:
        check(row[7] in {"Висока", "Середня", "Низька"}, f"{row[0]}: критичність поза шкалою висока/середня/низька")
    check("R = w × h × f × d" in text, "Немає розрахунку обсягу відеопотоку R = w × h × f × d")

    functional = re.findall(r"^### (FR-\d{2})\.", text, re.MULTILINE)
    check(8 <= len(functional) <= 10, f"Функційних вимог має бути 8–10, знайдено {len(functional)}")
    for block in re.split(r"^### FR-\d{2}\.", text, flags=re.MULTILINE)[1:]:
        check("**Критерій приймання:**" in block.split("\n## ")[0], "Кожна FR має містити критерій приймання")

    nfr_rows = [row for row in table_rows(section(text, "## 8. Нефункційні вимоги")) if row and row[0].startswith("NFR-")]
    check(5 <= len(nfr_rows) <= 6, f"Нефункційних вимог має бути 5–6, знайдено {len(nfr_rows)}")
    dimensions = {row[1] for row in nfr_rows}
    for dimension in ("Реальний час", "Масштабованість", "Розподіленість", "Мультимодальність"):
        check(dimension in dimensions, f"NFR не охоплюють вимір «{dimension}»")
    for row in nfr_rows:
        check(bool(re.search(r"\d", row[2])), f"{row[0]}: немає числового значення")
        check(len(row) >= 5 and row[4] != "", f"{row[0]}: немає засобу вимірювання")

    budget = table_rows(section(text, "### 8.1. Бюджет"))
    total = 0
    for row in budget:
        value = int(re.sub(r"\D", "", row[-1]) or 0)
        if row[0].startswith("**Разом"):
            check(value == 2000 and total == 2000, f"Сума часток бюджету {total} мс не дорівнює 2000 мс")
            continue
        total += value
        if row[0] != "Запас":
            check(row[3] not in {"", "—"}, f"Частка бюджету «{row[0]}» не має власника")

    matrix = section(text, "## 12. Матриця трасовності")
    for requirement in functional + [row[0] for row in nfr_rows]:
        check(f"| {requirement} |" in matrix, f"{requirement} відсутня в матриці трасовності")

    viewpoints = table_rows(section(text, "## 11. Архітектурні подання"))
    check(len(viewpoints) == 3, "Таблиця «подання — точка зору — сторона — інтерес» має містити три рядки")


def canonical_names() -> dict[str, list[str]]:
    rows = table_rows(section(read(DOCS / "requirements.md"), "### 11.1. Канонічні назви"))
    return {row[0]: [name.strip() for name in row[1].split(",")] for row in rows}


def validate_correspondences() -> None:
    names = canonical_names()
    mmd = {view: read(DIAGRAMS / f"{view}.mmd") for view in VIEWS}
    svg = {view: read(DIAGRAMS / f"{view}.svg") for view in VIEWS}

    for view in VIEWS:
        check('aria-roledescription="flowchart' in svg[view], f"{view}.svg не згенеровано Mermaid із {view}.mmd")

    for zone, elements in names.items():
        infrastructure = zone.startswith("Інфраструктура")
        external = zone.startswith("Зовнішні")
        for element in elements:
            targets = ["deployment"] if infrastructure else ["components", "deployment"]
            if external:
                targets.append("context")
            for view in targets:
                check(element in mmd[view], f"R1/R5: «{element}» відсутній у {view}.mmd")
                check(element in svg[view], f"R5: «{element}» відсутній у {view}.svg — перегенеруйте SVG")

    documents = [read(path) for path in (DOCS / "adr").glob("*.md")] + [read(DOCS / "quality-scenarios.md")]
    known = {element for elements in names.values() for element in elements}
    for legacy in ("MQTT Broker", "Operator Dashboard", "Navigation Service"):
        check(all(legacy not in document for document in documents), f"R5: застаріла назва «{legacy}» в ADR або сценаріях")
    check(len(known) >= 30, "Канонічна таблиця назв неповна")


def validate_adrs_and_scenarios() -> None:
    requirements = read(DOCS / "requirements.md")
    nfr_ids = set(re.findall(r"^\| (NFR-\d{2}) \|", requirements, re.MULTILINE))
    adr_text = ""
    for path in sorted((DOCS / "adr").glob("*.md")):
        text = read(path)
        adr_text += text
        for heading in ("## Статус", "## Контекст", "## Варіанти", "## Рішення", "## Наслідки", "### Негативні"):
            check(heading in text, f"{path.name}: немає розділу «{heading}»")
    for nfr in sorted(nfr_ids):
        check(nfr in adr_text, f"R4: {nfr} не згадано в жодному ADR")

    quality = read(DOCS / "quality-scenarios.md")
    scenarios = re.findall(r"^## (QS-\d{2})\.", quality, re.MULTILINE)
    check(scenarios == ["QS-01", "QS-02"], f"Очікуються QS-01 і QS-02, знайдено {scenarios}")
    for element in ("Джерело стимулу", "Стимул", "Середовище", "Артефакт", "Реакція", "Вимірювана характеристика"):
        count = len(re.findall(rf"^\| {re.escape(element)} \|", quality, re.MULTILINE))
        check(count == 2, f"Елемент сценарію «{element}» має трапитися двічі, знайдено {count}")
    for block in quality.split("## QS-")[1:]:
        check("ADR-" in block, "Кожен сценарій має посилатися на ADR")


def validate_lab2() -> None:
    """Контрольний список здачі ЛР2 (виконується, якщо робота вже розпочата)."""
    if not (ROOT / "pipeline").exists():
        return
    required = [
        "pipeline/pipeline.py", "pipeline/requirements.txt", "results/encoding.csv",
        "docs/pipeline.md", "stream/package.sh", "stream/player.html",
        "stream/vendor/hls.min.js", "stream/vendor/dash.all.min.js", "stream/hls/master.m3u8",
        "results/qoe.csv", "docs/qoe.md",
    ]
    for name in required:
        check((ROOT / name).is_file(), f"ЛР2: немає файлу {name}")
    check(len(list((DOCS / "adr").glob("0004-*.md"))) == 1, "ЛР2: потрібен один ADR 0004-*.md")

    gitignore = read(ROOT / ".gitignore")
    for pattern in (".venv/", "data/", "stream/hls/**/*.ts", "stream/dash/*.m4s"):
        check(pattern in gitignore, f"ЛР2: .gitignore не виключає {pattern}")

    if (ROOT / "results/encoding.csv").is_file():
        rows = read(ROOT / "results/encoding.csv").strip().splitlines()[1:]
        codecs = sorted(row.split(",")[1] for row in rows)
        check(codecs == ["av1", "av1", "h264", "h264"], f"ЛР2: encoding.csv має містити 2×H.264 і 2×AV1, знайдено {codecs}")
    if (ROOT / "results/qoe.csv").is_file():
        lines = read(ROOT / "results/qoe.csv").strip().splitlines()
        check(lines[0] == "profile,startup_s,switches,stalls,stall_s,avg_kbps", "ЛР2: неправильний заголовок qoe.csv")
        profiles = [line.split(",")[0] for line in lines[1:]]
        for profile in ("П1", "П2", "П3"):
            check(profiles.count(profile) >= 2, f"ЛР2: профіль {profile} має бути виміряний щонайменше двічі")
    master = ROOT / "stream/hls/master.m3u8"
    if master.is_file():
        check(read(master).count("#EXT-X-STREAM-INF") == 3, "ЛР2: master.m3u8 має містити три рівні якості")
    for name, headings in (("docs/pipeline.md", ("## Вихідний матеріал", "## Конвеєр", "## Порівняння варіантів")),
                           ("docs/qoe.md", ("## Зв’язок з архітектурою",))):  # апостроф ’ — як у методичці
        if (ROOT / name).is_file():
            for heading in headings:
                check(heading in read(ROOT / name), f"ЛР2: {name} не містить розділу «{heading[3:]}»")


def validate_lab3() -> None:
    """Контрольний список здачі ЛР3 (виконується, якщо робота вже розпочата)."""
    if not (ROOT / "smart").exists():
        return
    required = [
        "smart/broker/mosquitto.conf", "smart/docker-compose.yml", "smart/Dockerfile",
        "smart/requirements.txt", "smart/sensors.py", "smart/collector.py", "smart/stats.py",
        "smart/gateway.py", "smart/loadtest.sh", "smart/plot.py",
        "results/load.csv", "results/latency.png", "docs/telemetry.md", "docs/deployment.md",
    ]
    for name in required:
        check((ROOT / name).is_file(), f"ЛР3: немає файлу {name}")
    for number in ("0005", "0006"):
        check(len(list((DOCS / "adr").glob(f"{number}-*.md"))) == 1, f"ЛР3: потрібен один ADR {number}-*.md")

    compose = ROOT / "smart/docker-compose.yml"
    if compose.is_file():
        text = read(compose)
        for service in ("edge-broker:", "sensors:", "gateway:", "cloud-broker:", "collector:"):
            check(service in text, f"ЛР3: docker-compose.yml не містить сервісу {service[:-1]}")
        check("networks: [edge, cloud]" in text, "ЛР3: лише шлюз має бути в обох мережах edge і cloud")
        check("cpus:" in text and "mem_limit:" in text, "ЛР3: немає лімітів ресурсів периферії")
        check('"127.0.0.1:1883:1883"' in text, "ЛР3: порт брокера має бути опублікований лише на 127.0.0.1")
    sensors = ROOT / "smart/sensors.py"
    if sensors.is_file():
        for field in ('"dev"', '"boot"', '"seq"', '"ts"'):
            check(field in read(sensors), f"ЛР3: схема повідомлення не містить поля {field}")
    if (ROOT / "smart/loadtest.sh").is_file():
        check(b"\r\n" not in (ROOT / "smart/loadtest.sh").read_bytes(), "ЛР3: loadtest.sh має бути з кінцями рядків LF")

    load = ROOT / "results/load.csv"
    if load.is_file():
        lines = read(load).strip().splitlines()
        check(lines[0] == "boot,rate,sent,received,loss,late,dup,lat_mean_ms,lat_p95_ms,lat_max_ms",
              "ЛР3: неправильний заголовок load.csv")
        check(len(lines) - 1 == 9, f"ЛР3: load.csv має містити 9 ступенів, знайдено {len(lines) - 1}")
    png = ROOT / "results/latency.png"
    if png.is_file():
        check(png.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n", "ЛР3: latency.png не є PNG")

    for name, headings in (
        ("docs/telemetry.md", ("## Теми", "## Схема повідомлення", "## Політика оброблення помилок", "## Перевірка каналу")),
        ("docs/deployment.md", ("## Складники", "## Шаблони", "## Розрив зв’язку", "## Навантаження",
                                "## Масштабованість", "## Мова і стек")),
    ):
        if (ROOT / name).is_file():
            for heading in headings:
                check(heading in read(ROOT / name), f"ЛР3: {name} не містить розділу «{heading[3:]}»")
    check("data/" in read(ROOT / ".gitignore"), "ЛР3: бази SQLite (data/) мають бути виключені з Git")


def validate_lab4() -> None:
    """Контрольний список здачі ЛР4 (виконується, якщо робота вже розпочата)."""
    if not (ROOT / "ai").exists():
        return
    required = [
        "ai/detect.py", "ai/quantize.py", "ai/bench.py", "ai/accuracy.py", "ai/summary.py",
        "ai/requirements.txt", "ai/models/README.md", "results/people.csv", "results/inference.csv",
        "results/labels.csv", "results/accuracy.csv", "results/placement.csv",
        "docs/inference.md", "docs/architecture.md",
    ]
    for name in required:
        check((ROOT / name).is_file(), f"ЛР4: немає файлу {name}")
    check(len(list((DOCS / "adr").glob("0007-*.md"))) == 1, "ЛР4: потрібен один ADR 0007-*.md")
    check("ai/models/*.onnx" in read(ROOT / ".gitignore"), "ЛР4: .gitignore не виключає ai/models/*.onnx")

    inference = ROOT / "results/inference.csv"
    if inference.is_file():
        rows = [line.split(",") for line in read(inference).strip().splitlines()]
        for place in ("edge", "server"):
            for model in ("float32", "int8"):
                count = sum(row[:2] == [place, model] for row in rows[1:])
                check(count >= 3, f"ЛР4: {place}, {model} — потрібно щонайменше 3 прогони, знайдено {count}")
    labels = ROOT / "results/labels.csv"
    if labels.is_file():
        lines = read(labels).strip().splitlines()
        check(lines[0] == "frame,people" and len(lines) == 31, "ЛР4: labels.csv має містити 30 рядків frame,people")
        check(all(line.split(",")[1].isdigit() for line in lines[1:]), "ЛР4: у labels.csv є незаповнені кадри")
    placement = ROOT / "results/placement.csv"
    if placement.is_file():
        check(len(read(placement).strip().splitlines()) == 5, "ЛР4: placement.csv має містити 4 варіанти")

    for name, headings in (
        ("docs/inference.md", ("## Модель", "## Інтеграція", "## Вимірювання", "## Точність",
                               "## Компроміс і рекомендація")),
        ("docs/architecture.md", ("## Призначення і межі", "## Подання", "## Рішення", "## Показники якості",
                                  "## Компроміси", "## Напрями подальшого дослідження", "## Демонстрація")),
    ):
        if (ROOT / name).is_file():
            text = read(ROOT / name)
            for heading in headings:
                check(f"{heading}\n" in text, f"ЛР4: {name} не містить розділу «{heading[3:]}»")
    if (ROOT / "docs/architecture.md").is_file():
        text = read(ROOT / "docs/architecture.md")
        for item in [f"NFR-0{n}" for n in range(1, 7)] + ["QS-01", "QS-02"]:
            check(re.search(rf"^\| {item}[,|]", text, re.MULTILINE), f"ЛР4: {item} відсутня в «Показниках якості»")
        for number in range(1, 8):
            check(f"[{number:04d}](adr/{number:04d}-" in text, f"ЛР4: ADR-{number:04d} відсутній у реєстрі рішень")


def validate_tracked_files() -> None:
    result = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True)
    banned = [f for f in result.stdout.splitlines() if re.search(r"\.(mp4|mkv|mov|avi|jpg|onnx)$", f)]
    check(not banned, f"У Git не має бути медіа чи моделей: {banned}")


def validate_commit_count() -> None:
    result = subprocess.run(["git", "rev-list", "--count", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True)
    check(int(result.stdout.strip()) >= 2, "Історія має містити щонайменше два коміти")


def main() -> int:
    validate_required_files()
    validate_requirements()
    validate_correspondences()
    validate_adrs_and_scenarios()
    validate_lab2()
    validate_lab3()
    validate_lab4()
    if "--skip-git" not in sys.argv:
        validate_commit_count()
        validate_tracked_files()
    if errors:
        print("Перевірку не пройдено:")
        for message in errors:
            print(f"  - {message}")
        return 1
    print("Перевірку пройдено: комплектність, вимоги, бюджет, правила відповідності R1–R5, ADR і сценарії, "
          "контрольні списки ЛР2, ЛР3 і ЛР4")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
