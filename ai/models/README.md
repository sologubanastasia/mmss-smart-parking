# Модель виявлення автомобілів

Файли `.onnx` у Git не зберігаються (`.gitignore`): їх завантажують або створюють командами нижче.

| Поле | Значення |
|---|---|
| Модель | SSD-MobileNet v1 (`ssd_mobilenet_v1_12.onnx`), виявлення об'єктів, навчена на MS COCO 2017 |
| Сторінка моделі | [onnx/models, ssd-mobilenetv1](https://github.com/onnx/models/tree/main/validated/vision/object_detection_segmentation/ssd-mobilenetv1) |
| Адреса завантаження | `https://github.com/onnx/models/raw/main/validated/vision/object_detection_segmentation/ssd-mobilenetv1/model/ssd_mobilenet_v1_12.onnx` |
| Ліцензія | MIT (розділ License на сторінці моделі) |
| Розмір | 29 461 455 байтів (29,5 МБ) |
| SHA-256 | `b8fba5e404077d4048d27fcd1667e85e27e192eb9bf51e696c46a3acd7d21058` |
| Opset | 12 |
| mAP за сторінкою моделі | 0,2303 (COCO) |

## Вхід і вихід

| Тензор | Тип і форма | Зміст |
|---|---|---|
| Вхід `inputs` | `uint8`, N × H × W × 3 | RGB без нормування; розмір зображення довільний. Конвеєр подає N = 2 фрагменти 300 × 300 |
| Вихід `detection_boxes` | `float32`, N × M × 4 | Рамки `y0, x0, y1, x1` у частках фрагмента |
| Вихід `detection_classes` | `float32`, N × M | Номер класу COCO |
| Вихід `detection_scores` | `float32`, N × M | Упевненість 0…1; виявлень з упевненістю нижче ≈ 0,3 у виході немає |
| Вихід `num_detections` | `float32`, N | Кількість виявлень |

Сторінка моделі описує пакет N = 1. Пакет із двох фрагментів перевірено окремо: на 40 кадрах відео перелік зайнятих місць збігся з результатом двох окремих викликів у 40 випадках із 40.

## Використані класи

| Номер COCO | Клас | Навіщо |
|---:|---|---|
| 3 | car | Основний клас паркомісць |
| 6 | bus | Мікроавтобуси |
| 8 | truck | Пікапи, фургони |

Решту класів, зокрема `person`, постоброблення відкидає: для FR-01 вони не потрібні, а менше даних про людей — це вимога C-03 і принцип мінімізації (GDPR, ст. 5(1)(c)).

## Завантаження й перевірка

```bash
curl -L -o ai/models/ssd_mobilenet_v1_12.onnx https://github.com/onnx/models/raw/main/validated/vision/object_detection_segmentation/ssd-mobilenetv1/model/ssd_mobilenet_v1_12.onnx
sha256sum ai/models/ssd_mobilenet_v1_12.onnx   # Windows: certutil -hashfile <файл> SHA256
python ai/detect.py
```

## Варіант int8

`python ai/quantize.py` створює `ssd_mobilenet_v1_12_int8.onnx` (10,2 МБ, opset 13, QDQ, квантовано лише `Conv`). Калібрування — 100 кадрів власного відео, зсунутих відносно кадрів оцінювання. Налаштування `per_channel` і `reduce_range` обґрунтовано дослідом [results/quantization.csv](../../results/quantization.csv). SHA-256 файлу int8 тут не наведено: він залежить від версій бібліотек і калібрувальних кадрів.
