import os
import sys
import json
import time
import re
import requests
from datetime import datetime
import pandas as pd
from playwright.sync_api import sync_playwright

# 設定標準輸出/錯誤編碼為 UTF-8，避免編碼錯誤
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

# =====================================================================
# 【核心參數設定區 - 已針對 GitHub 雲端環境優化】
# =====================================================================
TARGET_URL = "https://app.diandian.com/app/y21ulud2xzvwrh1/ios-income?market=1&country=125&id=1267732467&n=%E9%87%91%E5%A5%BD%E9%81%8B" 

# 📂 將路徑改為當前執行目錄下的資料夾，避免 Windows 絕對路徑報錯
BASE_DIR = os.path.abspath("./data")
os.makedirs(BASE_DIR, exist_ok=True)

COOKIE_FILE = os.path.join(BASE_DIR, "diandian_cookies.json")
DOWNLOAD_DIR = BASE_DIR

# 🖥️ 【GitHub 環境必須為 True】
HEADLESS_MODE = True

# 🔑 自動登入帳密（優先從環境變數讀取，保護資安）
DIANDIAN_USERNAME = os.getenv("DIANDIAN_USERNAME")
DIANDIAN_PASSWORD = os.getenv("DIANDIAN_PASSWORD")

# =====================================================================
# 【真人模擬與輔助工具】
# =====================================================================
def close_ad_popups(page):
    """ 🧹 [廣告與彈窗清除] """
    print("🧹 [廣告清除] 正在檢測並自動清除網頁遮罩、廣告與彈出視窗...")
    try:
        page.evaluate("""() => {
            const detailTipsClose = document.querySelector('.app-detail-tips-close, .app-detail-tips-close i');
            if (detailTipsClose) { detailTipsClose.click(); }
            
            const closeTextSelectors = ['我知道了', '关闭', '關閉', 'close'];
            const elements = document.querySelectorAll('button, span, a, div, i');
            for (let el of elements) {
                if (el.innerText && closeTextSelectors.includes(el.innerText.trim())) {
                    const rect = el.getBoundingClientRect();
                    if (rect.width > 0 && rect.height > 0) { el.click(); }
                }
            }
            
            const iconCloseClasses = ['.el-dialog__close', '.el-icon-close', '[class*="close-btn"]', '[class*="tips-close"]'];
            iconCloseClasses.forEach(cls => {
                const icons = document.querySelectorAll(cls);
                icons.forEach(icon => {
                    const rect = icon.getBoundingClientRect();
                    if (rect.width > 0 && rect.height > 0) { icon.click(); }
                });
            });
            
            const masks = document.querySelectorAll('.app-detail-tips-mask, .app-detail-tips, [class*="tips-mask"], .v-modal, .el-dialog__wrapper, [class*="dialog-mask"], [class*="modal-mask"]');
            masks.forEach(el => {
                const hasPassword = el.querySelector('input[type="password"]');
                const hasLoginInput = el.querySelector('input[placeholder*="手机"], input[placeholder*="邮箱"], input[placeholder*="账号"], input[placeholder*="用户名"]');
                if (hasPassword || hasLoginInput) { return; }
                el.style.display = 'none';
                el.style.pointerEvents = 'none';
            });
        }""")
        print("✅ [廣告清除] 遮罩與廣告清除完畢。")
    except Exception as e:
        print(f"⚠️ [廣告清除] 清除遮罩時發生非致命錯誤: {e}")

def simulate_human_scrolling(page):
    """ 📋 [真人模擬滾動] """
    print("📋 [真人模擬] 正在模擬真人平滑滾動瀏覽頁面以加載圖表...")
    try:
        for i in range(3):
            scroll_y = (i + 1) * 250
            page.evaluate(f"window.scrollTo({{top: {scroll_y}, behavior: 'smooth'}})")
            page.wait_for_timeout(1500)
        page.evaluate("window.scrollTo({top: 0, behavior: 'smooth'})")
        page.wait_for_timeout(1500)
        print("✅ [真人模擬] 頁面瀏覽加載完成。")
    except Exception as e:
        print(f"⚠️ [真人模擬] 模擬滾動瀏覽時發生非致命錯誤: {e}")

