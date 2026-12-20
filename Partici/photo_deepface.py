"""Оценка возраста через DeepFace.
Вызывается только если в анкете нет возраста/даты рождения.
По возможности использует GPU; иначе — быстрый CPU-режим."""
import os
import cv2
import numpy as np

# Меньше логов TF
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
os.environ.setdefault("CUDA_DEVICE_ORDER", "PCI_BUS_ID")

_ready = False
_use_gpu = False
_detector = "opencv"  # самый быстрый детектор

def _setup_device():
    """Пытаемся включить GPU для TensorFlow."""
    global _use_gpu
    try:
        import tensorflow as tf
        gpus = tf.config.list_physical_devices("GPU")
        if gpus:
            for g in gpus:
                try:
                    tf.config.experimental.set_memory_growth(g, True)
                except Exception:
                    pass
            _use_gpu = True
            # Не скрываем GPU
            try:
                tf.config.set_visible_devices(gpus, "GPU")
            except Exception:
                pass
        else:
            _use_gpu = False
            # Ограничиваем потоки CPU, чтобы не душить систему
            try:
                tf.config.threading.set_inter_op_parallelism_threads(2)
                tf.config.threading.set_intra_op_parallelism_threads(4)
            except Exception:
                pass
    except Exception:
        _use_gpu = False

def _ensure():
    global _ready
    if _ready:
        return
    _setup_device()
    # Тяжёлый импорт один раз
    from deepface import DeepFace  # noqa: F401
    _ready = True

def _resize_max(image, max_side=640):
    h, w = image.shape[:2]
    side = max(h, w)
    if side <= max_side:
        return image
    scale = max_side / side
    return cv2.resize(image, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)

def estimate_age_from_images(raw_list):
    """
    raw_list: list[bytes] PNG/JPEG
    Возвращает {'faces': N, 'age': float|None, 'device': 'GPU'|'CPU'}
    """
    _ensure()
    from deepface import DeepFace

    last_faces = 0
    for data in raw_list:
        if not data:
            continue
        image = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR)
        if image is None:
            continue
        image = _resize_max(image, 640)
        try:
            faces = DeepFace.analyze(
                img_path=image,
                actions=["age"],
                detector_backend=_detector,  # opencv — быстрее mtcnn/retinaface
                enforce_detection=True,
                silent=True,
            )
        except ValueError:
            last_faces = 0
            continue
        except Exception:
            last_faces = 0
            continue
        if isinstance(faces, dict):
            faces = [faces]
        last_faces = len(faces)
        if last_faces == 1:
            return {
                "faces": 1,
                "age": faces[0].get("age"),
                "device": "GPU" if _use_gpu else "CPU",
            }
        if last_faces > 1:
            return {
                "faces": last_faces,
                "age": None,
                "device": "GPU" if _use_gpu else "CPU",
            }
    return {
        "faces": last_faces,
        "age": None,
        "device": "GPU" if _use_gpu else "CPU",
    }
