import subprocess
import winreg

def get_installed_programs():
    """
    لیست برنامه‌های نصب‌شده روی ویندوز را برمی‌گرداند
    خروجی: لیستی از دیکشنری‌های شامل نام، نسخه و دستور حذف نصب
    """
    programs = []
    registry_paths = [
        r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall",
        r"SOFTWARE\Wow6432Node\Microsoft\Windows\CurrentVersion\Uninstall"
    ]
    
    for path in registry_paths:
        try:
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path)
            for i in range(0, winreg.QueryInfoKey(key)[0]):
                try:
                    subkey_name = winreg.EnumKey(key, i)
                    subkey = winreg.OpenKey(key, subkey_name)
                    
                    # خواندن اطلاعات برنامه
                    try:
                        name = winreg.QueryValueEx(subkey, "DisplayName")[0]
                    except OSError:
                        name = None
                    
                    try:
                        version = winreg.QueryValueEx(subkey, "DisplayVersion")[0]
                    except OSError:
                        version = "N/A"
                    
                    try:
                        uninstall = winreg.QueryValueEx(subkey, "UninstallString")[0]
                    except OSError:
                        uninstall = None
                    
                    try:
                        publisher = winreg.QueryValueEx(subkey, "Publisher")[0]
                    except OSError:
                        publisher = "Unknown"
                    
                    if name and uninstall:
                        programs.append({
                            "name": name,
                            "version": version,
                            "publisher": publisher,
                            "uninstall_command": uninstall
                        })
                    
                    winreg.CloseKey(subkey)
                except OSError:
                    continue
        except FileNotFoundError:
            continue
    
    return programs

def display_installed_programs():
    """
    نمایش لیست برنامه‌های نصب‌شده در کنسول
    """
    programs = get_installed_programs()
    # print(f"\n{'='*50}")
    # print(f"تعداد برنامه‌های نصب‌شده: {len(programs)}")
    # print(f"{'='*50}\n")
    
    # for i, program in enumerate(programs, 1):
    #     print(f"{i}. {program['name']}")
    #     print(f"   نسخه: {program['version']}")
    #     print(f"   ناشر: {program['publisher']}")
    #     print(f"   دستور حذف: {program['uninstall_command']}")
    #     print("-" * 50)
    
    return programs

def uninstall_program(program_info):
    """
    یک برنامه را حذف می‌کند
    :param program_info: دیکشنری حاوی اطلاعات برنامه (از خروجی get_installed_programs)
    :return: نتیجه عملیات
    """
    try:
        # تمیز کردن دستور حذف نصب
        uninstall_cmd = program_info
        
        # اجرای دستور حذف نصب
        result = subprocess.run(
            uninstall_cmd,
            shell=True,
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        
        return True
    
    except subprocess.CalledProcessError as e:
        return False
    except Exception as e:
        return f"خطای غیرمنتظره: {str(e)}"
import re
from difflib import SequenceMatcher

def normalize_text(text):
    """نرمال‌سازی متن برای مقایسه بهتر"""
    if not text:
        return ""
    text = text.lower().strip()
    text = re.sub(r'[^\w\s]', '', text)  # حذف علائم نگارشی
    text = re.sub(r'\s+', ' ', text)     # حذف فاصله‌های اضافی
    return text

def is_similar(text1, text2, threshold=0.6):
    """بررسی شباهت بین دو متن"""
    return SequenceMatcher(None, text1, text2).ratio() >= threshold

def get_program_version(program_name, partial_match=True, similarity_threshold=0.6):
    """
    دریافت نسخه برنامه با قابلیت جستجوی پیشرفته
    :param program_name: نام برنامه مورد نظر
    :param partial_match: آیا جستجوی جزئی فعال باشد؟
    :param similarity_threshold: حداقل میزان شباهت برای تطابق
    :return: نسخه برنامه یا None در صورت عدم یافتن
    """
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
                                    display_name = winreg.QueryValueEx(app_key, "DisplayName")[0]
                                    version = winreg.QueryValueEx(app_key, "DisplayVersion")[0] if winreg.QueryValueEx(app_key, "DisplayVersion") else "N/A"
                                    
                                    normalized_installed = normalize_text(display_name)

                                    # تطابق دقیق
                                    if normalized_target == normalized_installed:
                                        return version

                                    # تطابق جزئی
                                    if partial_match:
                                        installed_words = set(normalized_installed.split())
                                        
                                        # تطابق کلمات مشترک
                                        if target_words & installed_words:
                                            return version
                                        
                                        # تطابق با الگوی regex
                                        if re.search(normalized_target, normalized_installed, re.IGNORECASE):
                                            return version
                                        
                                        # تطابق بر اساس شباهت
                                        if is_similar(normalized_target, normalized_installed, similarity_threshold):
                                            return version

                                except (FileNotFoundError, OSError):
                                    continue
                        except (OSError, PermissionError, ValueError):
                            continue
            except FileNotFoundError:
                continue

    return None
# مثال استفاده فقط برای نمایش:
# if __name__ == "__main__":
#     all_programs = display_installed_programs()