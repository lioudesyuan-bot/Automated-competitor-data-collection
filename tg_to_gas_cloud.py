import asyncio
import sys
import os
import re
import aiohttp
from pyrogram import Client

# 1. 針對 Windows 系統的相容性修正 (本機測試用)
if sys.platform == 'win32':
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

# ================= 設定區塊 =================
API_ID = os.environ.get("TG_API_ID") 
API_HASH = os.environ.get("TG_API_HASH") 
GAS_WEBAPP_URL = "https://script.google.com/macros/s/AKfycbwUI-WC59MpTkNyCV3pSTbZydzz6jyh1EgEaN27hn3FjPUF6Xb69rwSkc-dPwJpeSES/exec"
SESSION_STRING = os.environ.get("TG_SESSION_STRING")
# 🔑 新增：必須告訴機器人要去哪個群組撈資料
TARGET_CHAT_ID = os.environ.get("TARGET_CHAT_ID") 

# 啟動前檢查環境變數是否齊全
if not all([API_ID, API_HASH, GAS_WEBAPP_URL, SESSION_STRING, TARGET_CHAT_ID]):
    print("❌ 錯誤：缺少環境變數！請檢查 API_ID, API_HASH, SESSION_STRING, GAS_WEBAPP_URL 與 TARGET_CHAT_ID。")
    sys.exit(1)

# 初始化 Userbot
app = Client(
    "my_cloud_session",
    session_string=SESSION_STRING,
    api_id=int(API_ID),
    api_hash=API_HASH,
    in_memory=True
)
# ============================================

async def main():
    print("🚀 啟動 Userbot，準備連線至 Telegram...")
    await app.start()
    
    print(f"🔍 正在進入目標群組 ({TARGET_CHAT_ID}) 往前翻找最新的 CSV 檔案...")
    
    target_message = None
    
    # 主動去撈歷史訊息 (這裡設定撈取最近 50 則，你可以視群組訊息量調高)
    async for message in app.get_chat_history(int(TARGET_CHAT_ID), limit=50):
        # 如果這則訊息有檔案
        if message.document and message.document.file_name:
            filename = message.document.file_name
            
            # 精準判斷條件
            if filename.lower().endswith('.csv') and "_assetranking_top100_tw" in filename.lower():
                # 確認發送者是機器人 (若不限發送者可拿掉這行)
                if message.from_user and message.from_user.is_bot:
                    target_message = message
                    print(f"🎯 找到了！最新符合條件的檔案是: {filename}")
                    break # 找到最新的就立刻停止翻找
    
    if not target_message:
        print("⚠️ 任務結束：在最近的訊息中，沒有找到符合條件的 CSV 檔案。")
        await app.stop()
        return

    # 開始處理找到的檔案
    filename = target_message.document.file_name
    date_match = re.match(r"^(\d{8})_", filename)
    
    if not date_match:
        print(f"❌ 錯誤：檔名 '{filename}' 開頭不符合 8 位數年月日格式。")
        await app.stop()
        return
        
    file_date_str = date_match.group(1)
    print(f"📅 解析出該 CSV 的資料日期為: {file_date_str[:4]}/{file_date_str[4:6]}/{file_date_str[6:]}")
    
    print("📥 正在從 Telegram 伺服器下載檔案內容...")
    try:
        file_io = await app.download_media(target_message, in_memory=True)
        csv_text = file_io.getvalue().decode('utf-8', errors='replace')
    except Exception as e:
        print(f"❌ 下載或解碼檔案時發生錯誤: {e}")
        await app.stop()
        return
    
    payload_text = f"FILE_DATE:{file_date_str}\n{csv_text}"
    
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
        
    print("👋 任務執行完畢，正在關閉連線...")
    await app.stop()
    print("✅ 程式正常結束。")

