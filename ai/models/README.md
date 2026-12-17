# Модель інтелектуального модуля
 
Файли моделей (`*.onnx`) у Git не додаються (`.gitignore`: `ai/models/*.onnx`). Завантаження — командою нижче, перевірка — за SHA-256.
 
| Параметр | Значення |
|---|---|
| Модель | SSD-MobileNet v1, `ssd_mobilenet_v1_12.onnx` |
| Задача | Виявлення об'єктів, набір даних COCO (80 класів) |
| Джерело | репозиторій [onnx/models](https://github.com/onnx/models), каталог `validated/vision/object_detection_segmentation/ssd-mobilenetv1` |
| Ліцензія | MIT |
| Розмір | 29,5 МБ (float32); int8 — створюється `ai/quantize.py` |
| SHA-256 | `b8fba5e404077d4048d27fcd1667e85e27e192eb9bf51e696c46a3acd7d21058` |
| Набір операторів (opset) | 12 |
| Вхід | `inputs`: uint8, 1 × H × W × 3, порядок кольорів RGB (у роботі — 1 × 300 × 300 × 3) |
| Виходи | `detection_boxes` (рамки y0, x0, y1, x1 — частки кадру), `detection_classes` (номери класів COCO), `detection_scores` (упевненість), `num_detections` |
| Використаний клас | 1 — `person` (людина); поріг упевненості 0,3 |
 
## Завантаження
 
```bash
ZOO=https://github.com/onnx/models/raw/main/validated/vision
DIR=object_detection_segmentation/ssd-mobilenetv1/model
curl -L -o ai/models/ssd_mobilenet_v1_12.onnx $ZOO/$DIR/ssd_mobilenet_v1_12.onnx
python -c "import hashlib, sys; print(hashlib.sha256(open(sys.argv[1], 'rb').read()).hexdigest())" ai/models/ssd_mobilenet_v1_12.onnx
```
 
## Застосування
 
Інтелектуальна функція — «відвідувач перед експонатом» (0/1): відвідувач є, якщо модель знаходить у кадрі хоча б одну людину з упевненістю ≥ 0,3. Обмеження: у власному відео (ЛР 2) видно лише руку відвідувача, а не всю людину; модель розпізнає руку як клас `person` не на кожному кадрі. Класів «рука» чи «відвідувач» у COCO немає.