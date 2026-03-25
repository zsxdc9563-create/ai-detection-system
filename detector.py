import cv2
import os
import logging
from datetime import datetime
from pathlib import Path

import numpy as np
from ultralytics import YOLO

logger = logging.getLogger(__name__)

SNAPSHOT_DIR = Path(__file__).parent / "snapshots"
SNAPSHOT_DIR.mkdir(exist_ok=True)

# 顏色表 (BGR)
_COLORS = [
    (0, 255, 127), (0, 191, 255), (255, 165, 0), (255, 99, 71),
    (138, 43, 226), (255, 215, 0), (0, 255, 255), (255, 20, 147),
]


def _label_color(label: str) -> tuple:
    return _COLORS[hash(label) % len(_COLORS)]


class Detector:
    def __init__(self, model_name: str = "yolov8n.pt", conf_threshold: float = 0.40):
        logger.info("Loading YOLO model: %s", model_name)
        self.model = YOLO(model_name)
        self.conf = conf_threshold

    def detect(self, frame: np.ndarray) -> list[dict]:
        """
        對單張 BGR frame 做推論。
        回傳 list of dict：
            { label, confidence, x1, y1, x2, y2 }
        """
        results = self.model(frame, conf=self.conf, verbose=False)[0]
        detections = []
        for box in results.boxes:
            cls_id = int(box.cls[0])
            label = self.model.names[cls_id]
            conf = float(box.conf[0])
            x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
            detections.append(dict(label=label, confidence=conf,
                                   x1=x1, y1=y1, x2=x2, y2=y2))
        return detections

    def draw(self, frame: np.ndarray, detections: list[dict]) -> np.ndarray:
        """在 frame 上繪製 bounding box + label，回傳新 frame（不修改原始）。"""
        out = frame.copy()
        for d in detections:
            color = _label_color(d["label"])
            cv2.rectangle(out, (d["x1"], d["y1"]), (d["x2"], d["y2"]), color, 2)
            text = f"{d['label']} {d['confidence']:.0%}"
            (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 1)
            cv2.rectangle(out,
                          (d["x1"], d["y1"] - th - 8),
                          (d["x1"] + tw + 4, d["y1"]),
                          color, -1)
            cv2.putText(out, text,
                        (d["x1"] + 2, d["y1"] - 4),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 1, cv2.LINE_AA)
        return out

    def save_snapshot(self, frame: np.ndarray) -> str:
        """將 frame 存為 snapshots/YYYYMMDD_HHMMSS_<ms>.jpg，回傳相對路徑。"""
        ts = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
        filename = SNAPSHOT_DIR / f"{ts}.jpg"
        cv2.imwrite(str(filename), frame)
        return str(filename)

    def frame_to_jpeg(self, frame: np.ndarray) -> bytes:
        """將 numpy frame 編碼為 JPEG bytes，供 WebSocket 串流使用。"""
        _, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 75])
        return buf.tobytes()