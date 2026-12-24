from pywinauto import Application, findwindows
from pathlib import Path
import pyautogui
import re
import winreg
import unicodedata
import subprocess
import queue
import pefile
import os
import time
from difflib import SequenceMatcher
import ctypes
from utils.app_installed import uninstall_program, get_program_version


def requires_admin(installer_path):
    """بررسی نیاز به دسترسی ادمین برای نصب"""
    if not os.path.exists(installer_path):
        return False

    # بررسی پسوند MSI
    if installer_path.lower().endswith(".msi"):
        return True

    # بررسی PE Header برای سطح دسترسی مورد نیاز
    try:
        pe = pefile.PE(installer_path)
        if hasattr(pe, "FileInfo"):
            for entry in pe.FileInfo:
                if hasattr(entry, "StringTable"):
                    for st in entry.StringTable:
                        for string in st.entries.items():
                            if b"requestedExecutionLevel" in string[0]:
                                value = string[1].decode("utf-8", "ignore").lower()
                                if "requireadministrator" in value:
                                    return True
    except Exception:
        pass

    # بررسی نام فایل برای کلمات کلیدی
    filename = os.path.basename(installer_path).lower()
    keywords = ["setup", "install", "update", "patch"]
    if any(kw in filename for kw in keywords):
        return True

    return False


def normalize_text(text):
    """نرمال‌سازی متن برای مقایسه بهتر"""
    if not text:
        return ""

    # حذف کاراکترهای خاص و یکسان‌سازی فاصله‌ها
    text = unicodedata.normalize("NFKD", str(text))
    text = re.sub(r"[^\w\s]", " ", text, flags=re.UNICODE)
    text = re.sub(r"\s+", " ", text).strip().lower()
    return text


def is_similar(a, b, threshold=0.5):  # کاهش آستانه
    a = re.sub(r"\b(archiver|winrar|rar)\b", "", a)  # حذف کلمات رایج
    b = re.sub(r"\b(archiver|winrar|rar)\b", "", b)
    return SequenceMatcher(None, a, b).ratio() >= threshold


def is_admin():
    """بررسی دسترسی ادمین"""
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except:
        return False


def is_app_installed(
    program_name, partial_match=True, similarity_threshold=0.6, new_version=None
):
    """بررسی نصب بودن برنامه و مقایسه نسخه‌ها"""
    normalized_target = normalize_text(program_name)
    target_words = set(normalized_target.split())

    uninstall_keys = [
        r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall",
        r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall",
    ]

    for root in [winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER]:
        for subkey in uninstall_keys:
            try:
                with winreg.OpenKey(root, subkey) as reg_key:
                    for i in range(winreg.QueryInfoKey(reg_key)[0]):
                        try:
                            subkey_name = winreg.EnumKey(reg_key, i)
                            with winreg.OpenKey(reg_key, subkey_name) as app_key:
                                try:
                                    display_name = winreg.QueryValueEx(
                                        app_key, "DisplayName"
                                    )[0]
                                    normalized_installed = normalize_text(display_name)

                                    # مقایسه نام برنامه
                                    if normalized_target == normalized_installed or (
                                        partial_match
                                        and (
                                            target_words
                                            & set(normalized_installed.split())
                                            or is_similar(
                                                normalized_target,
                                                normalized_installed,
                                                similarity_threshold,
                                            )
                                        )
                                    ):

                                        # اگر نسخه جدید مشخص شده باشد، نسخه‌ها را مقایسه کنیم
                                        if new_version:
                                            try:
                                                installed_version = winreg.QueryValueEx(
                                                    app_key, "DisplayVersion"
                                                )[0]
                                                if  compare_versions(
                                                    installed_version, new_version
                                                ):
                                                    print(
                                                        f"⚠️ برنامه نصب شده قدیمی‌تر است (نسخه نصب شده: {installed_version} < نسخه جدید: {new_version})"
                                                    )
                                                    return False
                                            except (FileNotFoundError, OSError):
                                                pass
                                        return True

                                except (FileNotFoundError, OSError):
                                    continue
                        except (OSError, PermissionError, ValueError):
                            continue
            except FileNotFoundError:
                continue

    return False