def check_and_ensure_login(page, context):
    """ 🔑 [登入防護與 Cookie 同步機制] """
    print("🔍 正在檢測登入狀態...")
    close_ad_popups(page)
    page.wait_for_timeout(3000)
    
    current_url = page.url
    is_login_page = "login" in current_url.lower() or "register" in current_url.lower()
    
    has_login_indicator = page.evaluate("""() => {
        const textToFind = ['登录/注册', '登錄/註冊', '登录', '登錄', '立即登录', '立即登錄'];
        const elements = Array.from(document.querySelectorAll('button, span, a, div, li'));
        for (let el of elements) {
            if (el.innerText && textToFind.includes(el.innerText.trim())) { return true; }
        }
        return document.body.innerText.includes('登录后可查看') || document.body.innerText.includes('登錄後可查看');
    }""")
    
    if is_login_page or has_login_indicator:
        print("\n⚠️ 【偵測到尚未登入！】已開啟自動登入輔助模式...")
        
        if not is_login_page:
            print("🚀 正在跳轉至專用登入頁面...")
            try:
                page.goto("https://app.diandian.com/login", wait_until="domcontentloaded")
                page.wait_for_timeout(3000)
                is_login_page = "login" in page.url.lower() or "register" in page.url.lower()
            except Exception as e:
                print(f"⚠️ 跳轉至登入頁時發生錯誤: {e}")
                
        close_ad_popups(page)
        
        if DIANDIAN_USERNAME and DIANDIAN_PASSWORD:
            print("🤖 已配置自動登入帳密，正在模擬真人輸入登入資訊...")
            try:
                tab_selectors = ["text=邮箱", "text=密码登录", "text=账号登录", "text=密码", "text=账号"]
                pwd_login_tab = None
                for t_sel in tab_selectors:
                    try:
                        loc = page.locator(t_sel).first
                        loc.wait_for(state="visible", timeout=2000)
                        pwd_login_tab = loc
                        break
                    except Exception:
                        continue
                
                if pwd_login_tab:
                    pwd_login_tab.click(force=True)
                    page.wait_for_timeout(1000)
                
                page.locator("input").first.wait_for(state="visible", timeout=6000)
                
                username_selectors = ["input[placeholder*='手机']", "input[placeholder*='邮箱']", "input[placeholder*='账号']", "input[placeholder*='用户名']", "input[type='text']"]
                username_input = None
                for selector in username_selectors:
                    try:
                        loc = page.locator(selector).first
                        if loc.is_visible():
                            username_input = loc
                            break
                    except Exception:
                        continue
                
                password_selectors = ["input[type='password']", "input[placeholder*='密码']"]
                password_input = None
                for selector in password_selectors:
                    try:
                        loc = page.locator(selector).first
                        if loc.is_visible():
                            password_input = loc
                            break
                    except Exception:
                        continue
                
                if username_input and password_input:
                    username_input.click(force=True)
                    username_input.fill("")
                    username_input.type(DIANDIAN_USERNAME, delay=100)
                    page.wait_for_timeout(500)
                    
                    password_input.click(force=True)
                    password_input.fill("")
                    password_input.type(DIANDIAN_PASSWORD, delay=100)
                    page.wait_for_timeout(800)
                    
                    try:
                        checkbox = page.locator("input[type='checkbox']").first
                        if checkbox.is_visible() and not checkbox.is_checked():
                            checkbox.click(force=True)
                    except Exception: pass
                        
                    try:
                        agreement_text = page.locator("text=已閱讀並同意, text=已閱讀並同意, text=同意, text=服務協議").first
                        if agreement_text.is_visible(): agreement_text.click(force=True)
                    except Exception: pass
                    
                    login_btn_selectors = ["button:has-text('登录')", "button:has-text('登錄')", ".el-button--primary", "button"]
                    login_btn = None
                    for selector in login_btn_selectors:
                        try:
                            loc = page.locator(selector).first
                            if loc.is_visible() and ("登" in loc.inner_text() or "Login" in loc.inner_text()):
                                login_btn = loc
                                break
                        except Exception:
                            continue
                    
                    if not login_btn:
                        login_btn = page.locator("text=登录, text=登錄").first
                    
                    if login_btn and login_btn.is_visible():
                        login_btn.click(force=True)
                        print("🚀 自動點擊登入按鈕完成！")
                        page.wait_for_timeout(5000)
                else:
                    print("⚠️ 未能鎖定輸入框。")
            except Exception as e:
                print(f"⚠️ 真人模擬輸入失敗: {e}")
        
        # ──> 📌 GitHub Actions 專用防呆（移除 input() 阻塞阻斷）
        print("⏳ [GitHub 雲端模式] 正在驗證登入結果與重新導向...")
        page.wait_for_timeout(5000)
        
        has_login_indicator_now = page.evaluate("""() => {
            const textToFind = ['登录/注册', '登錄/註冊', '登录', '登錄', '立即登录', '立即登錄'];
            const elements = Array.from(document.querySelectorAll('button, span, a, div, li'));
            for (let el of elements) {
                if (el.innerText && textToFind.includes(el.innerText.trim())) { return true; }
            }
            return document.body.innerText.includes('登录后可查看') || document.body.innerText.includes('登錄後可查看');
        }""")
        
        if has_login_indicator_now:
            print("\n❌ 錯誤：後台自動登入失敗！系統可能觸發了「圖形驗證碼/驗證滑塊」。")
            print("💡 請在本地端執行此指令更新 Cookie 後，將新的 Cookie 貼入 GitHub Secrets 中。\n")
            raise RuntimeError("GitHub Actions 登入失敗：需要手動驗證滑塊。")
        else:
            print("✅ 後台登入成功！")
            
        # 儲存最新登入憑證 (Cookie)
        print("💾 正在儲存最新免密碼登入 Cookie...")
        cookies = context.cookies()
        with open(COOKIE_FILE, "w", encoding="utf-8") as f:
            json.dump(cookies, f, indent=4, ensure_ascii=False)
        print(f"✅ Cookie 憑證保存完成：{COOKIE_FILE}")
        
        print("🚀 重新跳轉回目標數據頁面...")
        page.goto(TARGET_URL, wait_until="domcontentloaded")
        page.wait_for_timeout(5000)
    else:
        print("✅ 登入狀態檢測通過，已是登入狀態！")


