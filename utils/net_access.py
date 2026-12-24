from __future__ import annotations
import os
import platform
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
from statistics import mean
from typing import Dict, List, Tuple, Optional
import requests
from urllib.parse import urlparse

__all__ = [
    "DEFAULT_SITES",
    "check_internet",
    "ping",
    "ping_sites",
    "fastest_site",
]

# ------------------------- تنظیمات پیش‌فرض -----------------------------
DEFAULT_SITES: Dict[str, str] = {
    "p30download.ir": "https://p30download.ir",
    "yasdl.com": "https://www.yasdl.com",
    "soft98.ir": "https://soft98.ir",
}

# ------------------------- توابع عمومی ماژول ---------------------------
def check_internet(timeout: int = 5) -> bool:
    """
    بررسی اتصال به اینترنت با پینگ یک سایت معتبر
    
    Parameters
    ----------
    timeout : int
        زمان انتظار برای پاسخ (ثانیه)
    
    Returns
    -------
    bool
        True اگر اینترنت متصل باشد، False در غیر این صورت
    """
    try:
        response = requests.get("https://www.google.com", timeout=timeout)
        return response.status_code == 200
    except:
        return False

def ping(host: str, count: int = 5) -> Optional[float]:
    """
    اجرای دستور سیستم `ping` و برگرداندن میانگین ms.

    Parameters
    ----------
    host : str
        نام یا IP مقصد.
    count : int
        تعداد بسته‌های ارسالی.

    Returns
    -------
    float | None
        میانگین تأخیر (ms)، یا None اگر پینگ موفق نبود.
    """
    param = "-n" if platform.system().lower() == "windows" else "-c"
    command = ["ping", param, str(count), host]
    
    try:
        output = subprocess.check_output(
            command, stderr=subprocess.STDOUT, text=True, timeout=count * 2 + 5
        )
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, FileNotFoundError):
        return None

    if platform.system().lower() == "windows":
        pattern = r"Average = (\d+)ms"
    else:
        pattern = r"min/avg/max/mdev = [\d\.]+/([\d\.]+)/[\d\.]+/[\d\.]+"
    
    match = re.search(pattern, output)
    return float(match.group(1)) if match else None

def ping_sites(
    sites: Dict[str, str] = DEFAULT_SITES,
    workers: int = 4,
    count: int = 5,
) -> Dict[str, Optional[float]]:
    """
    پینگ موازی مجموعه‌ای از سایت‌ها و برگرداندن دیکشنری {نام سایت: ping}
    """
    def extract_host(url: str) -> str:
        parsed = urlparse(url)
        return parsed.netloc or parsed.path

    host_map = {name: extract_host(url) for name, url in sites.items()}
    results: Dict[str, Optional[float]] = {}
    
    with ThreadPoolExecutor(max_workers=workers) as executor:
        future_to_name = {
            executor.submit(ping, host, count): name 
            for name, host in host_map.items()
        }
        
        for future in as_completed(future_to_name):
            name = future_to_name[future]
            try:
                results[name] = future.result()
            except Exception:
                results[name] = None
    
    return results

def fastest_site(
    sites: Dict[str, str] = DEFAULT_SITES,
    workers: int = 4,
    count: int = 5,
) -> Optional[Tuple[str, float]]:
    """
    پیدا کردن سریع‌ترین سایت بر اساس کمترین تأخیر شبکه

    Returns
    -------
    tuple | None
        (نام سایت, میانگین تأخیر) یا None اگر سایتی در دسترس نباشد
    """
    results = ping_sites(sites, workers, count)
    valid_results = {
        name: ping_time 
        for name, ping_time in results.items() 
        if ping_time is not None
    }
    
    if not valid_results:
        return None
    
    fastest_name = min(valid_results, key=valid_results.get)
    return (fastest_name, valid_results[fastest_name])
