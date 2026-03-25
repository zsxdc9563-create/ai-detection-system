import asyncio
import base64
import logging
from contextlib import asynccontextmanager
from typing import Any

import cv2
import numpy as np
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi import Request
from pydantic import BaseModel

from database import init_db, insert_detection, get_detections, get_stats, clear_detections, \
    get_alert_config, upsert_alert_config
from detector import Detector
from alert import maybe_send_alert

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger(__name__)

detector = Detector(model_name="yolov8n.pt", conf_threshold=0.40)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    logger.info("Database initialised.")
    yield


app = FastAPI(title="AI Detection Server", lifespan=lifespan)
templates = Jinja2Templates(directory="templates")
app.mount("/snapshots", StaticFiles(directory="snapshots"), name="snapshots")


# ── 前端頁面 ──────────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse(request=request, name="index.html")



# ── WebSocket 即時偵測 ─────────────────────────────────────────────────────────

@app.websocket("/ws/detect")
async def ws_detect(ws: WebSocket):
    """
    客戶端每幀傳送 base64 JPEG；
    Server 回傳 JSON：{ detections, annotated_frame (base64 JPEG) }
    """
    await ws.accept()
    logger.info("WebSocket connected: %s", ws.client)
    try:
        while True:
            data = await ws.receive_text()

            # 解碼 base64 → numpy frame
            try:
                raw = base64.b64decode(data)
                arr = np.frombuffer(raw, dtype=np.uint8)
                frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
                if frame is None:
                    raise ValueError("Invalid image")
            except Exception as e:
                await ws.send_json({"error": f"Frame decode failed: {e}"})
                continue

            detections = detector.detect(frame)
            annotated = detector.draw(frame, detections)

            # 儲存偵測記錄 & 可能截圖
            for d in detections:
                snapshot_path = None
                cfg = get_alert_config()
                save_snap = False
                if cfg:
                    watch = [l.strip().lower() for l in cfg["watch_labels"].split(",")]
                    if d["label"].lower() in watch:
                        save_snap = True

                if save_snap:
                    snapshot_path = detector.save_snapshot(annotated)

                insert_detection(
                    label=d["label"], confidence=d["confidence"],
                    x1=d["x1"], y1=d["y1"], x2=d["x2"], y2=d["y2"],
                    snapshot=snapshot_path
                )

                # Email 警報（non-blocking）
                asyncio.get_event_loop().run_in_executor(
                    None, maybe_send_alert, d["label"], d["confidence"], snapshot_path
                )

            annotated_b64 = base64.b64encode(detector.frame_to_jpeg(annotated)).decode()
            await ws.send_json({
                "detections": detections,
                "annotated_frame": annotated_b64
            })

    except WebSocketDisconnect:
        logger.info("WebSocket disconnected: %s", ws.client)


# ── REST API ──────────────────────────────────────────────────────────────────

@app.get("/api/detections")
def api_list_detections(limit: int = 100, label: str | None = None):
    return get_detections(limit=limit, label=label)


@app.get("/api/stats")
def api_stats():
    return get_stats()


@app.delete("/api/detections")
def api_clear():
    clear_detections()
    return {"message": "All detections cleared."}


class AlertConfigIn(BaseModel):
    recipient: str
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_user: str
    smtp_password: str
    watch_labels: str = "person"
    cooldown_sec: int = 60
    enabled: int = 1


@app.get("/api/alert-config")
def api_get_alert_config():
    cfg = get_alert_config()
    if not cfg:
        return {}
    # 不回傳明文密碼
    cfg["smtp_password"] = "********"
    return cfg


@app.post("/api/alert-config")
def api_set_alert_config(body: AlertConfigIn):
    upsert_alert_config(
        recipient=body.recipient,
        smtp_host=body.smtp_host,
        smtp_port=body.smtp_port,
        smtp_user=body.smtp_user,
        smtp_password=body.smtp_password,
        watch_labels=body.watch_labels,
        cooldown_sec=body.cooldown_sec,
        enabled=body.enabled
    )
    return {"message": "Alert config saved."}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)