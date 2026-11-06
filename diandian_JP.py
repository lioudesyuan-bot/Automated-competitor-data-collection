import os
import sys
import json
import time
import re
import requests
from datetime import datetime
import pandas as pd
from playwright.sync_api import sync_playwright
from urllib.parse import urlparse, parse_qs, unquote

# 設定標準輸出/錯誤編碼為 UTF-8，避免編碼錯誤
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

# =====================================================================
# 【核心參數設定區 - 已針對 GitHub 雲端環境優化】
# =====================================================================
TARGET_URL = "https://app.diandian.com/app/4kxupue6rgwqkfw/ios-income?market=1&country=26&id=1457540072&n=%E3%82%B9%E3%83%BC%E3%83%91%E3%83%BC%E3%83%A9%E3%83%83%E3%82%AD%E3%83%BC%E3%82%AB%E3%82%B8%E3%83%8E&tab=0&language=23" 

# 📂 將路徑改為當前執行目錄下的資料夾，避免 Windows 絕對路徑報錯
BASE_DIR = os.path.abspath("./data")
os.makedirs(BASE_DIR, exist_ok=True)

COOKIE_FILE = os.path.join(BASE_DIR, "diandian_cookies.json")
DOWNLOAD_DIR = BASE_DIR

# 🖥️ 【GitHub 環境必須為 True】
HEADLESS_MODE = True

# 🔑 自動登入帳密（優先從環境變數讀取，保護資安）
DIANDIAN_USERNAME = os.getenv("DIANDIAN_USERNAME_JP")
DIANDIAN_PASSWORD = os.getenv("DIANDIAN_PASSWORD_JP")

# 📅 【日期範圍設定區】
START_DATE = None  # 開始日期 (預設: None)
END_DATE = None    # 結束日期 (預設: None)



# 🎥 【除錯錄影設定區】 (True: 開啟全過程錄影，儲存至 recordings/ 目錄 / False: 關閉錄影)
ENABLE_RECORDING = False
RECORDINGS_DIR = os.path.join(DOWNLOAD_DIR, "recordings")

# =====================================================================
# 【真人模擬與輔助工具】
# =====================================================================
def close_ad_popups(page, verbose=True):
    """ 🧹 [廣告與彈窗清除] """
    if verbose:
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
        if verbose:
            print("✅ [廣告清除] 遮罩與廣告清除完畢。")
    except Exception as e:
        if verbose:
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

def resolve_year_for_date(m, d, start_date_str, end_date_str):
    """ 📅 [跨年份日期智慧推導器] """
    if not start_date_str or not end_date_str:
        return 2026
    try:
        s_date = datetime.strptime(str(start_date_str).replace('/', '-'), "%Y-%m-%d")
        e_date = datetime.strptime(str(end_date_str).replace('/', '-'), "%Y-%m-%d")
        
        s_year, s_month = s_date.year, s_date.month
        e_year, e_month = e_date.year, e_date.month
        
        if s_year == e_year:
            return s_year
            
        if m >= s_month:
            return s_year
        else:
            return e_year
    except Exception:
        return 2026

def get_target_url_with_dates(url, start_date, end_date):
    """ 🌐 [URL 日期參數建構器] """
    if not start_date or not end_date:
        return url
    s_str = str(start_date).strip().replace('/', '-')
    e_str = str(end_date).strip().replace('/', '-')
    
    try:
        parsed = urlparse(url)
        params = parse_qs(parsed.query)
        params['startDate'] = [s_str]
        params['endDate'] = [e_str]
        params['beginDate'] = [s_str]
        params['sDate'] = [s_str]
        params['eDate'] = [e_str]
        
        new_query = "&".join(f"{k}={v[0]}" for k, v in params.items())
        return f"{parsed.scheme}://{parsed.netloc}{parsed.path}?{new_query}"
    except Exception:
        return url

