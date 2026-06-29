# 📊 競品數據自動化採集與雲端同步系統使用說明書

本專案是一套基於 Python 爬蟲與 GitHub Actions 的自動化數據採集系統。系統能夠定期抓取**點點數據營收**、**三大遊戲金流排行榜**，以及**從 Telegram 獲取金好運 CSV 資料**，並自動將數據同步寫入至指定的 Google 試算表（透過 Google Apps Script 雲端對接）。

---

## 📂 系統架構與檔案清單

專案核心目錄結構如下：
* **[diandian.py](file:///c:/Users/lioudesyuan/Downloads/--main/--main/diandian.py)**：點點數據（diandian.com）營收圖表 Canvas 滑動爬取與同步腳本。
* **[LeaderBoard26-5-19.py](file:///c:/Users/lioudesyuan/Downloads/--main/--main/LeaderBoard26-5-19.py)**：老子有錢、滿貫大亨、包你發三大金流排行爬取與同步腳本。
* **[tg_to_gas_cloud.py](file:///c:/Users/lioudesyuan/Downloads/--main/--main/tg_to_gas_cloud.py)**：Telegram Bot 檔案撈取並同步金好運 CSV 資料至雲端腳本。
* **`.github/workflows/`**：GitHub Actions 自動化排程設定檔。
  * `diandian_scraper.yml`：點點數據爬蟲定時任務。
  * `run_crawler.yml`：金流排行榜爬蟲定時任務。
  * `run_cloud_bot.yml`：Telegram 機器人資料撈取定時任務。

---

## 🛠️ 自動化模組說明

### 1. 點點數據營收爬蟲 (`diandian.py`)
* **主要功能**：
  * 使用 **Playwright** 模擬瀏覽器登入點點數據網站。
  * 跳轉至指定遊戲收入量頁面（預設為「金好運」的收入對比圖表）。
  * 偵測並自動清除畫面上的廣告與彈窗遮罩。
  * 模擬真人滾動網頁載入圖表，定位核心的 **Canvas** 趨勢圖表。
  * 藉由**模擬滑鼠 Hover 動作**，在 Canvas 上以步長滑動，即時解析彈出的 Tooltip 數據點，精準撈取各日期的營收數值。
  * 將營收美金值乘以 30（估算台幣值），儲存為 Excel 檔案並寫入 `./data/diandian_downloaded.xlsx`。
  * 發送 JSON 格式請求至 Google Web App 寫入雲端試算表。

### 2. 金流排行榜爬蟲 (`LeaderBoard26-5-19.py`)
* **主要功能**：
  * 使用 **Selenium (Chrome headless)** 模擬瀏覽器爬取：
    * **老子有錢**：爬取前 100 名玩家的贏分資料（URL: `https://www.08online.com/pc/activityRank?tab=3`）。
    * **滿貫大亨**：自動點擊分頁，爬取前 20 名玩家的贏分資料（URL: `https://www.gametower.com.tw/Games/tmd/rank/index.aspx?fc=1#rank`）。
  * 使用 **Requests** 直接呼叫 API 爬取：
    * **包你發**：取得最新 JSON 排行榜數據（前 100 名玩家贏分）。
  * 打包三大遊戲排行數據，將名單與數值傳送至 Google Apps Script。

### 3. Telegram 金好運 CSV 同步機器人 (`tg_to_gas_cloud.py`)
* **主要功能**：
  * 利用 Telegram Bot  撈取最近收到的訊息。
  * 尋找副檔名為 `.csv` 且檔名包含 `_assetranking_top100_tw` 的金好運排行榜檔案。
  * 透過正則表達式，自動從檔名開頭解析 **8 位數日期**（例如 `20260520_...csv` ➔ `2026/05/20`）。
  * 下載 CSV 檔案，將解析出的日期標記（`FILE_DATE:YYYYMMDD`）拼接到 CSV 最前行，以 Plain Text (UTF-8) 格式發送給 Google Apps Script。

---

## 💻 本地執行指南

若您想在自己的電腦（Windows/macOS）上執行此套系統，請參照以下步驟設定環境：

### 步驟 1：安裝 Python 環境
請確保電腦中已安裝 Python 3.10 以上版本。

### 步驟 2：安裝必要依賴套件
打開終端機（CMD 或 PowerShell），切換至專案根目錄，執行以下指令安裝套件：
```bash
pip install pandas openpyxl requests playwright selenium webdriver-manager gspread oauth2client
```

安裝完成後，必須初始化 Playwright 的瀏覽器核心：
```bash
playwright install chromium
```

### 步驟 3：設定本地環境變數
為了確保腳本能夠正常執行，您需要在作業系統中設定環境變數，或是在執行腳本前在終端機臨時導入：

#### Windows (PowerShell):
```powershell
$env:DIANDIAN_USERNAME="點點帳號"
$env:DIANDIAN_PASSWORD="點點密碼"
$env:GOOGLE_WEB_APP_URL="點點的GAS網頁應用程式網址"
$env:GAS_WEBAPP_URL="資產100的GAS網頁應用程式網址"
$env:TG_API_ID="申請的API_ID"
$env:TG_API_HASH="申請的API_HASH"
$env:TG_SESSION_STRING="使用簡報提供的程式碼提取SESSION_STRING"
```

#### macOS / Linux:
```bash
export DIANDIAN_USERNAME="點點帳號"
export DIANDIAN_PASSWORD="點點密碼"
export GOOGLE_WEB_APP_URL="點點的GAS網頁應用程式網址"
export GAS_WEBAPP_URL="資產100的GAS網頁應用程式網址"
export TG_API_ID="申請的API_ID"
export TG_API_HASH="申請的API_HASH"
export TG_SESSION_STRING="使用簡報提供的程式碼提取SESSION_STRING"
       


```

### 步驟 4：執行腳本
* 執行點點數據爬蟲：
  ```bash
  python diandian.py
  ```
* 執行金流排行榜爬蟲：
  ```bash
  python LeaderBoard26-5-19.py
  ```
* 執行 Telegram CSV 同步：
  ```bash
  python tg_to_gas_cloud.py
  ```

---

## 🔑 點點數據 Cookie 登入機制

由於點點數據網站有時會觸發**「圖形驗證碼/滑塊驗證」**，這會導致部署在 GitHub Actions 的無頭瀏覽器（Headless Chrome）因無法手動滑動而登入失敗。

為了根除此問題，系統設計了 **Cookie 注入免密機制**：

### 本地獲取 Cookie 步驟：
1. 本地執行 `diandian.py` 時，若偵測到未登入，系統會自動在終端機輸出提示。
2. 只要您在本地端成功登入過一次，系統便會自動將最新的登入憑證存為 `./data/diandian_cookies.json`。
3. 下次執行時，只要此檔案存在，系統就會自動注入 Cookie 實現免密登入，跳過滑塊驗證。

> [!TIP]
> **雲端部署防錯**：您可以將本地產出的 `diandian_cookies.json` 內容，整份複製並貼入 GitHub Secrets 的 `DIANDIAN_COOKIES_JSON` 中。GitHub Actions 執行時會優先將該 Secret 寫入執行快取，進而保障雲端自動化流程 100% 成功。

---

## 🚀 GitHub Actions 雲端自動化設定

本專案已配置 GitHub Actions可啟用定時執行。

### 1. 配置 GitHub Secrets
下列為各密鑰，如需修改請前往您的 GitHub 專案網頁 ➔ Settings ➔ Secrets and variables ➔ Actions：

| Secret 名稱 | 說明 | 適用腳本 |
| :--- | :--- | :--- |
| `GAS_WEBAPP_URL` | 接收排行數據與 Telegram CSV 的 Google Apps Script 網頁應用程式 URL | `LeaderBoard26-5-19.py`, `tg_to_gas_cloud.py` |
| `GOOGLE_WEB_APP_URL` | 接收點點數據營收的 Google Apps Script 網頁應用程式 URL | `diandian.py` |
| `DIANDIAN_USERNAME` | 點點數據帳號 | `diandian.py` |
| `DIANDIAN_PASSWORD` | 點點數據密碼 | `diandian.py` |
| `DIANDIAN_COOKIES_JSON` | 本地產出的 `diandian_cookies.json` 內容 (文字格式) | `diandian.py` (強烈推薦配置) |
| `TG_API_ID` | 申請bot產生的API_ID | `tg_to_gas_cloud.py` |
| `TG_API_HASH` | 申請bot產生的API_HASH | `tg_to_gas_cloud.py` |
| `TG_SESSION_STRING` | 使用簡報提供的程式碼提取SESSION_STRING | `tg_to_gas_cloud.py` |

---

### 2. 排程時間與手動執行

系統設定的自動執行時間如下（採用國際標準 UTC 時間，已換算為台灣時間）（延遲約12-16小時）：

* **Telegram 金好運 CSV 同步** (`run_cloud_bot.yml`)
  * **排程時間**：每週二 晚上 18:12（UTC 10:12）
  * **手動觸發**：支援在 GitHub Actions 頁面手動點擊「Run workflow」立即撈取。
* **點點數據營收爬蟲** (`diandian_scraper.yml`)
  * **排程時間**：每週二 晚上 18:14（UTC 10:14）
  * **手動觸發**：支援手動執行。執行結束後會保留 7 天的 `diandian-runtime-data`（包含生成的 cookie 與備份 excel）供排錯下載。
* **金流排行榜爬蟲** (`run_crawler.yml`)
  * **排程時間**：每週二 晚上 18:21（UTC 10:21）
  * **手動觸發**：支援手動執行。

> [!NOTE]
> **如何修改定時排程？**
> 請直接修改 `.github/workflows/` 下對應的 `.yml` 檔案中的 `cron` 設定。例如將 `cron: '14 10 * * 2'` 改為您期望的 UTC 時間（台灣時間需減去 8 小時）。

---

## 📡 Google Apps Script (GAS) 接收端配置與部署

本專案已連接部署所需的 Google Apps Script (GAS) 程式碼。如需更改請在目標 Google 試算表中點擊「擴充功能」➔「Apps Script」，部署為「網頁應用程式 (Web App)」即可(獲得的連結更新配置於GitHub Secrets)。

### 1. 點點數據接收端代碼 (營收對比)
* * **API 網址對應 Secret**：`GOOGLE_WEB_APP_URL`
* **工作表結構與功能**：
  * **寫入「每日營收」**：會自動對齊日期與遊戲欄位，寫入後按日期遞增排序。
  * **自動週/月智慧結算**：程式會自動統計週營收及月營收，並更新至 **「每週營收」** 與 **「每月營收」** 工作表（歷史週月數據不更動）。
  * **資料傳遞格式**：
  * **Content-Type**: `application/json`
  * **JSON 格式**:
    ```json
    {
      "headers": ["日期", "遊戲A", "遊戲B"],
      "rows": [
        ["2026/05/19", 150000, 80000],
        ["2026/05/20", 160000, 85000]
      ]
    }
    ```

### 2. 排行榜與 Telegram CSV 接收端代碼 (資產100)
* * **API 網址對應 Secret**：`GAS_WEBAPP_URL`
* **工作表結構與功能**：
  * 支援雙格式相容接收（ JSON 或 CSV 文字）。
  * **處理 JSON (三大娛樂城排行榜)**：接收來自 `LeaderBoard26-5-19.py` 的資料。以執行當天日期為主，計算**商人水位**及**玩家水位**，寫入到工作表 **「更新水位」**、**「商人水位」**與 **「玩家水位」** 中。
  * **處理 CSV (金好運 TOP100 資產排行)**：接收來自 `tg_to_gas_cloud.py` 的 Telegram CSV 文字流。若第一行以 `FILE_DATE:YYYYMMDD` 開頭，則解析出對應的歷史數據日期（備援為今日日期）。計算 CSV 檔案內的前 20 名資產加總（商人水位）與 21-100 名加總（玩家水位），寫入 **「商人水位」** 與 **「玩家水位」** 的 **金好運** 欄位中。
* **資料傳遞格式**：
  * **A. JSON 排行榜格式 (Content-Type: `application/json`)**：
    ```json
    {
      "n1_Name": ["玩家1", "玩家2"],
      "n1_Value": ["1000", "800"],
      "n2_Name": ["玩家A", "玩家B"],
      "n2_Value": [5000, 4000],
      "n3_Name": ["玩家X", "玩家Y"],
      "n3_Value": [9000, 7000]
    }
    ```
  * **B. Telegram CSV 格式 (Content-Type: `text/plain`)**：
    ```text
    FILE_DATE:20260520
    排名,角色名稱,資產
    1,玩家甲,999999
    2,玩家乙,888888
    ```

---

## 🔍 常見問題與排錯 (Troubleshooting)

### Q1: 點點數據爬蟲在 GitHub Actions 執行時報錯 "GitHub Actions 登入失敗：需要手動驗證滑塊"
* **原因**：點點數據網站偵測到異常流量，觸發了圖形驗證碼，無頭瀏覽器無法自動通過。
* **解決方法**：
  1. 在您的本地電腦上配置好 Python 環境與依賴套件。
  2. 在本地運行一次 `python diandian.py`。
  3. 若終端機提示需要登入，腳本會模擬登入（或您可手動協助）。
  4. 登入成功後，本地的 `./data/` 資料夾下會產生 `diandian_cookies.json`。
  5. 打開該檔案，複製全部內容，並貼到 GitHub 專案的 `DIANDIAN_COOKIES_JSON` Secret 中。
  6. 重新執行 GitHub 工作流即可成功。

### Q2: Telegram 機器人顯示 "最近的 Telegram 紀錄中沒有發現符合的金好運 CSV 檔案"
* **原因**：
  1. 機器人最近 24 小時內沒有收到符合命名規則的檔案。
  2. 檔案名稱格式不對，必須是 `.csv` 結尾且檔名包含 `_assetranking_top100_tw`（例如：`20260520_assetranking_top100_tw.csv`）。
  3. `getUpdates` 僅能撈取快取訊息，若時間過長，快取會被 Telegram 清除。
* **解決方法**：請重新將合格的 CSV 檔案傳送給您的 Telegram 機器人，然後手動觸發 `run_cloud_bot.yml` 工作流。

### Q3: 本地執行排行榜爬蟲時卡在 "正在載入 Selenium 模組..."
* **原因**：這通常與防毒軟體攔截 Chrome 驅動程式，或 Python 3.13 以上版本的 Selenium 相容性問題有關。
* **解決方法**：
  1. 請確保本地電腦已安裝最新版 Google Chrome 瀏覽器。
  2. 檢查防毒軟體，確認未攔截 Python 呼叫的 chromedriver.exe。
  3. 若持續失敗，建議使用 Python 3.10 或 3.12 執行此指令。
