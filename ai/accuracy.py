"""Точність виявлення відвідувача перед експонатом на розмічених кадрах.

Запуск з кореня репозиторію: python ai/accuracy.py
Перший запуск зберігає кадри в data/eval/ і шаблон results/labels.csv;
після ручної розмітки другий запуск записує results/accuracy.csv.

Розмітка: у стовпці people — 1, якщо на кадрі видно відвідувача (його руку),
інакше 0. Модель відповідає 1, якщо знайшла хоча б одну людину.
"""
import csv
import os

import cv2

from detect import MODELS, Detector, sample

FRAMES = 30                      # кадрів для перевірки
LABELS, OUT = "results/labels.csv", "results/accuracy.csv"

frames = sample(FRAMES)
if not os.path.exists(LABELS):
    os.makedirs("data/eval", exist_ok=True)
    for i, frame in enumerate(frames):
        cv2.imwrite(f"data/eval/{i:02d}.jpg", frame)
    with open(LABELS, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(
            [["frame", "people"]] + [[f"{i:02d}", ""] for i in range(FRAMES)])
    raise SystemExit(f"Впишіть 1 (відвідувач є) або 0 (немає) "
                     f"для кожного кадру в {LABELS}")

with open(LABELS, encoding="utf-8") as f:
    truth = [int(r["people"]) for r in csv.DictReader(f)]
# відповідь моделі 0/1: чи знайдено хоча б одну людину
found = {}
for v in MODELS:                 # один сеанс на варіант, а не на кожен кадр
    det = Detector(v)
    found[v] = [int(len(det(fr)) > 0) for fr in frames]
rows = []
for variant, pred in found.items():
    tp = sum(p and t for p, t in zip(pred, truth))     # відвідувач є, знайдено
    fp = sum(p and not t for p, t in zip(pred, truth))  # хибна тривога
    fn = sum(t and not p for p, t in zip(pred, truth))  # пропущено
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    rows.append({
        "model": variant, "frames": len(truth),
        "acc": round(sum(p == t for p, t in zip(pred, truth)) / len(truth), 3),
        "mae": round(sum(abs(p - t) for p, t in zip(pred, truth))
                     / len(truth), 2),                 # частка помилок
        "agree": round(sum(p == r for p, r in zip(pred, found["float32"]))
                       / len(pred), 3),                # збіг із float32
        "precision": round(prec, 3), "recall": round(rec, 3),
        "f1": round(f1, 3)})
    print(rows[-1])
with open(OUT, "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)