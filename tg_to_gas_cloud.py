import asyncio
import sys
import os
import re
import aiohttp


# 2. 🔑 核心解法：在 import pyrogram 之前，手動建立並設定好 Event Loop！
loop = asyncio.new_event_loop()
asyncio.set_event_loop(loop)

# 3. 此時系統已經有 loop 了，現在 import 就絕對不會報錯！
from pyrogram import Client, enums

# ================= 設定區塊 (環境變數版) =================
# 使用 os.getenv 來讀取系統中的環境變數
API_ID = os.getenv("TG_API_ID")
API_HASH = os.getenv("TG_API_HASH")
GAS_WEBAPP_URL = os.getenv("GAS_WEBAPP_URL")
SESSION_STRING = os.getenv("TG_SESSION_STRING")

# 啟動前嚴格檢查：只要有一個變數沒抓到，就停止執行並報錯
if not all([API_ID, API_HASH, GAS_WEBAPP_URL, SESSION_STRING]):
    print("❌ 錯誤：缺少環境變數！")
    print("請確保你已經設定了以下環境變數：")
    print("- TG_API_ID")
    print("- TG_API_HASH")
    print("- GAS_WEBAPP_URL")
    print("- TG_SESSION_STRING")
    sys.exit(1) # 中止程式
# =========================================================

# 初始化 Userbot

# ============================================

async def main():


    app = Client(
        "my_cloud_session",
        session_string=SESSION_STRING,
        api_id=int(API_ID),
        api_hash=API_HASH,
        in_memory=True
        )
    
    
    print("🚀 啟動 Userbot，準備連線至 Telegram...")
    await app.start()
    
    print("🔍 正在掃描你加入的所有對話與群組...")
    target_message = None
    
    # 1. 遍歷帳號內所有的對話 (Dialogs)
    async for dialog in app.get_dialogs():
        
        # 2. 判斷該對話是否為「群組」或「超級群組」
        if dialog.chat.type in [enums.ChatType.GROUP, enums.ChatType.SUPERGROUP]:
            group_name = dialog.chat.title
            
            try:
                # 3. 在該群組撈取最近 30 則訊息
                async for message in app.get_chat_history(dialog.chat.id, limit=30):
                    if message.document and message.document.file_name:
                        filename = message.document.file_name
                        
                        # 4. 精準判斷條件
                        if filename.lower().endswith('.csv') and "_assetranking_top100_tw" in filename.lower():
                            if message.from_user and message.from_user.is_bot:
                                target_message = message
                                print(f"🎯 找到了！在群組【{group_name}】攔截到最新檔案: {filename}")
                                break # 找到檔案，跳出歷史訊息迴圈
                
                # 如果已經找到了，就直接跳出所有群組的巡邏迴圈，不再往下找
                if target_message:
                    break
                    
                # 🛡️ 防封鎖機制：每查完一個群組休息 0.5 秒，避免觸發 Telegram API 頻率限制
                await asyncio.sleep(0.5)
                
            except Exception as e:
                print(f"⚠️ 無法讀取群組【{group_name}】的訊息: {e}")

    # 如果所有群組都翻遍了還是沒有
    if not target_message:
        print("⚠️ 任務結束：掃描了所有群組，近期訊息中皆未找到符合條件的 CSV 檔案。")
        await app.stop()
        return

    # ================= 檔案處理與上傳區塊 =================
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

if __name__ == "__main__":
    asyncio.run(main())
    