# =====================================================================
# 【核心爬蟲 - Canvas 圖表 Hover 數據爬取】
# =====================================================================
def run_web_scraper_and_force_download():
    """ 🖱️ [Canvas Hover 爬取主程式] """
    print(f"\n[{datetime.now()}] 🔄 正在載入本地 Cookie 並啟動瀏覽器...")
    
    # 💡 優先從 GitHub Actions 傳入的環境變數讀取外部傳入的 Cookie
    env_cookies = os.getenv("DIANDIAN_COOKIES_JSON")
    if env_cookies:
        try:
            with open(COOKIE_FILE, "w", encoding="utf-8") as f:
                f.write(env_cookies)
            print("🍪 成功自 GitHub Secrets 寫入 Cookie 憑證快取。")
        except Exception as e:
            print(f"⚠️ 寫入環境變數 Cookie 失敗: {e}")

    cookies = []
    if os.path.exists(COOKIE_FILE):
        try:
            with open(COOKIE_FILE, "r", encoding="utf-8") as f:
                cookies = json.load(f)
            print("🍪 成功讀取本地 Cookie 憑證。")
        except Exception as e:
            print(f"⚠️ 讀取 Cookie 失敗: {e}")

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=HEADLESS_MODE,
            args=[
                '--disable-http2',
                '--disable-dev-shm-usage',
                '--no-sandbox',
                '--disable-setuid-sandbox'
            ]
        ) 
        
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            extra_http_headers={
                "Accept-Language": "zh-TW,zh;q=0.9,en-US;q=0.8,en;q=0.7",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7"
            }
        )
        
        if cookies:
            cleaned_cookies = []
            for cookie in cookies:
                if "sameSite" in cookie:
                    if cookie["sameSite"] not in ["Strict", "Lax", "None"]:
                        del cookie["sameSite"]
                cleaned_cookies.append(cookie)
            try:
                context.add_cookies(cleaned_cookies)
                print("✅ 免密碼 Cookie 憑證注入成功！")
            except Exception as e:
                print(f"⚠️ Cookie 注入時發生非致命錯誤: {e}")
            
        page = context.new_page()
        page.set_viewport_size({"width": 1440, "height": 900})

       
        # 請求攔截器（屏蔽廣告、追蹤器與字型檔，解決 CORS 與加載錯誤）
        def block_unnecessary_requests(route):
            request = route.request
            resource_type = request.resource_type
            url = request.url.lower()
            
            # 1. 屏蔽字型檔（避免 static.diandian.com 字型報錯）
            if resource_type == "font" or url.endswith((".woff2", ".woff", ".ttf")):
                route.abort()
                return
                
            # 2. 屏蔽第三方廣告與追蹤腳本（LinkedIn, Google Analytics 等）
            black_list = [
                "googletagmanager.com",
                "google-analytics.com",
                "linkedin.com",
                "px.ads.linkedin.com",
                "doubleclick.net"
            ]
            if any(domain in url for domain in black_list):
                route.abort()
                return
                
            # 放行正常請求
            route.continue_()

        # 啟動網頁層級的路由攔截
        page.route("**/*", block_unnecessary_requests)
       
        
        page.on("console", lambda msg: print(f"[Page Console] {msg.type}: {msg.text}") if msg.type in ["error", "warning"] or "input" in msg.text.lower() else None)
        page.on("pageerror", lambda err: print(f"[Page Error] {err}"))
        
        max_page_load_retries = 3
        page_loaded = False
        
        for attempt in range(max_page_load_retries):
            print(f"\n🌐 正在打開目標網頁 (嘗試 {attempt+1}/{max_page_load_retries}): {TARGET_URL}")
            try:
                page.goto(TARGET_URL, wait_until="domcontentloaded", timeout=45000)
                print("⏳ 正在等待網頁加載...")
                try: page.locator(".spinner").wait_for(state="hidden", timeout=15000)
                except Exception: pass
                try: page.locator(".el-loading-mask").wait_for(state="hidden", timeout=10000)
                except Exception: pass
                
                page.wait_for_timeout(2000)
                
                spinner_visible = False
                try: spinner_visible = page.locator(".spinner").is_visible()
                except Exception: pass
                
                if spinner_visible:
                    print("⚠️ 偵測到加載遮罩，重新整理網頁...")
                    continue
                
                page_loaded = True
                print("✅ 網頁加載完畢。")
                break
            except Exception as e:
                print(f"⚠️ 開啟頁面或等待加載時發生錯誤: {e}")
                if attempt < max_page_load_retries - 1:
                    page.wait_for_timeout(3000)
                    
        if not page_loaded:
            print("⚠️ 警告：網頁未完全加載。")
            
        try:
            check_and_ensure_login(page, context)
        except Exception as e:
            print(f"❌ 登入防護模組異常: {e}")
            
        close_ad_popups(page)
        page.wait_for_timeout(2000)
        simulate_human_scrolling(page)
        close_ad_popups(page)
        page.wait_for_timeout(2000)

        try:
            print("🔍 正在定位主要趨勢圖 Canvas...")
            main_canvas = None
            
            for retry in range(30):
                canvas_count = page.locator("canvas").count()
                for idx in range(canvas_count):
                    try:
                        loc = page.locator("canvas").nth(idx)
                        box = loc.bounding_box()
                        if box and box['width'] > 500:
                            main_canvas = loc
                            print(f"✅ 成功鎖定 Canvas #{idx}: w={box['width']}, h={box['height']}")
                            break
                    except Exception:
                        continue
                if main_canvas: break
                page.wait_for_timeout(1000)
                
            if not main_canvas:
                print("❌ 錯誤：未能定位到大型 Canvas 圖表元素！")
                browser.close()
                return False
                
            main_canvas.scroll_into_view_if_needed()
            page.wait_for_timeout(1000)
            
            box = main_canvas.bounding_box()
            width = box['width']
            height = box['height']
            
            start_x_rel = 100  
            end_x_rel = width - 2  
            y_rel = height / 2
            
            print(f"🖱️ 開始 hover 滑動數據點：從 X={start_x_rel} 到 X={end_x_rel}")
            scraped_data_points = {}
            
            step = 12
            for x_rel in range(int(start_x_rel), int(end_x_rel), step):
                close_ad_popups(page)
                main_canvas.hover(position={"x": x_rel, "y": y_rel}, force=True)
                page.wait_for_timeout(80)
                
                tooltip_data = page.evaluate("""() => {
                    const divs = Array.from(document.querySelectorAll('div'));
                    const activeTooltips = divs.filter(d => {
                        const style = d.getAttribute('style') || '';
                        const isAbsolute = style.includes('position: absolute') || style.includes('position:absolute');
                        const isVisible = d.offsetWidth > 0 && d.offsetHeight > 0;
                        const text = d.innerText || '';
                        const hasDate = /\\d{4}[-/]\\d{2}[-/]\\d{2}/.test(text) || /\\d{2}[-/]\\d{2}/.test(text);
                        const hasNumbers = /\\d+/.test(text);
                        return isAbsolute && isVisible && (hasDate || hasNumbers);
                    });
                    return activeTooltips.length > 0 ? activeTooltips.map(el => el.innerText.trim())[0] : null;
                }""")
                
                if tooltip_data:
                    lines = [line.strip() for line in tooltip_data.split('\n') if line.strip()]
                    if len(lines) >= 2:
                        date_line = next((l for l in lines if any(char.isdigit() for char in l) and ('-' in l or '/' in l)), None)
                        if date_line and date_line not in scraped_data_points:
                            scraped_data_points[date_line] = lines
                            print(f"📊 [滑動抓取] 成功擷取數據點 [{date_line}]")
            
            print(f"\n🎉 數據 hover 抓取完畢！共取得 {len(scraped_data_points)} 個日期的數據。")
            browser.close()
            
            if not scraped_data_points:
                print("❌ 錯誤：未抓取到任何有效的圖表數據點。")
                return False
                
            records = []
            all_games = set()
            
            for date_line, lines in scraped_data_points.items():
                date_match = re.search(r'(\d{4}-\d{2}-\d{2})', date_line)
                if not date_match:
                    date_match = re.search(r'(\d{2}-\d{2})', date_line)
                    if date_match: date_str = f"2026-{date_match.group(1)}"
                    else: continue
                else:
                    date_str = date_match.group(1)
                    
                record = {'日期': date_str}
                
                i = 1
                while i < len(lines) - 1:
                    name = lines[i].strip()
                    val_str = lines[i+1].strip()
                    clean_val_str = val_str.replace(',', '').replace('$', '').strip()
                    
                    try:
                        val = float(clean_val_str)
                        is_numeric = True
                    except ValueError:
                        is_numeric = False
                        
                    if is_numeric:
                        if name not in ['合计', '合集', '总收入($)', '总收入', '總收入', '合計']:
                            record[name] = int(round(val * 30))
                            all_games.add(name)
                        i += 2
                    else:
                        i += 1
                records.append(record)
                
            df_new = pd.DataFrame(records)
            for g in all_games:
                if g not in df_new.columns: df_new[g] = 0
            df_new.fillna(0, inplace=True)
            
            df_new['日期'] = pd.to_datetime(df_new['日期'])
            df_new = df_new.sort_values('日期').reset_index(drop=True)
            df_new['日期'] = df_new['日期'].dt.strftime('%Y-%m-%d')
            
            final_target = os.path.join(DOWNLOAD_DIR, "diandian_downloaded.xlsx")
            if os.path.exists(final_target):
                os.remove(final_target)
                
            df_new.to_excel(final_target, index=False)
            print(f"✅ 檔案成功就位（Hover 爬取轉換）：{final_target}")
            return True
            
        except Exception as e:
            print(f"❌ 自動化 Hover 抓取流程失敗: {e}")
            browser.close()
            return False


