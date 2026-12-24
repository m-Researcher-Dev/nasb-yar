import subprocess
import sys
import requests
from tqdm import tqdm
import os
import ctypes
import platform
import winreg

def get_chrome_info_from_registry():
    """دریافت اطلاعات کامل کروم از رجیستری"""
    
    chrome_identifiers = [
        "Google Chrome",  # شناسه اصلی
        "Chrome",         # شناسه جایگزین
    ]
    
    found_chrome = []
    
    # کلیدهای رجیستری برای بررسی
    registry_locations = [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall")
    ]
    
    for hive, uninstall_path in registry_locations:
        try:
            with winreg.OpenKey(hive, uninstall_path) as key:
                i = 0
                while True:
                    try:
                        subkey_name = winreg.EnumKey(key, i)
                        subkey_full_path = f"{uninstall_path}\\{subkey_name}"
                        
                        try:
                            with winreg.OpenKey(hive, subkey_full_path) as subkey:
                                # خواندن مقادیر مهم
                                info = {'registry_path': subkey_full_path, 'hive': 'HKLM' if hive == winreg.HKEY_LOCAL_MACHINE else 'HKCU'}
                                
                                try:
                                    info['display_name'] = winreg.QueryValueEx(subkey, "DisplayName")[0]
                                except FileNotFoundError:
                                    i += 1
                                    continue
                                
                                # بررسی آیا این کروم است
                                display_name_lower = info['display_name'].lower()
                                is_chrome = any(identifier.lower() in display_name_lower for identifier in chrome_identifiers)
                                
                                if is_chrome:
                                    # خواندن اطلاعات اضافی
                                    try:
                                        info['display_version'] = winreg.QueryValueEx(subkey, "DisplayVersion")[0]
                                    except FileNotFoundError:
                                        pass
                                    
                                    try:
                                        info['install_location'] = winreg.QueryValueEx(subkey, "InstallLocation")[0]
                                    except FileNotFoundError:
                                        pass
                                    
                                    try:
                                        info['publisher'] = winreg.QueryValueEx(subkey, "Publisher")[0]
                                    except FileNotFoundError:
                                        pass
                                    
                                    try:
                                        info['uninstall_string'] = winreg.QueryValueEx(subkey, "UninstallString")[0]
                                    except FileNotFoundError:
                                        pass
                                    
                                    found_chrome.append(info)
                        except (OSError, FileNotFoundError):
                            pass
                        
                        i += 1
                    except OSError:
                        break
        except FileNotFoundError:
            continue
    
    return found_chrome

