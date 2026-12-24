from flask import Flask, render_template, request
import platform
import time
import random
import os
import psutil
import cpuinfo
import subprocess
from datetime import datetime
import threading
import json
import re
import winreg
import queue

# Create necessary directories
os.makedirs("data", exist_ok=True)
os.makedirs("downloads", exist_ok=True)

# Import utility modules
from utils.get_html import extract_download_link
from utils.search_response import AI_search, search_google, get
import utils.translate_ as translate_
import utils.net_access as net_access
from utils.open_browser import open_browser, _resolve_host_port
from utils.download import download, UniversalDownloadManager
from utils.extract import extract_archive, extract_multiple_archives_smart
from utils.install_app import (
    install_with_version_check,
    is_app_installed,
)
from utils.cache_ai import get_cached_response, add_to_cache
from utils.download_cache import DownloadCache
from utils.app_installed import display_installed_programs, uninstall_program
import utils.time_last

cache = DownloadCache()
app = Flask(__name__)
final_site = None
password_list = [
    item.strip()
    for item in os.getenv("NASBYAR_ARCHIVE_PASSWORDS", "").split(",")
    if item.strip()
]


def get_gpu_info():
    """Get GPU information with error handling"""
    try:
        output = subprocess.check_output(
            "wmic path win32_VideoController get name",
            shell=True,
            text=True,
            stderr=subprocess.DEVNULL,
        )
        lines = output.strip().split("\n")
        gpus = [line.strip() for line in lines[1:] if line.strip()]
        return ", ".join(gpus) if gpus else "Unknown"
    except Exception:
        return "Unknown"


def get_windows_name():
    """Get precise Windows version name from registry"""
    if platform.system() != "Windows":
        return "Non-Windows OS"

    try:
        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion"
        ) as key:
            product_name = winreg.QueryValueEx(key, "ProductName")[0]
            build_number = int(winreg.QueryValueEx(key, "CurrentBuildNumber")[0])
            if "Windows 10" in product_name and build_number >= 22000:
                return "Windows 11"
            clean_name = product_name.replace("Microsoft ", "").replace("®", "").strip()
            base_versions = [
                "Windows 8.1",
                "Windows 8",
                "Windows 7",
                "Windows Vista",
                "Windows XP",
                "Windows 10",
            ]
            for version in base_versions:
                if version in clean_name:
                    return version
            match = re.search(r"Windows\s+[\d\.]+", clean_name)
            if match:
                return match.group(0)
            release = platform.release()
            return f"Windows {release}" if release else "Windows"
    except Exception:
        release = platform.release()
        return f"Windows {release}" if release else "Unknown Windows Version"


def get_system_summary():
    """Get comprehensive system hardware summary"""
    cpu = cpuinfo.get_cpu_info()
    ram = psutil.virtual_memory()
    drive = os.path.splitdrive(os.getcwd())[0] + "\\"
    disk = psutil.disk_usage(drive)
    arch = platform.architecture()[0]
    gpu = get_gpu_info()
    return (
        f"Drive: {drive}, CPU: {cpu.get('brand_raw', 'Unknown')}, "
        f"Cores: {psutil.cpu_count(logical=True)}, RAM: {round(ram.total / (1024**3), 2)} GB, "
        f"Disk Free: {round(disk.free / (1024**3), 2)} GB, Arch: {arch}, GPU: {gpu}"
    )


def detect_architecture():
    """Detect system architecture"""
    return "x64" if platform.machine().endswith("64") else "x86"


# System information constants
system_arch = detect_architecture()
current_time = datetime.now()
year_month = current_time.strftime("%Y-%m")
windows_version = get_windows_name()
hardware_summary = get_system_summary()


@app.route("/", methods=["GET", "POST"])
def index():
    return render_template("index.html")


@app.route("/download_choice.html", methods=["GET", "POST"])
def download_choice():
    return render_template("download_choice.html")


@app.route("/install", methods=["GET", "POST"])
def install():
    global final_site
    final_site = request.form.get("site")
    if final_site == "default":
        fastest = net_access.fastest_site()
        final_site = fastest[0] if fastest else None
    return render_template("install.html", site=final_site)


