"""Конвеєр «декодування — перетворення — кодування» і вимірювання якості.

Предметна область: інтерактивний музейний експонат.
Запуск з кореня репозиторію: python pipeline/pipeline.py
Вхід:   data/source.mp4
Вихід: data/reference.mkv, data/out/*.mp4, results/encoding.csv,
       results/people.csv (результат моделі на кадрах аналізу)
"""
import csv
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import cv2

# Кирилиця в терміналі Windows (Git Bash) без «кракозябр»
sys.stdout.reconfigure(encoding="utf-8")

SRC = Path("data/source.mp4")
REF = Path("data/reference.mkv")   # еталон: перетворені кадри без втрат
OUT = Path("data/out")
CSV_FILE = Path("results/encoding.csv")

# Параметри перетворення: як у реєстрі даних ЛР 1 (D1) — 1280 × 720, 30 кадр/с
WIDTH, HEIGHT, FPS = 1280, 720, 30
SECONDS = 20                       # тривалість фрагмента для порівняння, с
DEPTH = 24                         # біт на піксель нестисненого кадру (BGR)
os.environ.setdefault("SVT_LOG", "1")   # без службових повідомлень SVT-AV1

# Алгоритмічні варіанти: назва, кодек, цільовий бітрейт
VARIANTS = [
    ("h264_1000k", "h264", "1000k"),
    ("h264_2000k", "h264", "2000k"),
    ("av1_1000k", "av1", "1000k"),
    ("av1_2000k", "av1", "2000k"),
]

sys.path.insert(0, "ai")                       # модуль ai/detect.py
from detect import Detector                    # noqa: E402

MODEL, THREADS = "float32", 1    # після кроку 4 — варіант з ADR-0007
ANALYSIS_FPS = 2                 # частота аналізу f_а, кадр/с (FR-01: ≤ 1 с)
DETECTOR = Detector(MODEL, THREADS)
state = {"boxes": [], "rows": []}              # останній результат і журнал

# Підказки для відвідувача: перша — поки нікого немає, решта — коли відвідувач
# перед експонатом. Вбудовані шрифти OpenCV підтримують лише латиницю.
IDLE_HINT = "Wave your hand to start"
HINTS = [
    "Swipe left or right to rotate",
    "Point at a detail to learn more",
    "Touch the screen to open the story",
]
HINT_PERIOD = 5