def comprehensive_chrome_detection():
    """بررسی جامع با ترکیب رجیستری و مسیرهای فایل"""
    
    results = {
        'via_registry': [],
        'via_file_system': [],
        'is_installed': False
    }
    
    # 1. بررسی از طریق رجیستری
    if platform.system() == "Windows":
        registry_entries = get_chrome_info_from_registry()
        results['via_registry'] = registry_entries
        results['is_installed'] = len(registry_entries) > 0
    
    # 2. اگر از طریق رجیستری پیدا نشد، بررسی مسیرهای فایل
    if not results['is_installed']:
        # بررسی مسیرهای معمول نصب
        common_paths = []
        if platform.system() == "Windows":
            common_paths = [
                os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
                os.path.expandvars(r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"),
            ]
        
        for path in common_paths:
            if os.path.exists(path):
                results['via_file_system'].append(path)
                results['is_installed'] = True
    
    return results

def restart_as_admin():
    """
    اگر برنامه با دستور ادمین اجرا نشده باشد،
    همان برنامه را با دستور ادمین دوباره اجرا می‌کند و از نسخه فعلی خارج می‌شود.
    """
    try:
        if not ctypes.windll.shell32.IsUserAnAdmin():
            script_path = os.path.abspath(sys.argv[0])
            params = ' '.join([f'"{arg}"' for arg in sys.argv[1:]])
            
            ctypes.windll.shell32.ShellExecuteW(
                None,
                "runas",
                sys.executable,
                f'"{script_path}" {params}',
                None,
                1
            )
            sys.exit(0)
    except Exception as e:
        print(f"خطا در اجرای مجدد: {e}")
        return False
    return True

def get_python_version():
    """دریافت نسخه پایتون نصب شده"""
    try:
        result = subprocess.run(["python", "--version"], capture_output=True, text=True, shell=True)
        return result.stdout.strip()
    except:
        return "Python version is not detectable"

def download_file_with_progress(url, filename):
    try:
        print("Connecting to server...")
        response = requests.get(url, stream=True, timeout=30)
        response.raise_for_status()
        
        total_size = int(response.headers.get("content-length", 0))
        
        with open(filename, "wb") as file:
            if total_size == 0:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        file.write(chunk)
            else:
                with tqdm(total=total_size, unit='B', unit_scale=True, desc=filename) as pbar:
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk:
                            file.write(chunk)
                            pbar.update(len(chunk))

        print(f"\n✅ Download completed: {filename}")
        if total_size > 0:
            print(f"📁 File size: {total_size / (1024**2):.2f} MB")

    except requests.exceptions.RequestException as e:
        print(f"❌ Server connection error: {e}")
    except Exception as e:
        print(f"❌ Unknown error: {e}")

def install_python(name):
    command = f'cmd /c "{name}" /quiet InstallAllUsers=0 PrependPath=1 Include_test=0'
    result = subprocess.run(command, shell=True, capture_output=True, text=True)
    print(result.stdout)
    if result.stderr:
        print(result.stderr)

def open_file():
    subprocess.run(["python", "app.py"], shell=True)

def pip_install_requirements():
    list_installed = []
    requirements = []
    install = ["pip", "install"]
    is_install = ["pip", "freeze"]
    
    try:
        result = subprocess.run(is_install, capture_output=True, text=True, shell=True)
        for i in result.stdout.split("\n"):
            if i.strip():
                list_installed.append(i.split("==")[0])
    except Exception as e:
        print(f"Error checking installed packages: {e}")
        return
    
    numbers_library = 0
    numbers_library_installed = 0
    
    try:
        with open("requirements.txt", "r") as f:
            for i in f.readlines():
                library = i.strip().split("==")[0]
                if library and not library.startswith("#"):
                    requirements.append(library)
                    numbers_library += 1
                    if library in list_installed:
                        numbers_library_installed += 1
    except FileNotFoundError:
        print("requirements.txt not found")
        return
    except Exception as e:
        print(f"Error reading requirements: {e}")
        return
    
    if numbers_library_installed != numbers_library:
        for req in requirements:
            if req not in list_installed:
                install.append(req)
        try:
            result = subprocess.run(install, capture_output=True, text=True, shell=True)
            print(result.stdout)
            if result.stderr:
                print(result.stderr)
        except Exception as e:
            print(f"Error installing requirements: {e}")

def chrome():
    # ابتدا بررسی می‌کنیم کروم نصب هست یا نه
    detection_result = comprehensive_chrome_detection()
    
    if not detection_result['is_installed']:
        print("Chrome not found, installing...")
        
        url = r"https://dl.google.com/tag/s/appguid%3D%7B8A69D345-D564-463C-AFF1-A69D9E530F96%7D%26iid%3D%7B28A8D3B7-9FEC-C571-1FEA-DED674304455%7D%26lang%3Dfa%26browser%3D4%26usagestats%3D1%26appname%3DGoogle%2520Chrome%26needsadmin%3Dprefers%26ap%3Dx64-statsdef_1%26installdataindex%3Dempty/update2/installers/ChromeSetup.exe"
        filename = "ChromeSetup.exe"
        
        download_file_with_progress(url, filename)
        
        # نصب کروم
        if os.path.exists(filename):
            try:
                subprocess.run(f'"{filename}" /silent /install', shell=True)
                print("Chrome installation started...")
                
                # منتظر می‌مانیم تا نصب کامل شود
                import time
                time.sleep(10)
                
            except Exception as e:
                print(f"Error installing Chrome: {e}")
        else:
            print("Chrome installer not found")
    else:
        print("Chrome is already installed")
        
        

def main():
    restart_as_admin()
    
    version = get_python_version()
    print(f"Python version: {version}")
    
    # بررسی نسخه پایتون
    if version != "Python 3.13.3":
        version_str = "python 0.0.0"
    else:
        version_str = version
    
    try:
        version_num = version_str.split(" ")[1]
        splitversion = version_num.split(".")
        print(f"Version: {version_num}")
        
        is_python = (int(splitversion[0]) < 3) or (int(splitversion[1]) < 10)
        
        if is_python:
            print("Downloading and installing Python...")
            is_64bit = sys.maxsize > 2**32
            if is_64bit:
                url = "https://www.python.org/ftp/python/3.13.3/python-3.13.3-amd64.exe"
            else:
                url = "https://www.python.org/ftp/python/3.13.3/python-3.13.3.exe"
            
            filedownloaded = False
            filename = url.split("/")[-1]
            
            for file in os.listdir():
                if filename in file:
                    print("Python installer already downloaded")
                    filedownloaded = True
                    break
            
            if not filedownloaded:
                download_file_with_progress(url, filename)
            
            install_python(filename)
        else:
            print("Python version is up to date")
            
    except Exception as e:
        print(f"Error in Python version check: {e}")
        # در صورت خطا ادامه می‌دهیم
    
    # آپگرید pip
    try:
        subprocess.run(["python", "-m", "pip", "install", "--upgrade", "pip"], shell=True)
    except Exception as e:
        print(f"Error upgrading pip: {e}")
    
    # نصب requirements
    pip_install_requirements()
    
    # بررسی و نصب کروم
    chrome()
    open_file()

if __name__ == "__main__":
    main()