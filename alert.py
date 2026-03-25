#  smtplib Email 警報（含冷卻時間、標籤過濾）
import smtplib
import time
import logging
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.image import MIMEImage
from pathlib import Path

from database import get_alert_config

logger = logging.getLogger(__name__)

# 每個標籤獨立的最後警報時間
_last_alert: dict[str, float] = {}


def _is_cooldown_ok(label: str, cooldown_sec: int) -> bool:
    last = _last_alert.get(label, 0)
    return (time.time() - last) >= cooldown_sec


def _mark_sent(label: str):
    _last_alert[label] = time.time()


def maybe_send_alert(label: str, confidence: float, snapshot_path: str | None = None) -> bool:
    """
    根據 alert_config 決定是否發送警報 Email。
    回傳 True 表示成功送出，False 表示跳過或失敗。
    """
    cfg = get_alert_config()
    if not cfg or not cfg.get("enabled"):
        return False

    # 標籤過濾
    watch = [l.strip().lower() for l in cfg["watch_labels"].split(",")]
    if label.lower() not in watch:
        return False

    # 冷卻時間
    if not _is_cooldown_ok(label, cfg["cooldown_sec"]):
        logger.debug("Alert for '%s' skipped (cooldown)", label)
        return False

    try:
        _send_email(cfg, label, confidence, snapshot_path)
        _mark_sent(label)
        logger.info("Alert sent for label='%s'", label)
        return True
    except Exception as e:
        logger.error("Failed to send alert: %s", e)
        return False


def _send_email(cfg: dict, label: str, confidence: float, snapshot_path: str | None):
    msg = MIMEMultipart("related")
    msg["Subject"] = f"[AI Detection] {label} 偵測警報"
    msg["From"] = cfg["smtp_user"]
    msg["To"] = cfg["recipient"]

    body_html = f"""
    <html><body>
    <h2 style="color:#c0392b;">⚠️ 偵測警報</h2>
    <p><strong>標籤：</strong>{label}</p>
    <p><strong>信心度：</strong>{confidence:.1%}</p>
    {"<br><img src='cid:snapshot' style='max-width:640px;border:2px solid #c0392b;border-radius:6px;'>" if snapshot_path else ""}
    </body></html>
    """
    msg.attach(MIMEText(body_html, "html", "utf-8"))

    if snapshot_path and Path(snapshot_path).exists():
        with open(snapshot_path, "rb") as f:
            img = MIMEImage(f.read())
            img.add_header("Content-ID", "<snapshot>")
            img.add_header("Content-Disposition", "inline", filename=Path(snapshot_path).name)
            msg.attach(img)

    with smtplib.SMTP(cfg["smtp_host"], cfg["smtp_port"]) as server:
        server.ehlo()
        server.starttls()
        server.login(cfg["smtp_user"], cfg["smtp_password"])
        server.sendmail(cfg["smtp_user"], cfg["recipient"], msg.as_string())