# =====================================================================
# 【資料分析與週報生成區】
# =====================================================================
def send_data_to_web_app(df_new):
    """ 🌐 [標準穿透版] """
    print("\n🚀 正在透過 Web App 傳送數據至 Google 試算表...")
    WEB_APP_URL = os.getenv("GOOGLE_WEB_APP_URL")
    
    if '日期' in df_new.columns:
        df_new['日期'] = pd.to_datetime(df_new['日期']).dt.strftime('%Y/%m/%d')
    
    headers = list(df_new.columns)
    rows = df_new.values.tolist()
    payload = {"headers": headers, "rows": rows}
    
    try:
        session = requests.Session()
        req_headers = {
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
        }
        response = session.post(
            WEB_APP_URL, 
            data=json.dumps(payload), 
            headers=req_headers,
            allow_redirects=True, 
            timeout=60
        )
        print(f"📡 雲端最終接收狀態碼: {response.status_code}")
        if response.status_code == 200:
            try:
                result = response.json()
                if result.get("status") == "success":
                    print(f"✅ [串接成功] {result.get('message')}")
                else:
                    print(f"❌ [後台運算錯誤] {result.get('message')}")
            except Exception:
                print(f"⚠️ 回應成功但解析 JSON 失敗。")
        else:
            print(f"❌ [傳送失敗] HTTP 狀態碼: {response.status_code}")
    except Exception as e:
        print(f"❌ [連線異常] 無法成功對接 Google 雲端: {e}")


# =====================================================================
# 【自動化工作流主控台】
# =====================================================================
def main_workflow():
    print("\n" + "="*50)
    print(f"⏰ 自動化任務啟動時間: {datetime.now()}")
    print("="*50)
    
    if run_web_scraper_and_force_download():
        DOWNLOAD_EXCEL = os.path.join(DOWNLOAD_DIR, "diandian_downloaded.xlsx")
        if os.path.exists(DOWNLOAD_EXCEL):
            df_scraped = pd.read_excel(DOWNLOAD_EXCEL)
            send_data_to_web_app(df_scraped)
            
    print(f"[{datetime.now()}] 🏁 本次自動化工作流程結束。\n")


if __name__ == "__main__":
    main_workflow()
