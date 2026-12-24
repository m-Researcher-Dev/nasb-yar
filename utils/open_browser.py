import os
import socket
import webbrowser
import subprocess
from typing import Tuple

def _resolve_host_port(host: str | None = None,
                       port: str | int | None = None) -> Tuple[str, int]:
    """همان تابع قبلی"""
    host = host or os.getenv("FLASK_RUN_HOST", "127.0.0.1")
    port = port or os.getenv("FLASK_RUN_PORT", 5050)

    if host in ("0.0.0.0", "::"):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("8.8.8.8", 80))
            host = s.getsockname()[0]
        except OSError:
            host = "127.0.0.1"
        finally:
            s.close()

    return host, int(port)

def _is_edge_browser(browser) -> bool:
    """بررسی می‌کند که آیا مرورگر Edge است یا نه"""
    try:
        # روش ۱: بررسی نام کنترل‌کننده
        controller_name = type(browser).__name__.lower()
        if 'edge' in controller_name or 'microsoft' in controller_name:
            return True
        
        # روش ۲: بررسی command line (برای ویندوز)
        if hasattr(browser, 'args'):
            browser_cmd = ' '.join(browser.args).lower()
            if 'edge' in browser_cmd or 'microsoft' in browser_cmd:
                return True
                
        return False
    except:
        return False

def open_browser(path: str = "/",
                 host: str | None = None,
                 port: str | int | None = None) -> None:
    """
    مرورگر کاربر را روی URL معتبر باز می‌کند.
    فقط کروم یا فایرفاکس را باز می‌کند (به غیر از Edge).
    """
    host, port = _resolve_host_port(host, port)
    url = f"http://{host}:{port}{path}"
    
    # لیست مرورگرهای مجاز
    allowed_browsers = ['chrome', 'firefox', 'mozilla', 'google-chrome', 'chromium']
    
    # جستجوی مرورگرهای نصب شده
    valid_browsers = []
    
    for browser_name in allowed_browsers:
        try:
            browser = webbrowser.get(browser_name)
            if not _is_edge_browser(browser):
                valid_browsers.append((browser_name, browser))
        except webbrowser.Error:
            pass
    
    # اولویت‌دهی
    preferred_order = ['chrome', 'google-chrome', 'chromium', 'firefox', 'mozilla']
    
    for browser_name in preferred_order:
        for name, browser in valid_browsers:
            if name == browser_name:
                print(f"🦊 باز کردن {name} در آدرس: {url}")
                browser.open_new(url)
                return
    
    # تلاش نهایی: جستجوی دستی مرورگرها
    print("🔍 جستجوی دستی مرورگرها...")
    
    # مسیرهای احتمالی مرورگرها در ویندوز
    browser_paths = [
        (r"C:\Program Files\Google\Chrome\Application\chrome.exe", "chrome"),
        (r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe", "chrome"),
        (r"C:\Program Files\Mozilla Firefox\firefox.exe", "firefox"),
        (r"C:\Program Files (x86)\Mozilla Firefox\firefox.exe", "firefox"),
    ]
    
    for path, name in browser_paths:
        if os.path.exists(path):
            try:
                print(f"✅ پیدا شد: {name}")
                subprocess.Popen([path, url])
                return
            except Exception as e:
                print(f"❌ خطا در باز کردن {name}: {e}")
    
    # اگر هیچ مرورگری پیدا نشد
    print("⚠️  هیچ مرورگر مجازی (کروم یا فایرفاکس) یافت نشد.")
    print(f"🌐 لطفاً به صورت دستی به آدرس زیر مراجعه کنید:")
    print(f"   {url}")
    print("\n📥 برای نصب مرورگر:")
    print("   - Chrome: https://www.google.com/chrome/")
    print("   - Firefox: https://www.mozilla.org/firefox/")