def select_custom_date_range(page, start_date, end_date):
    """ 📅 [自訂日期範圍切換與校正] """
    if not start_date or not end_date:
        print("ℹ️ [日期設定] 未設定自訂日期範圍 (START_DATE / END_DATE 仍為 None)，將採用網頁預設日期區間。")
        return
        
    start_str = str(start_date).strip().replace('/', '-')
    end_str = str(end_date).strip().replace('/', '-')
    
    print(f"📅 [日期設定] 正在將網頁日期範圍切換為：{start_str} 至 {end_str} ...")
    try:
        close_ad_popups(page)

        # 1. 確保切換至「日」頁籤 (Daily Tab)
        try:
            day_tab = page.locator(".el-radio-button:has-text('日'), button:has-text('日'), span:has-text('日')").first
            if day_tab.is_visible():
                day_tab.click(force=True)
                page.wait_for_timeout(500)
        except Exception:
            pass
        
        # 2. 定位與點擊日期選擇器組件
        date_editor = page.locator(".el-range-editor, .el-date-editor, [class*='range-editor'], [class*='date-picker']").first
        if not date_editor.is_visible():
            date_editor = page.locator("text=/\\d{4}年\\d{2}月\\d{2}日/").first
            
        if date_editor.is_visible():
            date_editor.click(force=True)
            page.wait_for_timeout(800)
            
            # 3. 實體模擬打字輸入與 Enter 提交
            range_inputs = page.locator(".el-range-input")
            if range_inputs.count() >= 2:
                start_in = range_inputs.nth(0)
                start_in.click(force=True)
                page.keyboard.press("Control+A")
                page.keyboard.press("Backspace")
                start_in.type(start_str, delay=50)
                page.wait_for_timeout(300)

                end_in = range_inputs.nth(1)
                end_in.click(force=True)
                page.keyboard.press("Control+A")
                page.keyboard.press("Backspace")
                end_in.type(end_str, delay=50)
                page.wait_for_timeout(300)
                
                end_in.press("Enter")
                page.wait_for_timeout(500)

            # 4. 透過 Vue 2 元件實體與 DOM 事件觸發雙重連動補強
            page.evaluate(f"""([sStr, eStr]) => {{
                const sDate = new Date(sStr + 'T00:00:00');
                const eDate = new Date(eStr + 'T00:00:00');
                
                const editors = document.querySelectorAll('.el-range-editor, .el-date-editor, [class*="range-editor"]');
                editors.forEach(el => {{
                    if (el.__vue__) {{
                        const vm = el.__vue__;
                        if (vm.$emit) {{
                            vm.$emit('input', [sDate, eDate]);
                            vm.$emit('change', [sDate, eDate]);
                        }}
                        if (typeof vm.handleConfirm === 'function') {{ vm.handleConfirm(); }}
                    }}
                }});

                const inputs = document.querySelectorAll('.el-range-input, input[placeholder*="开始"], input[placeholder*="開始"]');
                if (inputs.length >= 2) {{
                    inputs[0].value = sStr;
                    inputs[0].dispatchEvent(new Event('input', {{ bubbles: true }}));
                    inputs[0].dispatchEvent(new Event('change', {{ bubbles: true }}));
                    inputs[0].dispatchEvent(new Event('blur', {{ bubbles: true }}));
                    inputs[1].value = eStr;
                    inputs[1].dispatchEvent(new Event('input', {{ bubbles: true }}));
                    inputs[1].dispatchEvent(new Event('change', {{ bubbles: true }}));
                    inputs[1].dispatchEvent(new Event('blur', {{ bubbles: true }}));
                }}
            }}""", [start_str, end_str])
            
            page.wait_for_timeout(500)

        # 5. 點擊「確定」按鈕（若出現彈窗）
        confirm_btn = page.locator("button:has-text('確定'), button:has-text('确定'), .el-picker-panel__footer button.el-button--primary").first
        if confirm_btn.is_visible():
            confirm_btn.click(force=True)
            page.wait_for_timeout(800)
            
        # 6. 點擊畫面空白邊角關閉下拉選單 (避免使用 Escape 鍵撤銷未提交的更動)
        page.mouse.click(10, 10)
        page.wait_for_timeout(500)

        print("⏳ [日期設定] 日期已提交，等待圖表與數據重新載入...")
        try: page.locator(".spinner").wait_for(state="hidden", timeout=15000)
        except Exception: pass
        try: page.locator(".el-loading-mask").wait_for(state="hidden", timeout=10000)
        except Exception: pass
        
        page.wait_for_timeout(3000)

        # 5. 驗證 UI 當前日期文字
        try:
            current_ui_date = date_editor.inner_text().strip() if (date_editor and date_editor.is_visible()) else ""
            if current_ui_date and current_ui_date not in ["-", "未知"]:
                print(f"✅ [日期設定] 網頁介面當前顯示之日期區間標籤為：[{current_ui_date}]")
        except Exception:
            pass

    except Exception as e:
        print(f"⚠️ [日期設定] 自動切換日期時發生非致命錯誤: {e}")

