"""Статичне квантування моделі після навчання: float32 → int8.

Запуск з кореня репозиторію: python ai/quantize.py
Налаштування обрано дослідом ai/quantize_study.py (results/quantization.csv):
- per_channel: свій масштаб для кожного каналу — MobileNet має глибинні згортки,
  і один масштаб на весь тензор ваг руйнує виявлення; потребує opset ≥ 13;
- reduce_range: 7-бітові ваги — без VNNI 16-бітові проміжні суми насичуються.
"""
import os
import tempfile

import onnx
from onnx import version_converter
from onnxruntime.quantization import (CalibrationDataReader, QuantFormat,
                                      quantize_static)

from detect import MODELS, Detector, sample

SETTINGS = {"opset": 13, "per_channel": True, "reduce_range": True}


class Reader(CalibrationDataReader):
    """Калібрувальні дані — кадри власного відео після етапу pre."""

    def __init__(self, det, frames):
        self.name = det.name
        self.data = iter([det.pre(f) for f in frames])

    def get_next(self):
        x = next(self.data, None)
        return None if x is None else {self.name: x}


def quantize(target, frames, opset=12, **settings):
    """float32 → int8: формат QDQ, лише згортки."""
    with tempfile.TemporaryDirectory() as tmp:
        source = MODELS["float32"]
        if opset != 12:  # у вихідного файлу моделі opset 12
            model = version_converter.convert_version(onnx.load(source), opset)
            source = os.path.join(tmp, "model.onnx")
            onnx.save(model, source)
        quantize_static(source, target, Reader(Detector("float32"), frames),
                        quant_format=QuantFormat.QDQ,
                        op_types_to_quantize=["Conv"], **settings)


if __name__ == "__main__":
    # shift=0.5: калібрувальні кадри не збігаються з кадрами перевірки точності
    quantize(MODELS["int8"], sample(100, shift=0.5), **SETTINGS)
    for variant, path in MODELS.items():
        print(f"{variant}: {os.path.getsize(path) / 1e6:.1f} МБ")