def extract_version_from_filename(filename):
    """استخراج نسخه از نام فایل"""
    patterns = [
        r"v?(\d+\.\d+\.\d+\.\d+)",  # v1.2.3.4 یا 1.2.3.4
        r"v?(\d+\.\d+\.\d+)",  # v1.2.3 یا 1.2.3
        r"v?(\d+\.\d+)",  # v1.2 یا 1.2
        r"(\d{4})",  # 2023
        r"[vV]?(\d+)",  # v1 یا 1
    ]

    for pattern in patterns:
        match = re.search(pattern, filename)
        if match:
            return match.group(1)

    return None


def compare_versions(installed_version, new_version):
    """مقایسه دو نسخه"""
    if not installed_version:
        return True
    if not new_version:
        return False

    def version_to_list(v):
        return [int(num) for num in re.sub(r"[^0-9.]", "", v).split(".") if num]

    installed_parts = version_to_list(installed_version)
    new_parts = version_to_list(new_version)

    for i in range(max(len(installed_parts), len(new_parts))):
        installed_num = installed_parts[i] if i < len(installed_parts) else 0
        new_num = new_parts[i] if i < len(new_parts) else 0

        if new_num > installed_num:
            return True
        elif new_num < installed_num:
            return False

    return False


def find_installer(folder_name, search_root="downloads"):
    """یافتن فایل نصبی در پوشه"""
    patterns = [
        "Setup.exe",
        "setup*.exe",
        "Install.exe",
        "install*.exe",
        "*.msi",
        "*.msp",
        "*.ps1",
        "*.bat",
        "*.cmd",
        f"{folder_name.split('.')[0]}*.exe",
        f"{folder_name}*.exe",
    ]

    search_root = Path(search_root)
    for pattern in patterns:
        for path in search_root.rglob(pattern):
            if folder_name.lower() in str(path).lower():
                return str(path.resolve())

    return None


def click_button_safely(dlg, btn_text, max_attempts=2):
    """کلیک ایمن روی دکمه‌های پنجره نصب"""
    patterns = [
        re.compile(rf"^{re.escape(btn_text)}$", re.IGNORECASE),
        re.compile(rf"\b{re.escape(btn_text)}\b", re.IGNORECASE),
        re.compile(rf"{re.escape(btn_text)}", re.IGNORECASE),
        re.compile(rf"\b{btn_text[:4]}.*{btn_text[-4:]}\b", re.IGNORECASE),
    ]

    for _ in range(max_attempts):
        try:
            try:
                dlg[btn_text].click()
                return True
            except:
                pass

            for ctrl in dlg.children():
                if ctrl.friendly_class_name() == "Button":
                    text = ctrl.window_text()
                    for pattern in patterns:
                        if pattern.search(text):
                            ctrl.click()
                            return True
        except Exception as e:
            print(f"❌ خطا در کلیک دکمه: {type(e).__name__}: {e}")
            time.sleep(0.5)

    return False


def tick_agreement_RadioButton(dlg):
    """تایید توافق‌نامه‌های نصب"""
    try:
        for ctrl in dlg.descendants():
            if ctrl.friendly_class_name() == "RadioButton":
                text = ctrl.window_text().strip().lower()
                if text in ["i accept", "i agree", "i accept the agreement"]:
                    ctrl.select()
                    print(f"✅ RadioButton انتخاب شد: {ctrl.window_text()}")
                    break
    except Exception as e:
        print(f"⚠️ خطا در انتخاب RadioButton: {e}")


def install_gui(folder_name, timeout=120):
    """نصب گرافیکی برنامه"""
    installer_path = find_installer(folder_name)
    if not installer_path:
        print(f"❌ فایل نصبی برای '{folder_name}' یافت نشد")
        return False

    app_name = extract_app_name(folder_name)
    if not app_name:
        print(f"❌ نام برنامه از '{folder_name}' استخراج نشد")
        return False

    try:
        app = Application(backend="uia").start(installer_path)
    except Exception as e:
        print(f"❌ خطا در اجرای نصبی: {type(e).__name__}: {e}")
        return False

    time.sleep(5)
    buttons = ["Install", "Next", "OK", "Done", "Finish", "Close"]
    patterns = [
        ".*Setup.*",
        f"{app_name}",
        ".*Install.*",
        f".*{folder_name.replace('.', ' ')}.*",
        ".*نصب.*",
    ]

    t0 = time.time()
    while time.time() - t0 < timeout:
        dlg = None
        for pattern in patterns:
            try:
                handle = findwindows.find_window(title_re=pattern)
                dlg = app.window(handle=handle)
                dlg.wait("visible", timeout=2)
                dlg.set_focus()
                print(f"🔍 پنجره یافت شد: {pattern}")
                break
            except:
                continue

        if dlg is None:
            if is_app_installed(app_name):
                return True
            time.sleep(1)
            continue

        tick_agreement_RadioButton(dlg)

        clicked = False
        for btn in buttons:
            if click_button_safely(dlg, btn):
                clicked = True
                time.sleep(3)
                if is_app_installed(app_name):
                    pyautogui.press("enter")
                    return True
                break

        if not clicked:
            pyautogui.press("enter")
            time.sleep(0.3)

    return is_app_installed(app_name)