def check_and_ensure_login(page, context):
    """ 🔑 [登入防護與 Cookie 同步機制] """
    print("🔍 正在檢測登入狀態...")
    close_ad_popups(page)
    page.wait_for_timeout(3000)
    
    current_url = page.url
    is_login_page = "login" in current_url.lower() or "register" in current_url.lower()
    
    # 記錄原始網址，登入成功後跳轉回原網址而非固定的 TARGET_URL
    original_url = TARGET_URL
    if not is_login_page:
        original_url = current_url
    else:
        # 如果一開始就在登入頁，嘗試從 URL 參數中的 redirect 解析原網址
        try:
            parsed_url = urlparse(current_url)
            params = parse_qs(parsed_url.query)
            if "redirect" in params:
                redirect_path = unquote(params["redirect"][0])
                if redirect_path.startswith("http"):
                    original_url = redirect_path
                else:
                    original_url = f"https://app.diandian.com{redirect_path}"
        except Exception as e:
            print(f"⚠️ 解析 redirect 參數時發生錯誤: {e}")
            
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
            if not HEADLESS_MODE:
                print("\n⚠️ 【人機驗證提醒】系統觸發了圖形驗證碼或驗證滑塊！")
                print("👉 請在已開啟的瀏覽器視窗中手動完成驗證碼/滑塊驗證與登入。")
                print("💡 完成登入並跳轉回到數據頁後，請回到此終端機按下 [Enter] 鍵繼續...\n")
                try:
                    input("👉 按下 [Enter] 鍵繼續...")
                except Exception:
                    page.wait_for_timeout(15000)
            else:
                print("\n❌ 錯誤：後台無頭模式登入失敗！系統觸發了「圖形驗證碼/驗證滑塊」。")
                print("💡 請將 HEADLESS_MODE 改為 False (前台模式) 以進行首航手動驗證登入。\n")
                raise RuntimeError("無頭模式登入失敗：需要手動驗證滑塊。")
        else:
            print("✅ 後台登入成功！")
            
        # 儲存最新登入憑證 (Cookie)
        print("💾 正在儲存最新免密碼登入 Cookie...")
        cookies = context.cookies()
        with open(COOKIE_FILE, "w", encoding="utf-8") as f:
            json.dump(cookies, f, indent=4, ensure_ascii=False)
        print(f"✅ Cookie 憑證保存完成：{COOKIE_FILE}")
        
        print(f"🚀 重新跳轉回原始網頁: {original_url}")
        page.goto(original_url, wait_until="domcontentloaded")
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
    env_cookies = os.getenv("DIANDIAN_JP_COOKIES_JSON")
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
        
        context_options = {
            "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "extra_http_headers": {
                "Accept-Language": "zh-TW,zh;q=0.9,en-US;q=0.8,en;q=0.7",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7"
            }
        }

        if ENABLE_RECORDING:
            os.makedirs(RECORDINGS_DIR, exist_ok=True)
            context_options["record_video_dir"] = RECORDINGS_DIR
            context_options["record_video_size"] = {"width": 1440, "height": 900}
            print(f"🎥 [錄影模式] 除錯錄影已開啟，影片檔將保存於：{RECORDINGS_DIR}")

        context = browser.new_context(**context_options)
        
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
        
        max_page_load_retries = 3
        page_loaded = False
        
        active_target_url = get_target_url_with_dates(TARGET_URL, START_DATE, END_DATE)
        for attempt in range(max_page_load_retries):
            print(f"\n🌐 正在打開目標網頁 (嘗試 {attempt+1}/{max_page_load_retries}): {active_target_url}")
            try:
                page.goto(active_target_url, wait_until="domcontentloaded", timeout=45000)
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

        # 📅 切換自訂日期範圍 (若有設定 START_DATE 與 END_DATE)
        select_custom_date_range(page, START_DATE, END_DATE)

        simulate_human_scrolling(page)
        close_ad_popups(page)
        page.wait_for_timeout(2000)

        try:
            print("🔍 正在定位主要趨勢圖 Canvas...")
            main_canvas = None
            
            # ⏳ 給予雲端瀏覽器充分的時間等待圖表非同步渲染
            page.wait_for_timeout(5000)
            close_ad_popups(page, verbose=False)

            for retry in range(40):  # 增加重試次數至 40 次（約 40 秒）
                canvas_count = page.locator("canvas").count()
                for idx in range(canvas_count):
                    try:
                        loc = page.locator("canvas").nth(idx)
                        box = loc.bounding_box()
                        # 💡 將寬度與高度門檻適度放寬，確保雲端佈局下也能順利鎖定
                        if box and box['width'] > 300 and box['height'] > 100:
                            main_canvas = loc
                            print(f"✅ 成功鎖定 Canvas #{idx}: w={box['width']}, h={box['height']}")
                            break
                    except Exception:
                        continue
                if main_canvas: 
                    break
                print(f"⏳ 正在等待 Canvas 圖表渲染 (嘗試 {retry+1}/40)...")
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
            
            # 📅 動態計算天數與自動調整探針步長 (Dynamic Step Optimization)
            days_count = 30
            if START_DATE and END_DATE:
                try:
                    d1 = datetime.strptime(str(START_DATE).replace('/', '-'), "%Y-%m-%d")
                    d2 = datetime.strptime(str(END_DATE).replace('/', '-'), "%Y-%m-%d")
                    days_count = max(1, abs((d2 - d1).days) + 1)
                except Exception:
                    days_count = 30
            
            # 依據日期天數動態切換掃描步長，起點統一鎖定最左側 2px 以保證第 1 天絕不漏標
            start_x_rel = 2
            if days_count > 180:
                step = 2
            elif days_count > 60:
                step = 5
            else:
                step = 12
                
            end_x_rel = width - 2  
            y_rel = height / 2
            
            print(f"🖱️ [動態探針] 時間範圍約 {days_count} 天，自動設定掃描起點={start_x_rel}px，步長={step}px (高速高效模式)")
            scraped_data_points = {}
            
            def probe_position(x_pos):
                main_canvas.hover(position={"x": x_pos, "y": y_rel}, force=True)
                page.wait_for_timeout(80)
                tooltip_data = page.evaluate("""() => {
                    const divs = Array.from(document.querySelectorAll('div'));
                    const activeTooltips = divs.filter(d => {
                        const style = d.getAttribute('style') || '';
                        const isAbsolute = style.includes('position: absolute') || style.includes('position:absolute');
                        const isVisible = d.offsetWidth > 0 && d.offsetHeight > 0;
                        const text = d.innerText || '';
                        const hasDate = /\\d{4}[-/./年]\\d{1,2}[-/./月]\\d{1,2}/.test(text) || /\\d{1,2}[-/./月]\\d{1,2}/.test(text);
                        const hasNumbers = /\\d+/.test(text);
                        return isAbsolute && isVisible && (hasDate || hasNumbers);
                    });
                    return activeTooltips.length > 0 ? activeTooltips.map(el => el.innerText.trim())[0] : null;
                }""")
                if tooltip_data:
                    lines = [line.strip() for line in tooltip_data.split('\n') if line.strip()]
                    if len(lines) >= 2:
                        date_line = next((l for l in lines if re.search(r'\d{1,4}[-/.年]\d{1,2}', l)), None)
                        if date_line and date_line not in scraped_data_points:
                            scraped_data_points[date_line] = lines
                            print(f"📊 [滑動抓取] 成功擷取數據點 [{date_line}]")

            close_ad_popups(page, verbose=False)
            for idx, x_rel in enumerate(range(int(start_x_rel), int(end_x_rel), step)):
                if idx % 10 == 0:
                    close_ad_popups(page, verbose=False)
                probe_position(x_rel)
                
            # 🎯 顯式探測 Canvas 最右側末端 (width - 2)，100% 確保最後一天 (如 05-01) 成功擷取到！
            probe_position(width - 2)
            
            video_path = page.video.path() if (page and page.video) else None
            context.close()
            browser.close()
            if video_path and os.path.exists(video_path):
                print(f"🎬 [除錯錄影] 操作錄影已完成並儲存至：{video_path}")
            
            if not scraped_data_points:
                print("❌ 錯誤：未抓取到任何有效的圖表數據點。")
                return False
                
            records = []
            all_games = set()
            
            for date_line, lines in scraped_data_points.items():
                # 增強型日期提取 (支援 2026-06-26, 2026/06/26, 2026年06月26日, 06-26, 06/26 等)
                date_match = re.search(r'(\d{4})[./\-\s年](\d{1,2})[./\-\s月](\d{1,2})', date_line)
                if date_match:
                    y, m, d = date_match.groups()
                    date_str = f"{int(y):04d}-{int(m):02d}-{int(d):02d}"
                else:
                    date_match = re.search(r'(\d{1,2})[./\-\s月](\d{1,2})', date_line)
                    if date_match:
                        m, d = date_match.groups()
                        m_int, d_int = int(m), int(d)
                        calc_year = resolve_year_for_date(m_int, d_int, START_DATE, END_DATE)
                        date_str = f"{calc_year:04d}-{m_int:02d}-{d_int:02d}"
                    else:
                        continue
                    
                # 🎯 嚴格日期區間校正與過濾：若有指定 START_DATE 或 END_DATE，剔除區間外的日期
                s_bound = str(START_DATE).strip().replace('/', '-') if START_DATE else None
                e_bound = str(END_DATE).strip().replace('/', '-') if END_DATE else None
                
                if s_bound and date_str < s_bound:
                    continue
                if e_bound and date_str > e_bound:
                    continue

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
    WEB_APP_URL = os.getenv("GOOGLE_WEB_APP_URL_JP")
    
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