def process(frame, t):
    """Перетворення кадру: виявлення відвідувача моделлю ONNX і накладання."""
    if round(t * FPS) % (FPS // ANALYSIS_FPS) == 0:     # кадр аналізу
        start = time.perf_counter()
        state["boxes"] = DETECTOR(frame)
        state["rows"].append((f"{t:.2f}", len(state["boxes"]),
                              round(1000 * (time.perf_counter() - start))))
    for y0, x0, y1, x1 in state["boxes"]:              # рамки — між аналізами
        cv2.rectangle(frame, (int(x0 * WIDTH), int(y0 * HEIGHT)),
                      (int(x1 * WIDTH), int(y1 * HEIGHT)), (0, 255, 0), 2)
    visitor = len(state["boxes"]) > 0
    hint = (HINTS[int(t // HINT_PERIOD) % len(HINTS)] if visitor
            else IDLE_HINT)
    # напівпрозора смуга внизу кадру з підказкою
    overlay = frame.copy()
    cv2.rectangle(overlay, (0, HEIGHT - 70), (WIDTH, HEIGHT), (0, 0, 0), -1)
    cv2.addWeighted(overlay, 0.5, frame, 0.5, 0, dst=frame)
    cv2.putText(frame, hint, (30, HEIGHT - 25), cv2.FONT_HERSHEY_SIMPLEX,
                1.1, (255, 255, 255), 2, cv2.LINE_AA)
    # мітка часу й результат моделі у верхньому лівому куті
    cv2.putText(frame, f"{t:6.2f} s  visitor: {'yes' if visitor else 'no'}",
                (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (255, 255, 255),
                2, cv2.LINE_AA)
    return frame


def transform():
    """Декодування (OpenCV) → перетворення → еталон без втрат (FFmpeg)."""
    cap = cv2.VideoCapture(str(SRC))
    if not cap.isOpened():
        raise SystemExit(f"Не вдалося відкрити {SRC}")
    src_fps = cap.get(cv2.CAP_PROP_FPS)
    if src_fps < FPS:
        raise SystemExit(f"FPS = {FPS} більша за частоту джерела {src_fps}")
    step = src_fps / FPS           # скільки вхідних кадрів на один вихідний
    writer = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error",
         "-f", "rawvideo", "-pix_fmt", "bgr24",
         "-s", f"{WIDTH}x{HEIGHT}", "-r", str(FPS), "-i", "-",
         "-c:v", "libx264", "-qp", "0", "-preset", "ultrafast",
         "-pix_fmt", "yuv420p", str(REF)],
        stdin=subprocess.PIPE)
    index, frames, next_index = 0, 0, 0.0
    while frames < SECONDS * FPS:
        ok, frame = cap.read()                 # декодування
        if not ok:
            break
        index += 1
        if index - 1 < next_index:             # зменшення частоти кадрів
            continue
        next_index += step
        frame = cv2.resize(frame, (WIDTH, HEIGHT),
                           interpolation=cv2.INTER_AREA)
        writer.stdin.write(process(frame, frames / FPS).tobytes())
        frames += 1
    cap.release()
    writer.stdin.close()
    writer.wait()
    return frames


def av1_encoder():
    """Обирає наявний кодер AV1: SVT-AV1, а якщо його немає — libaom."""
    names = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"],
                           capture_output=True, text=True,
                           errors="replace").stdout
    if "libsvtav1" in names:
        return ["-c:v", "libsvtav1", "-preset", "8"]
    if "libaom-av1" in names:
        return ["-c:v", "libaom-av1", "-cpu-used", "6", "-row-mt", "1"]
    raise SystemExit("У збірці FFmpeg немає кодера AV1")


def encode(codec, bitrate, out):
    """Кодування еталона одним варіантом; повертає час кодування, с."""
    args = (["-c:v", "libx264", "-preset", "medium"] if codec == "h264"
            else av1_encoder())
    start = time.perf_counter()
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(REF),
                    *args, "-b:v", bitrate, "-an", str(out)], check=True)
    return time.perf_counter() - start


def quality(out):
    """PSNR (дБ) і SSIM закодованого файлу відносно еталона засобами FFmpeg."""
    result = {}
    for name, pattern in (("psnr", r"average:(\S+)"), ("ssim", r"All:(\S+)")):
        cmd = ["ffmpeg", "-hide_banner", "-i", str(out), "-i", str(REF),
               "-lavfi", name, "-f", "null", "-"]
        log = subprocess.run(cmd, capture_output=True, text=True,
                             errors="replace").stderr
        result[name] = float(re.findall(pattern, log)[-1])
    return result


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    CSV_FILE.parent.mkdir(parents=True, exist_ok=True)
    frames = transform()
    with open("results/people.csv", "w", newline="") as f:
        csv.writer(f).writerows(
            [("t_s", "people", "frame_ms")] + state["rows"])
    duration = frames / FPS
    raw_kbps = WIDTH * HEIGHT * FPS * DEPTH / 1000
    print(f"Еталон: {frames} кадрів, {duration:.1f} с, "
          f"{WIDTH}x{HEIGHT}, {FPS} кадр/с")
    rows = []
    for name, codec, bitrate in VARIANTS:
        out = OUT / f"{name}.mp4"
        seconds = encode(codec, bitrate, out)
        size = out.stat().st_size
        kbps = size * 8 / duration / 1000
        q = quality(out)
        rows.append({
            "variant": name, "codec": codec,
            "target_kbps": int(bitrate[:-1]), "size_kb": round(size / 1024),
            "actual_kbps": round(kbps), "compression": round(raw_kbps / kbps),
            "encode_s": round(seconds, 1), "psnr_db": round(q["psnr"], 2),
            "ssim": round(q["ssim"], 4)})
        print(rows[-1])
    with CSV_FILE.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Результати: {CSV_FILE}")


if __name__ == "__main__":
    main()