def install_silent(folder_name, result_queue=None, timeout=300):
    """نصب بی‌صدا (silent) برنامه"""
    print("🔇 تلاش برای نصب بی‌صدا...")
    installer_path = find_installer(folder_name)
    if not installer_path:
        print("❌ فایل نصبی یافت نشد")
        if result_queue:
            result_queue.put(False)
        return False

    app_name = extract_app_name(folder_name)
    print(f"🔍 بررسی نصب بودن: {app_name}")

    if not app_name:
        print("❌ نام برنامه استخراج نشد")
        if result_queue:
            result_queue.put(False)
        return False

    if is_app_installed(app_name):
        print(f"✅ برنامه {app_name} از قبل نصب شده است")
        if result_queue:
            result_queue.put(True)
        return True

    silent_params = [
        "/S",
        "/silent",
        "/verysilent",
        "/quiet",
        "/qn",
        "/passive",
        "/q",
        "/qb",
        "/s",
        "/norestart",
        "/nr",
        "/noboot",
        "/qn REBOOT=ReallySuppress",
        "/quiet REBOOT=SUPPRESS",
        "/silent /restartexitcode=3010",
        "/exenoui /quiet",
        "/install /quiet",
        "/silent /install",
        "/sAll /rs /msi",
        "/sp- /silent /norestart",
        "/very-silent",
        "/silent /suppressmsgboxes",
        "/s /v/qn",
        "/quiet /l*v install.log",
        '/verysilent /log="install.log"',
        '/passive /LOG="install.log"',
        '/silent /DIR="C:\\Program Files\\App"',
        '/verysilent /tasks="desktopicon,modifypath"',
        "/quiet InstallAllUsers=1 PrependPath=1",
        '/s /v"/qn INSTALLDIR=\\"C:\\Program Files\\App\\""',
        "/quiet ADDLOCAL=ALL",
        "/qn ADDLOCAL=Feature1,Feature2",
        '/silent /COMPONENTS="main,extra"',
        "/silent /TYPE=full",
        '/qn INSTALLDIR="C:\\Program Files\\App"',
        '/verysilent /MERGETASKS="!desktopicon"',
        "/qn AGREETOLICENSE=yes",
        "/quiet ACCEPT_EULA=1",
        '/s /v"/qn ACCEPT_EULA=1"',
        '/quiet IAgreeToTheLicenseTerms="Yes"',
        "/verysilent /ALLUSERS",
        "/quiet ALLUSERS=1",
        "/quiet /FORCECLOSEAPPLICATIONS",
        "/silent /FORCECLOSEAPPLICATIONS",
        "/qn CLOSEAPPLICATIONS=1",
        "/quiet /NORESTART",
        "/qn DISABLEDESKTOPSHORTCUT=1",
        "/quiet DISABLEAUTOUPDATE=1",
        "/qn AUTOUPDATECHECK=0",
    ]

    for params in silent_params:
        try:
            print(f"🔧 آزمایش پارامترها: {params}")

            if is_app_installed(app_name):
                print(f"✅ برنامه {app_name} نصب شده است")
                if result_queue:
                    result_queue.put(True)
                return True

            cmd = [installer_path] + params.split()
            result = subprocess.run(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=timeout,
                encoding="utf-8",
                errors="ignore",
            )

            print(f"🔄 نتیجه نصب: کد خروجی {result.returncode}")

            if result.returncode in [0, 3010]:
                time.sleep(5)
                if is_app_installed(app_name):
                    print(f"✅ نصب موفق با پارامترها: {params}")
                    if result_queue:
                        result_queue.put(True)
                    return True
                else:
                    print(f"⚠️ نصب کامل نشد (کد {result.returncode})")
            else:
                print(f"❌ خطا با کد خروجی {result.returncode}")

        except subprocess.TimeoutExpired:
            print(f"⏰ تایم‌اوت با پارامترها: {params}")
            if is_app_installed(app_name):
                print(f"✅ برنامه {app_name} پس از تایم‌اوت نصب شد")
                if result_queue:
                    result_queue.put(True)
                return True
        except Exception as e:
            print(f"❌ خطای اجرا: {type(e).__name__}: {e}")

    if is_app_installed(app_name):
        print("✅ برنامه پس از آزمایش همه پارامترها نصب شد")
        if result_queue:
            result_queue.put(True)
        return True

    print("❌ تمام تلاش‌های نصب بی‌صدا ناموفق بودند")
    if result_queue:
        result_queue.put(False)
    return False


