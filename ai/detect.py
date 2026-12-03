"""Зайнятість паркомісць: модель SSD-MobileNet v1 в ONNX Runtime.

Модель знаходить автомобілі у двох фрагментах кадру з контрольованими місцями, а постоброблення
зіставляє їх із місцями P01–P06. Результат — перелік зайнятих місць (FR-01 ЛР1).
Запуск з кореня репозиторію: python ai/detect.py (перевірка моделі)
"""
import cv2
import numpy as np
import onnxruntime as ort

SRC = "data/source.mp4"
MODELS = {"float32": "ai/models/ssd_mobilenet_v1_12.onnx",
          "int8": "ai/models/ssd_mobilenet_v1_12_int8.onnx"}
SIZE = 300  # сторона входу моделі, пікселів
CLASS_IDS = (3, 6, 8)  # класи COCO: car, bus, truck
THRESHOLD = 0.3  # поріг упевненості
MIN_IOU = 0.3  # найменший збіг рамки авто з межами місця

# Межі контрольованих місць у частках кадру (x0, y0, x1, y1) — ті самі, що в ЛР2
SPOTS = {
    "P01": (0.320, 0.838, 0.445, 0.995),
    "P02": (0.448, 0.847, 0.578, 1.000),
    "P03": (0.557, 0.759, 0.698, 0.981),
    "P04": (0.357, 0.634, 0.432, 0.736),
    "P05": (0.271, 0.634, 0.333, 0.736),
    "P06": (0.193, 0.653, 0.255, 0.750),
}
# Фрагменти кадру для моделі: ближній ряд (P01–P03) і дальній (P04–P06), частки кадру.
# Квадратні, бо вхід моделі квадратний; розміри підібрано на калібрувальних кадрах
# sample(40, shift=0.5), а не на кадрах оцінювання точності (docs/inference.md).
TILES = ((560 / 1920, 380 / 1080, 1260 / 1920, 1080 / 1080),
         (360 / 1920, 505 / 1080, 840 / 1920, 985 / 1080))


def iou(a, b):
    """Частка перетину двох рамок (x0, y0, x1, y1) у їхньому об'єднанні."""
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    if w <= 0 or h <= 0:
        return 0.0
    area = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1])
    return w * h / (area - w * h)


class Detector:
    """Три етапи кадру аналізу: pre (t_пд), infer (t_м), post (t_пс)."""

    def __init__(self, variant="float32", threads=0):
        so = ort.SessionOptions()
        so.intra_op_num_threads = threads  # 0 — усі фізичні ядра
        self.sess = ort.InferenceSession(
            MODELS[variant], so, providers=["CPUExecutionProvider"])
        self.name = self.sess.get_inputs()[0].name

    def pre(self, frame):
        """Кадр BGR → фрагменти → тензор uint8 2 × 300 × 300 × 3 у порядку RGB."""
        h, w = frame.shape[:2]
        tiles = [cv2.resize(frame[round(y0 * h):round(y1 * h), round(x0 * w):round(x1 * w)],
                            (SIZE, SIZE), interpolation=cv2.INTER_LINEAR)
                 for x0, y0, x1, y1 in TILES]
        return np.stack([cv2.cvtColor(tile, cv2.COLOR_BGR2RGB) for tile in tiles])

    def infer(self, x):
        """Виведення для пакета фрагментів: рамки, класи, упевненість, кількість."""
        return self.sess.run(None, {self.name: x})

    def vehicles(self, out):
        """Рамки авто понад поріг у частках повного кадру (x0, y0, x1, y1)."""
        cars = []
        for (x0, y0, x1, y1), boxes, classes, scores in zip(TILES, *out[:3]):
            keep = np.isin(classes, CLASS_IDS) & (scores >= THRESHOLD)
            w, h = x1 - x0, y1 - y0
            cars += [(x0 + bx0 * w, y0 + by0 * h, x0 + bx1 * w, y0 + by1 * h)
                     for by0, bx0, by1, bx1 in boxes[keep].tolist()]  # модель дає y, x
        return cars

    def post(self, out):
        """Зайняті місця: [(місце, рамка авто)]; одне авто займає одне місце."""
        cars = self.vehicles(out)
        pairs = sorted(((iou(car, spot), name, i) for i, car in enumerate(cars)
                        for name, spot in SPOTS.items()), reverse=True)
        taken, used = {}, set()
        for score, name, i in pairs:
            if score < MIN_IOU:
                break
            if name not in taken and i not in used:
                taken[name] = cars[i]
                used.add(i)
        return sorted(taken.items())

    def __call__(self, frame):
        return self.post(self.infer(self.pre(frame)))


def sample(count, shift=0.0):
    """count кадрів, рівномірно розподілених по відео; shift — зсув, 0...1."""
    cap = cv2.VideoCapture(SRC)
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    frames = []
    for i in range(count):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int((i + shift) * total / count))
        ok, frame = cap.read()
        if ok:
            frames.append(frame)
    cap.release()
    return frames


if __name__ == "__main__":
    det = Detector()
    for t in det.sess.get_inputs() + det.sess.get_outputs():
        print(t.name, t.shape, t.type)
    print("Зайнятих місць у кадрах:", [len(det(f)) for f in sample(10)])
