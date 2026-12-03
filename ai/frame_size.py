"""Менший кадр аналізу: точність, час передавання і гранична смуга C*.

Додаткове завдання ЛР4. Запуск з кореня репозиторію: python ai/frame_size.py
Точність — на розмічених кадрах results/labels.csv; t_лок — середня медіана
edge_float32 з results/placement.csv (запускати після ai/summary.py).
t_сер вимірюється в одному процесі: кодування JPEG на вузлі, декодування, модель
на всіх ядрах; обмін HTTP на localhost (до кількох мс) не враховано.
Вихід: results/frame_size.csv
"""
import csv
import os
import statistics
import time

import cv2
import numpy as np

from detect import TILES, Detector, sample

UPLINK = 1000 * float(os.environ.get("UPLINK_KBPS", "1000"))  # біт/с
RTTS = (0.050, 0.001)  # WAN за A-04 ЛР1 і локальна мережа парковки, с
SIZES = ((1920, 1080), (1280, 720), (960, 540), (640, 360))  # останній — D-02 ЛР1


def threshold(size, t_local, t_server, rtt):
    """C* за (3), Мбіт/с; None — сервер не виграє за жодної смуги."""
    gain = t_local - t_server - rtt
    return round(8 * size / gain / 1e6, 1) if gain > 0 else None


with open("results/placement.csv", encoding="utf-8") as f:
    local = next(float(r["med_ms"]) / 1000 for r in csv.DictReader(f)
                 if r["variant"] == "edge_float32")
with open("results/labels.csv", encoding="utf-8") as f:
    truth = [int(r["people"]) for r in csv.DictReader(f)]
frames = sample(len(truth))
server = Detector("float32", 0)
for frame in frames[:5]:  # прогрівання
    server(frame)


def offload(frame):
    """Кадр JPEG → декодування → модель; повертає (байтів, t_сер, зайнятих місць)."""
    t0 = time.perf_counter()
    jpg = cv2.imencode(".jpg", frame)[1]
    taken = server(cv2.imdecode(jpg, cv2.IMREAD_COLOR))
    return len(jpg), time.perf_counter() - t0, len(taken)


def offload_tiles(frame):
    """Те саме, але на сервер ідуть лише два готові фрагменти 300 × 300."""
    t0 = time.perf_counter()
    jpgs = [cv2.imencode(".jpg", cv2.cvtColor(t, cv2.COLOR_RGB2BGR))[1]
            for t in server.pre(frame)]
    x = np.stack([cv2.cvtColor(cv2.imdecode(j, cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)
                  for j in jpgs])
    taken = server.post(server.infer(x))
    return sum(map(len, jpgs)), time.perf_counter() - t0, len(taken)


def resized(width, height):
    if (width, height) == (1920, 1080):
        return frames
    return [cv2.resize(f, (width, height), interpolation=cv2.INTER_AREA) for f in frames]


cases = [(f"{w}x{h}", resized(w, h), offload) for w, h in SIZES]
cases.append((f"{len(TILES)} фрагменти 300x300", frames, offload_tiles))
rows = []
for name, data, send in cases:
    sizes, times, found = zip(*[send(f) for _ in range(3) for f in data])
    size, t_server = statistics.mean(sizes), statistics.median(times)
    pairs = list(zip(found, truth * 3, strict=True))
    row = {"frame": name, "frame_kb": round(size / 1000, 1),
           "acc": round(sum(n == t for n, t in pairs) / len(pairs), 3),
           "mae": round(sum(abs(n - t) for n, t in pairs) / len(pairs), 2),
           "server_ms": round(1000 * t_server, 1),
           "offload_ms": round(1000 * (8 * size / UPLINK + RTTS[0] + t_server), 1)}
    for rtt in RTTS:
        row[f"c_star_mbps_rtt{round(1000 * rtt)}"] = \
            threshold(size, local, t_server, rtt) or "—"
    rows.append(row)
    print(row)
with open("results/frame_size.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