@app.route("/apps_installer", methods=["GET", "POST"])
def apps_installer():
    if request.method == "POST":
        list_translate = []
        apps = request.form.getlist("app[]")
        include_hardware = request.form.get("os_install") == "on"
        about = request.form.get("about") == "on"
        result_queue = queue.Queue()
        for app in apps:
            t = threading.Thread(target=language, args=(app, result_queue))
            t.start()
            list_translate.append(result_queue.get())
        prompt_apps_installer(list_translate, include_hardware, about)
    return render_template("apps_installer.html")


@app.route("/app_installer", methods=["GET", "POST"])
def app_installer():
    if request.method == "POST":
        app_name = request.form.get("app")
        include_hardware = request.form.get("os_install") == "on"
        about = request.form.get("about") == "on"
        result_queue = queue.Queue()
        t = threading.Thread(target=language, args=(app_name, result_queue))
        t.start()
        prompt_app_installer(result_queue.get(), include_hardware, about)
    return render_template("app_installer.html")


@app.route("/app_installed", methods=["GET", "POST"])
def app_installed():
    search_term = request.form.get("search_term", "")
    ai_response = ""
    program_name = ""
    all_programs = []
    len_programs = 0

    if request.method == "POST":
        if "uninstall" in request.form:
            uninstall_command = request.form.get("uninstall")
            threading.Thread(
                target=uninstall_program, args=(uninstall_command,), daemon=True
            ).start()
        elif "program_name" in request.form:
            program_name = request.form.get("program_name")
            ai_prompt = f"""
            Explain Windows EXE files in simple Persian. Use this strict format:
            نام فایل: {program_name}
            کار اصلی: [یک جمله ساده]
            امکان حذف: [بله/خیر/فقط اگر...]
            دلیل: [دلیل کوتاه 15 کلمه‌ای]
            """
            ai_response = AI_search(ai_prompt)
    all_programs = display_installed_programs()
    len_programs = len(all_programs)
    return render_template(
        "app_installed.html",
        programs=all_programs,
        len_programs=len_programs,
        ai_response=ai_response,
        program_name=program_name,
        search_term=search_term,
    )


def language(app_name, result_queue):
    """Handle language translation with retry logic"""
    lang = translate_.check_language(app_name)
    if lang == "en":
        app_name_translated = app_name
    else:
        app_name_translated = translate_.translate_text_custom(app_name)

    if "[خطا در ترجمه]" in app_name_translated:
        while True:
            if net_access.check_internet_requests():
                app_name_translated = (
                    app_name
                    if translate_.check_language(app_name) == "en"
                    else translate_.translate_text_custom(app_name)
                )
                break
            return render_template(
                "app_installer.html", error_translate="در انتظار اتصال اینترنت ...."
            )
    result_queue.put(app_name_translated)


def prompt_apps_installer(descriptions, include_hardware, about):
    """Handle multiple app installations with optimized logic"""
    ai_prompt = None
    search_prompt = None

    if include_hardware and not about or (include_hardware and about):
        ai_prompt = (
            f"Identify optimal Windows desktop applications for:\n{descriptions}\n\n"
            f"Context ({year_month}, OS: {windows_version}, Hardware: {hardware_summary}).\n"
            f"Rules:\n1. ONLY application names (one per line)\n2. Preserve input order\n"
            f"3. Exclude web/mobile alternatives\n4. Unrecognized → EMPTY LINE\n"
            f"5. No numbers/prefixes/explanations"
        )
    elif not include_hardware and about:
        ai_prompt = (
            f"**Context:** {year_month}, OS: {windows_version}\n"
            f"**Input:**\n{descriptions}\n"
            f"**Task:** For each line, output optimal Windows desktop app name\n"
            f"**Rules:**\n1. Preserve order\n2. ONLY names (1-5 words)\n"
            f"3. Invalid → Empty\n4. Exclude non-Windows\n5. No prefixes/numbers"
        )
    elif not include_hardware and not about:
        for description in descriptions:
            search_prompt = (
                f"{final_site} {description} ({year_month}) for {windows_version}"
            )
            response = install_process(search_prompt, description)

    if not search_prompt:
        cached = get_cached_response(ai_prompt)
        if cached:
            ai_responses = cached
        else:
            ai_responses = AI_search(ai_prompt)
            add_to_cache(ai_prompt, ai_responses)

        for response in ai_responses:
            search_prompt = (
                f"{final_site} {response} ({year_month}) for {windows_version}"
            )
            response = install_process(search_prompt, response)


def prompt_app_installer(app_description, include_hardware, about):
    """Handle single app installation with optimized logic"""
    ai_prompt = None
    search_prompt = None
    app_name = app_description

    if (include_hardware and not about) or (include_hardware and about):
        ai_prompt = (
            f"Identify SINGLE optimal Windows desktop app for: '{app_description}'\n"
            f"Context: {year_month}, OS: {windows_version}, Hardware: {hardware_summary}\n"
            f"Rules:\n1. ONLY official name (max 5 words)\n2. Exclude web/mobile\n"
            f"3. No match → NOTHING\n4. No explanations/prefixes"
        )
    elif not include_hardware and about:
        ai_prompt = (
            f"**Context:** {year_month}, OS: {windows_version}\n"
            f"**Input:** '{app_description}'\n"
            f"**Task:** Output optimal Windows desktop app name\n"
            f"**Rules:**\n1. Exact name → Output if optimal\n"
            f"2. Else → Best matching Windows app\n3. Better alternative → Output that\n"
            f"4. Format: Name ONLY (1-5 words)\n5. No match → NOTHING\n"
            f"6. No explanations/prefixes"
        )
    elif not include_hardware and not about:
        search_prompt = (
            f"{final_site} {app_description} ({year_month}) for {windows_version}"
        )

    if ai_prompt:
        cached = get_cached_response(ai_prompt)
        if cached:
            ai_response = cached
        else:
            ai_response = AI_search(ai_prompt)
            add_to_cache(ai_prompt, ai_response)
        if about:
            app_name = ai_response

    if not search_prompt:
        search_prompt = (
            f"{final_site} {ai_response} ({year_month}) for {windows_version}"
        )

    response = install_process(search_prompt, app_name)


def detect_site(url_or_filename: str) -> str:
    """Enhanced site detection with multiple patterns and better accuracy"""
    if not url_or_filename:
        return "global"

    url_or_filename = url_or_filename.lower()

    # الگوهای دقیق‌تر برای تشخیص سایت
    site_patterns = {
        "p30download": [
            "p30download",
            "p30dl",
            "p30download.com",
            "pdn.",
            "sharezilla.ir/p30",
            "p30-dl",
        ],
        "soft98": ["soft98", "soft98.ir", "soft98.com", "soft98-dl", "soft98download"],
        "yasdl": ["yasdl", "yasdl.com", "yasdl.ir", "yas-dl", "yasdownload"],
    }

    # بررسی دقیق‌تر بر اساس الگوها
    for site, patterns in site_patterns.items():
        if any(pattern in url_or_filename for pattern in patterns):
            return site

    # بررسی دامنه URL
    if url_or_filename.startswith(("http://", "https://")):
        from urllib.parse import urlparse

        try:
            domain = urlparse(url_or_filename).netloc
            for site, patterns in site_patterns.items():
                if any(pattern in domain for pattern in patterns):
                    return site
        except:
            pass

    return "global"


