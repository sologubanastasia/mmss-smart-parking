"""Точність підрахунку зайнятих місць на розмічених кадрах власного відео.

Запуск з кореня репозиторію: python ai/accuracy.py
Перший запуск зберігає кадри в data/eval/ і шаблон results/labels.csv;
після ручної розмітки другий запуск записує results/accuracy.csv.
Стовпець people — кількість зайнятих місць серед P01–P06 (назву задано методичкою).
"""
import csv
import os

import cv2

from detect import MODELS, SPOTS, Detector, sample

FRAMES = 30  # кадрів для перевірки
TOLERANCE = 0  # допустима похибка: FR-01 вимагає правильного стану кожного місця
LABELS, OUT = "results/labels.csv", "results/accuracy.csv"
SPOTS_OUT = "results/accuracy_spots.csv"  # додатково: частка кадрів «зайнято» за місцями

frames = sample(FRAMES)
if not os.path.exists(LABELS):
    os.makedirs("data/eval", exist_ok=True)
    for i, frame in enumerate(frames):
        cv2.imwrite(f"data/eval/{i:02d}.jpg", frame)
    with open(LABELS, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(
            [["frame", "people"]] + [[f"{i:02d}", ""] for i in range(FRAMES)])
    raise SystemExit(f"Впишіть кількість зайнятих місць на кожному кадрі в {LABELS}")

with open(LABELS, encoding="utf-8") as f:
    truth = [int(r["people"]) for r in csv.DictReader(f)]
found = {}
for v in MODELS:
    det = Detector(v)
    found[v] = [[name for name, _ in det(fr)] for fr in frames]
counts = {v: [len(spots) for spots in res] for v, res in found.items()}
rows = []
for variant, n_found in counts.items():
    err = [abs(n - t) for n, t in zip(n_found, truth, strict=True)]
    same = [n == r for n, r in zip(n_found, counts["float32"])]
    rows.append({
        "model": variant, "frames": len(truth),
        "acc": round(sum(e <= TOLERANCE for e in err) / len(err), 3),
        "mae": round(sum(err) / len(err), 2),  # середня похибка
        "agree": round(sum(same) / len(same), 3)})  # збіг із float32
    print(rows[-1])
with open(OUT, "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
with open(SPOTS_OUT, "w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["model", *SPOTS])
    for variant, res in found.items():
        writer.writerow([variant, *[
            round(sum(name in spots for spots in res) / len(res), 3) for name in SPOTS]])
