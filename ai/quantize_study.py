"""Дослід із налаштуваннями квантування (додатково до методички ЛР4).

Запуск з кореня репозиторію: python ai/quantize_study.py → results/quantization.csv
Калібрування — sample(100, shift=0.5); перевірка — 40 інших кадрів, shift=0.25.
Кадри оцінювання точності (sample(30), shift=0) тут не використовуються.
Зайнятість місць у ролику стала: зайняті P02–P06, вільне P01.
"""
import csv
import os
import tempfile
import time

import numpy as np

from detect import MODELS, SPOTS, Detector, sample
from quantize import quantize

TRUTH = {"P02", "P03", "P04", "P05", "P06"}
OPTIONS = {  # налаштування int8; перше — без поправок, як у методичці
    "int8_default": {},
    "int8_reduce_range": {"reduce_range": True},
    "int8_per_channel": {"opset": 13, "per_channel": True},
    "int8_per_channel_reduce_range": {"opset": 13, "per_channel": True, "reduce_range": True},
}

calib, check = sample(100, shift=0.5), sample(40, shift=0.25)


def evaluate(variant):
    det = Detector(variant)
    found = [{name for name, _ in det(f)} for f in check]
    one = Detector(variant, 1)  # час моделі — один потік, як на вузлі
    tensors = [one.pre(f) for f in check]
    for x in tensors[:10]:  # прогрівання
        one.infer(x)
    times = []
    for x in tensors * 2:
        t0 = time.perf_counter()
        one.infer(x)
        times.append(1000 * (time.perf_counter() - t0))
    row = {"variant": variant,
           "size_mb": round(os.path.getsize(MODELS[variant]) / 1e6, 1),
           "acc_check": round(float(np.mean([f == TRUTH for f in found])), 3),
           "model_ms": round(float(np.median(times)), 1)}
    row |= {name: round(float(np.mean([name in f for f in found])), 3) for name in SPOTS}
    print(row, flush=True)
    return row


rows = [evaluate("float32")]
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    for name, settings in OPTIONS.items():
        MODELS[name] = os.path.join(tmp, f"{name}.onnx")
        quantize(MODELS[name], calib, **settings)
        rows.append(evaluate(name))
with open("results/quantization.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
