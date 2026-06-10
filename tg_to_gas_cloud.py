import asyncio
import sys
import os
import re
import aiohttp
from pyrogram import Client, filters

# 1. 針對 Windows 系統的相容性修正 (本機測試用)
if sys.platform == 'win32':
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

# ================= 設定區塊 =================
API_ID = os.environ.get("TG_API_ID") 
API_HASH = os.environ.get("TG_API_HASH") 
# GAS 網址可以直接寫死在這裡沒問題
GAS_WEBAPP_URL = "https://script.google.com/macros/s/AKfycbwUI-WC59MpTkNyCV3pSTbZydzz6jyh1EgEaN27hn3FjPUF6Xb69rwSkc-dPwJpeSES/exec"
SESSION_STRING = os.environ.get("TG_SESSION_STRING")

# 啟動前檢查環境變數是否齊全
if not all([API_ID, API_HASH, GAS_WEBAPP_URL, SESSION_STRING]):
    print("❌ 錯誤：缺少環境變數！請檢查 TG_API_ID, TG_API_HASH 與 TG_SESSION_STRING 是否都已設定。")
    sys.exit(1)

# 🔑 初始化 Userbot：這裡是最關鍵的修正！
# 必須傳入 session_string 才能讓 GitHub Actions 免驗證碼登入
app = Client(
    "my_cloud_session",
    session_string=SESSION_STRING, # <--- 繞過驗證碼的靈魂核心
    api_id=int(API_ID),
    api_hash=API_HASH,
    in_memory=True                 # <--- 雲端環境強烈建議開啟，不產生多餘實體檔案
)
# ============================================

# 監聽群組內的所有「檔案 (Document)」訊息
@app.on_message(filters.group & filters.document)
async def catch_csv_and_send_to_gas(client, message):
    
    # 確保發送這個檔案的是機器人
    if not (message.from_user and message.from_user.is_bot):
        return

    doc = message.document
    filename = doc.file_name
    
    if not filename:
        return

    # 精準判斷：副檔名為 csv 且檔名包含特定字串
    if filename.lower().endswith('.csv') and "_assetranking_top100_tw" in filename.lower():
        print("=" * 50)
        print(f"🎯 瞬間攔截到目標 CSV 檔案: {filename}")
        
        # 從檔名開頭擷取 8 位數日期
        date_match = re.match(r"^(\d{8})_", filename)
        if not date_match:
            print(f"❌ 錯誤：檔名 '{filename}' 開頭不符合 8 位數年月日格式。")
            return
        
        file_date_str = date_match.group(1)
        print(f"📅 解析出該 CSV 的資料日期為: {file_date_str[:4]}/{file_date_str[4:6]}/{file_date_str[6:]}")
        
        # 將檔案下載到「記憶體」中
        print("📥 正在從 Telegram 伺服器下載檔案內容...")
        try:
            file_io = await client.download_media(message, in_memory=True)
            # 加上 errors='replace' 防止因為特殊字元導致 decode 崩潰
            csv_text = file_io.getvalue().decode('utf-8', errors='replace')
        except Exception as e:
            print(f"❌ 下載或解碼檔案時發生錯誤: {e}")
            return
        
        # 將日期塞進第一行
        payload_text = f"FILE_DATE:{file_date_str}\n{csv_text}"
        
        # 非同步發送至 Google Apps Script
        print("🚀 正在發送至 Google 試算表...")
        try:
            async with aiohttp.ClientSession() as session:
                headers = {'Content-Type': 'text/plain; charset=utf-8'}
                async with session.post(GAS_WEBAPP_URL, data=payload_text.encode('utf-8'), headers=headers) as response:
                    response.raise_for_status() 
                    gas_res_text = await response.text()
                    print(f"🎉 Google Apps Script 回應: {gas_res_text}")
        except Exception as e:
            print(f"❌ 轉發至 GAS 時發生異常: {e}")
            
        print("=" * 50)

print("🚀 雲端 Userbot 正在啟動，開始即時監聽群組...")
app.run()
