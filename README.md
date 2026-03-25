# AI Detection System

這是一個即時物件偵測系統，用攝影機拍到什麼，畫面上就會直接框出來、標上名稱和信心度。偵測到指定目標（例如人）時，還會自動發 Email 通知。

---

## 這個專案可以做什麼？

- 開啟攝影機後，畫面即時顯示偵測結果，框出物件並標示標籤與信心度
- 每筆偵測記錄會自動存進資料庫
- 偵測到指定目標時，自動截圖並寄 Email 通知（可設定冷卻時間，避免一直收信）
- 前端介面可以直接設定警報收件人、監控哪些標籤、冷卻幾秒

---

## 用了哪些技術？

| 類別 | 技術 |
|------|------|
| 後端 API | FastAPI |
| 即時串流 | WebSocket |
| AI 推論 | YOLOv8（Ultralytics） |
| 影像處理 | OpenCV |
| 資料庫 | SQLite |
| Email 通知 | Python smtplib |
| 前端 | 原生 HTML / CSS / JavaScript |

---

## 系統怎麼運作的？

```
瀏覽器（攝影機）
    │
    │  每一幀畫面轉成 base64 透過 WebSocket 傳給後端
    ▼
FastAPI 後端
    │
    ├─ YOLOv8 推論 → 畫出 Bounding Box
    ├─ 存入 SQLite（時間、標籤、信心度、座標）
    ├─ 符合條件 → 截圖 + 寄 Email
    │
    │  把標好框的畫面回傳給前端顯示
    ▼
瀏覽器（顯示結果）
```

---

## 怎麼跑起來？

### 需求
- Python 3.10 以上
- 電腦有攝影機

### 步驟

```bash
# 下載專案
git clone https://github.com/your-username/ai-detection-system.git
cd ai-detection-system

# 建立虛擬環境
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS / Linux

# 安裝套件
pip install -r requirements.txt

# 啟動
python main.py
```

開啟瀏覽器，進入 [http://localhost:8000](http://localhost:8000) 就可以用了。

---

## 專案結構

```
ai_detection/
├── main.py          # FastAPI 主程式，WebSocket 和 REST API 都在這
├── detector.py      # YOLOv8 推論、畫框、截圖
├── database.py      # SQLite，負責存偵測記錄和警報設定
├── alert.py         # Email 警報，含冷卻時間和標籤過濾
├── requirements.txt
├── detections.db    # 自動產生
├── snapshots/       # 自動產生，截圖存這裡
└── templates/
    └── index.html   # 前端頁面
```

---

## API 一覽

| 方法 | 路徑 | 說明 |
|------|------|------|
| WS | `/ws/detect` | 即時偵測（傳圖、回傳結果） |
| GET | `/api/detections` | 查詢偵測記錄 |
| DELETE | `/api/detections` | 清除所有記錄 |
| GET | `/api/stats` | 查詢統計（總數、各標籤數量） |
| GET | `/api/alert-config` | 查詢警報設定 |
| POST | `/api/alert-config` | 更新警報設定 |

---

## Email 警報設定

在前端介面填入以下資訊就可以啟用：

- 收件人 Email
- SMTP 主機（預設 `smtp.gmail.com`）
- 寄件帳號
- 應用程式密碼（Gmail 請用 App Password，不是帳號密碼）
- 要監控的標籤（例如 `person,car`）
- 冷卻時間（秒）

---

## Demo 截圖

*（截圖待補）*

---

## License

MIT