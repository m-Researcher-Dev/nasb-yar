import multiprocessing
from pathlib import Path
import shutil
import zipfile
import py7zr
import rarfile
from typing import Optional, List
import os
import re

# بررسی و تنظیم مسیر unrar
try:
    rarfile.tool_setup()
except:
    print("⚠️  هشدار: ابزار unrar یافت نشد. تلاش برای پیدا کردن دستی...")
    possible_paths = [
        r"utils\UnRAR.exe",
        r"/usr/bin/unrar",
        r"/usr/local/bin/unrar",
        r"/opt/homebrew/bin/unrar",
        r"C:\\Program Files\\WinRAR\\UnRAR.exe",
        r"C:\\Program Files (x86)\\WinRAR\\UnRAR.exe",
    ]
    
    for path in possible_paths:
        if os.path.exists(path):
            rarfile.UNRAR_TOOL = path
            print(f"✅ ابزار unrar پیدا شد: {path}")
            break
    else:
        print("❌ ابزار unrar یافت نشد. لطفاً آن را نصب کنید.")


def is_multi_volume_rar(file_path: Path) -> bool:
    """بررسی می‌کند که آیا فایل بخشی از یک RAR چندپاره است"""
    pattern = r'\.part(\d+)\.rar$'
    return re.search(pattern, file_path.name.lower()) is not None


def get_rar_volume_number(file_path: Path) -> int:
    """شماره پارت فایل RAR را برمی‌گرداند"""
    pattern = r'\.part(\d+)\.rar$'
    match = re.search(pattern, file_path.name.lower())
    return int(match.group(1)) if match else 1


def get_main_volume_file(files: List[Path]) -> Optional[Path]:
    """فایل پارت اصلی (part1) را پیدا می‌کند"""
    for file in files:
        if get_rar_volume_number(file) == 1:
            return file
    return None


def extract_archive(
    file_path: str,
    output_dir: Optional[str] = None,
    passwords: Optional[List[str]] = None,
) -> bool:
    """
    فایل فشرده را استخراج می‌کند
    """
    try:
        file_path = Path(file_path)
        
        if not is_archive_file(file_path):
            print(f"❌ خطا: فایل '{file_path.name}' یک فایل فشرده معتبر نیست")
            return False

        output_dir = Path(output_dir) if output_dir else file_path.parent / file_path.stem
        output_dir.mkdir(parents=True, exist_ok=True)

        passwords = passwords or [None]

        if file_path.suffix.lower() == ".rar":
            return _extract_rar(file_path, output_dir, passwords)
        elif file_path.suffix.lower() == ".zip":
            return _extract_zip(file_path, output_dir, passwords)
        elif file_path.suffix.lower() == ".7z":
            return _extract_7z(file_path, output_dir, passwords)
        else:
            shutil.unpack_archive(str(file_path), str(output_dir))
            return True

    except Exception as e:
        print(f"❌ خطا در استخراج: {e}")
        return False


def is_archive_file(file_path: Path) -> bool:
    """بررسی می‌کند که آیا فایل یک فایل فشرده معتبر است"""
    archive_extensions = [
        ".zip", ".7z", ".rar", ".tar", ".gz", ".bz2", ".xz",
        ".tar.gz", ".tgz", ".tar.bz2", ".tbz2", ".tar.xz", ".txz"
    ]

    if file_path.suffix.lower() in archive_extensions:
        return True

    try:
        if zipfile.is_zipfile(file_path):
            return True
        if hasattr(rarfile, 'is_rarfile') and rarfile.is_rarfile(str(file_path)):
            return True
        if py7zr.is_7zfile(str(file_path)):
            return True
    except Exception:
        pass

    return False


def _extract_zip(file_path: Path, output_dir: Path, passwords: list) -> bool:
    """استخراج فایل ZIP"""
    with zipfile.ZipFile(file_path) as zip_ref:
        for pwd in passwords:
            try:
                pwd_bytes = pwd.encode() if pwd else None
                zip_ref.extractall(output_dir, pwd=pwd_bytes)
                print(f"✅ ZIP استخراج شد: {file_path.name}")
                return True
            except (RuntimeError, zipfile.BadZipFile):
                continue
    return False


def _extract_7z(file_path: Path, output_dir: Path, passwords: list) -> bool:
    """استخراج فایل 7z"""
    for pwd in passwords:
        try:
            with py7zr.SevenZipFile(file_path, password=pwd) as zip_ref:
                zip_ref.extractall(output_dir)
            print(f"✅ 7z استخراج شد: {file_path.name}")
            return True
        except (py7zr.Bad7zFile, py7zr.PasswordRequired):
            continue
    return False