def extract_app_name(archive_name):
    """استخراج نام برنامه از نام فایل آرشیو"""
    clean_name = re.sub(r"(_p30download|_yasdl|_soft98|\.com|\.ir)", "", archive_name)
    match = re.match(r"^([^._]+)", clean_name)
    return match.group(1) if match else None


def install_with_version_check(folder_name):
    """نصب برنامه با بررسی نسخه و بازگشت نسخه نصب شده"""
    print(f"🔍 شروع فرآیند نصب برای پوشه: {folder_name}")

    app_name = extract_app_name(folder_name)
    if not app_name:
        print(f"❌ خطا: نام برنامه از پوشه '{folder_name}' استخراج نشد")
        return None

    print(f"ℹ️ نام برنامه استخراج شده: {app_name}")

    new_version = extract_version_from_filename(folder_name)
    installed_version = get_program_version(app_name)

    print(f"ℹ️ اطلاعات نسخه: نصب‌شده={installed_version} | جدید={new_version}")

    # تصمیم‌گیری برای نصب بر اساس نسخه
    if installed_version and new_version:
        if compare_versions(installed_version, new_version):
            print(f"🔄 نسخه جدیدتر یافت شد ({new_version} > {installed_version})")
            if not uninstall_program(app_name):
                print("❌ خطا در حذف نسخه قدیمی")
                return None
            print("✅ نسخه قدیمی با موفقیت حذف شد")
        else:
            print(f"✅ نسخه نصب‌شده ({installed_version}) به‌روز است")
            return installed_version
    elif installed_version:
        print("⚠️ هشدار: نسخه جدید قابل تشخیص نیست، از نسخه موجود استفاده می‌شود")
        return installed_version
    else:
        print("ℹ️ برنامه قبلاً نصب نشده است، شروع فرآیند نصب جدید")

    # یافتن و اجرای نصب‌کننده
    installer_path = find_installer(folder_name)
    if not installer_path:
        print("❌ خطا: فایل نصبی یافت نشد")
        return None

    print(f"🔧 فایل نصبی یافت شد: {installer_path}")

    # بررسی نیاز به دسترسی ادمین
    # admin_required = requires_admin(installer_path)
    # print(f"🔐 نیاز به دسترسی ادمین: {'بله' if admin_required else 'خیر'}")

    # if admin_required and not is_admin():
    #     print("❌ دسترسی ادمین مورد نیاز است اما اسکریپت با دسترسی معمولی اجرا شده")
    #     return None

    # انتخاب روش نصب
    success = False
    # if admin_required:
    print("🛡️ تلاش برای نصب بی‌صدا با دسترسی ادمین...")
    success = install_silent(folder_name)
    if not success:
        print("⚠️ نصب بی‌صدا ناموفق، تلاش برای نصب گرافیکی...")
        time.sleep(5)
        success = install_gui(folder_name)
    # else:
    # print("🖥️ اجرای نصب گرافیکی...")
    # success = install_gui(folder_name)

    # بررسی نتیجه نصب
    if not success:
        print("❌ نصب ناموفق بود")
        return None

    # انتظار برای به‌روزرسانی رجیستری
    time.sleep(5)

    # دریافت نسخه نصب شده نهایی
    final_version = get_program_version(app_name)
    if final_version:
        print(f"🎉 نصب با موفقیت تکمیل شد. نسخه نصب‌شده: {final_version}")
    else:
        print("⚠️ هشدار: نسخه نصب‌شده قابل تشخیص نیست")

    return final_version


# مثال استفاده:
# if __name__ == "__main__":
#     # تست نصب Notepad++
#     installed_version = install_with_version_check("Notepad++_v8.6.4")
#     print(f"نتیجه نهایی: {installed_version}")