def install_process(search_prompt, app_name):
    """فرآیند نصب بهینه‌شده با مدیریت کش - خواندن کش قبل از سرچ"""
    # 1. بررسی نصب بودن برنامه
    if is_app_installed(app_name):
        print(f"برنامه {app_name} قبلاً نصب شده است")
        return "01"

    # 2. جستجو در کش قبل از هر کاری
    site = detect_site(final_site)
    cached_file = cache.find_local_path(
        filename_pattern=app_name, preferred_sites=[site]
    )

    print(f"جستجوی کش برای: {app_name} در سایت: {site}")
    print(f"فایل یافت شده در کش: {cached_file}")

    # 3. اگر فایل در کش وجود دارد و روی دیسک موجود است
    if cached_file and os.path.exists(cached_file):
        print(f"استفاده از فایل کش شده: {cached_file}")

        name1, ext1 = os.path.splitext(cached_file.split("\\")[-1])

        # استخراج فایل
        print("start EX", cached_file, f"downloads/{name1}")
        success = extract_archive(
            file_path=cached_file,
            output_dir=f"downloads/{name1}",
            passwords=password_list,
        )

        if success:
            # نصب و بررسی نسخه
            actual_version = install_with_version_check(name1)
            if actual_version:
                cache.update_version(cached_file, actual_version)
                print(f"نصب موفق از کش: {app_name} - نسخه: {actual_version}")
                return True
            else:
                print(f"خطا در نصب از کش: {app_name}")
        else:
            print(f"خطا در استخراج از کش: {app_name}")
            actual_version = install_with_version_check(name1)
            if actual_version:
                cache.update_version(cached_file, actual_version)
                print(f"نصب موفق: {app_name} - نسخه: {actual_version}")
                return True

        # حذف ورودی نامعتبر از کش در صورت خطا
        # cache.cache = [
        #     entry for entry in cache.cache if entry["local_path"] != cached_file
        # ]
        # cache._save_cache()
        # print(f"حذف ورودی نامعتبر از کش: {cached_file}")

    # 4. اگر فایل در کش نبود یا معتبر نبود، جستجو و دانلود جدید
    print(f"جستجوی آنلاین برای: {search_prompt}")
    try:
        link_list = search_google(search_prompt, app_name, site)
        print(link_list)
        if not link_list:
            print("هیچ لینکی از جستجو یافت نشد")
            return False

        download_link = get(link_list,app_name, system_arch, windows_version)
        

        if not download_link:
            print("لینک دانلود یافت نشد")
            return False

        # دانلود فایل
        result = queue.Queue()
        threads = []
        print(f"در حال دانلود از: {download_link}")
        if type(download_link) is list:
            downloader = UniversalDownloadManager(
                chunks_per_file=(len(download_link) * 3),
                max_threads=(len(download_link) * 6),
            )
            results, file_paths = downloader.download_files(
                download_link,
            )
            successful_paths = downloader.get_downloaded_file_paths(results)
            downloaded_file = []
            for file_info in successful_paths:
                print(file_info["absolute_path"])
                downloaded_file.append("".join(file_info["absolute_path"]))
        else:
            downloaded_file = download(download_link)
        if not downloaded_file:
            print("خطا در دانلود فایل")
            return False

        # اضافه کردن به کش
        cache.add_entry(site, downloaded_file, download_link)
        print(f"افزوده شده به کش: {downloaded_file}")

        # استخراج و نصب

        if type(downloaded_file) is list:
            name1, ext1 = os.path.splitext(downloaded_file[0].split("\\")[-1])
            extract_multiple_archives_smart(
                archive_files=downloaded_file,
                output_base_dir=f"downloads/{name1}",
                passwords=password_list,
            )
        else:

            name1, ext1 = os.path.splitext(downloaded_file.split("\\")[-1])
            success = extract_archive(
                file_path=downloaded_file,
                output_dir=f"downloads/{name1}",
                passwords=password_list,
            )

        if success:
            actual_version = install_with_version_check(name1)
            if actual_version:
                cache.update_version(downloaded_file, actual_version)
                print(f"نصب موفق: {app_name} - نسخه: {actual_version}")

                return True
            else:
                print(f"خطا در نصب: {app_name}")
        else:
            print(f"خطا در استخراج: {app_name}")
            actual_version = install_with_version_check(name1)
            if actual_version:
                cache.update_version(downloaded_file, actual_version)
                print(f"نصب موفق: {app_name} - نسخه: {actual_version}")

                return True

    except Exception as e:
        print(f"خطای غیرمنتظره: {str(e)}")
        return False

    return False


def main():
    """Startup function with browser opening"""
    host, port = _resolve_host_port()
    if not os.environ.get("WERKZEUG_RUN_MAIN"):
        threading.Timer(1.0, lambda: open_browser("/", host, port)).start()


if __name__ == "__main__":
    threading.Thread(target=main).start()
    host, port = _resolve_host_port()
    app.run(host=host, port=port)