def _extract_rar(file_path: Path, output_dir: Path, passwords: list) -> bool:
    """استخراج فایل RAR"""
    try:
        if not hasattr(rarfile, 'UNRAR_TOOL') or not os.path.exists(rarfile.UNRAR_TOOL):
            print("❌ ابزار unrar یافت نشد. لطفاً آن را نصب کنید.")
            return False
        
        with rarfile.RarFile(file_path) as rar_ref:
            # بررسی آیا فایل چندپاره است
            if rar_ref.needs_password():
                print(f"🔒 فایل RAR نیاز به رمز عبور دارد: {file_path.name}")
            
            for pwd in passwords:
                try:
                    rar_ref.extractall(output_dir, pwd=pwd)
                    print(f"✅ RAR استخراج شد: {file_path.name}")
                    return True
                except rarfile.RarWrongPassword:
                    print(f"❌ رمز عبور اشتباه برای: {file_path.name}")
                    continue
                except rarfile.PasswordRequired:
                    if pwd is None:
                        continue
                    else:
                        continue
                except rarfile.BadRarFile as e:
                    print(f"❌ فایل RAR آسیب دیده است: {file_path.name} - {e}")
                    return False
                except Exception as e:
                    if "Need to start from first volume" in str(e):
                        print(f"ℹ️  فایل بخشی از RAR چندپاره است: {file_path.name}")
                        return False
                    raise e
    except rarfile.NeedFirstVolume as e:
        print(f"ℹ️  نیاز به فایل اول برای استخراج: {file_path.name}")
        return False
    except Exception as e:
        print(f"❌ خطا در استخراج فایل RAR {file_path.name}: {e}")
        return False
    
    print(f"❌ استخراج فایل RAR ناموفق بود: {file_path.name}")
    return False


def extract_multiple_archives_smart(archive_files, output_base_dir, passwords=None):
    if passwords is None:
        passwords = [None]
    
    output_path = Path(output_base_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    # تبدیل به Path و گروه‌بندی فایل‌ها
    archive_paths = [Path(f) for f in archive_files]
    
    # جدا کردن فایل‌های RAR چندپاره از بقیه
    multi_volume_rar_groups = {}
    other_files = []
    
    for file_path in archive_paths:
        if file_path.suffix.lower() == '.rar' and is_multi_volume_rar(file_path):
            # پیدا کردن نام پایه (بدون شماره پارت)
            base_name = re.sub(r'\.part\d+\.rar$', '', file_path.name.lower())
            if base_name not in multi_volume_rar_groups:
                multi_volume_rar_groups[base_name] = []
            multi_volume_rar_groups[base_name].append(file_path)
        else:
            other_files.append(file_path)
    successful = 0
    
    # استخراج فایل‌های RAR چندپاره (فقط پارت اول)
    for base_name, volume_files in multi_volume_rar_groups.items():
        print(f"\n📦 پردازش مجموعه RAR چندپاره: {base_name}")
        
        # مرتب کردن بر اساس شماره پارت
        volume_files.sort(key=get_rar_volume_number)
        
        # پیدا کردن پارت اول
        main_volume = get_main_volume_file(volume_files)
        
        if main_volume:
            print(f"🔍 پیدا شد پارت اول: {main_volume.name}")
            print(f"📁 دایرکتوری خروجی: {output_path / main_volume.stem}")
            
            # استخراج فقط پارت اول (بقیه به طور خودکار استفاده می‌شوند)
            if extract_archive(str(main_volume), str(output_path / main_volume.stem), passwords):
                successful += 1
                print(f"✅ مجموعه RAR با موفقیت استخراج شد: {base_name}")
            else:
                print(f"❌ خطا در استخراج مجموعه RAR: {base_name}")
        else:
            print(f"❌ پارت اول برای مجموعه {base_name} یافت نشد!")
    
    # استخراج فایل‌های دیگر
    for file_path in other_files:
        extract_dir = output_path / file_path.stem
        
        if extract_archive(str(file_path), str(extract_dir), passwords):
            successful += 1
            print(f"✅ استخراج شد: {file_path.name}")
        else:
            print(f"❌ استخراج ناموفق: {file_path.name}")
    
    print(f"\n📊 نتایج استخراج: {successful} از {len(archive_files)} فایل با موفقیت پردازش شدند")
    return successful


def extract_multiple_archives_fixed(archive_files, output_base_dir, passwords=None):
    
    output_path = Path(output_base_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    # گروه‌بندی فایل‌های RAR چندپاره
    rar_groups = {}
    other_files = []
    
    for file_path in [Path(f) for f in archive_files]:
        if file_path.suffix.lower() == '.rar' and is_multi_volume_rar(file_path):
            base_name = re.sub(r'\.part\d+\.rar$', '', file_path.name)
            if base_name not in rar_groups:
                rar_groups[base_name] = []
            rar_groups[base_name].append(file_path)
        else:
            other_files.append(file_path)
    
    successful = 0
    
    # پردازش فایل‌های RAR چندپاره
    for base_name, volume_files in rar_groups.items():
        print(f"\n📦 پردازش مجموعه RAR: {base_name}")
        
        # مرتب کردن پارت‌ها
        volume_files.sort(key=get_rar_volume_number)
        
        # پیدا کردن پارت اول
        first_volume = None
        for vol in volume_files:
            if get_rar_volume_number(vol) == 1:
                first_volume = vol
                break
        
        if not first_volume:
            print(f"❌ پارت اول برای {base_name} پیدا نشد!")
            continue
        
        # ایجاد پوشه خروجی مشترک
        common_dir = output_path / base_name
        
        # فقط پارت اول رو استخراج کن
        if _extract_rar(first_volume, common_dir, passwords):
            successful += 1
            print(f"✅ مجموعه کامل استخراج شد: {base_name}")
        else:
            print(f"❌ خطا در استخراج مجموعه: {base_name}")
    
    # پردازش فایل‌های دیگر
    for file_path in other_files:
        extract_dir = output_path / file_path.stem
        if extract_archive(str(file_path), str(extract_dir), passwords):
            successful += 1
    
    return successful


# مثال استفاده از کد:
