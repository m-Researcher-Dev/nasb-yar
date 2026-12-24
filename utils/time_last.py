
import os , time
import glob
from datetime import datetime, timedelta
FILENAME = "data/time_last.txt"
TIME_FORMAT = "%Y-%m-%d %H:%M:%S"
FILE_TO_DELETE = ["data/*.json", "data/*.txt"]  # الگوهای فایل برای حذف
RETENTION_PERIOD = timedelta(weeks=2)

def save_first_and_last_time():
    """
    زمان اولین و آخرین اجرا را در فایل متنی ذخیره می‌کند.

    اگر فایل وجود نداشته باشد، هر دو زمان را مقداردهی اولیه می‌کند.
    در غیر این صورت، فقط زمان آخرین اجرا را به‌روزرسانی می‌کند.

    بازگشتی ندارد.
    """
    now_str = datetime.now().strftime(TIME_FORMAT)
    if not os.path.isfile(FILENAME):
        with open(FILENAME, "w", encoding="utf-8") as file:
            file.write(f"{now_str}\n{now_str}\n")
        return
    with open(FILENAME, "r+", encoding="utf-8") as file:
        lines = file.readlines()
        if len(lines) < 2:
            first_time = lines[0].strip() if lines else now_str
            lines = [first_time + "\n", now_str + "\n"]
        else:
            lines[1] = now_str + "\n"
        file.seek(0)
        file.writelines(lines)
        file.truncate()

def check_expiry_and_delete():
    """
    بررسی می‌کند که آیا مدت زمان نگهداری فایل‌ها به پایان رسیده است یا نه.
    در صورت پایان، فایل‌های قدیمی را حذف و فایل زمان‌بندی را نیز پاک می‌کند.

    بازگشتی ندارد.
    """
    if not os.path.isfile(FILENAME):
        return
    try:
        with open(FILENAME, "r", encoding="utf-8") as file:
            lines = [line.strip() for line in file.readlines() if line.strip()]
            if len(lines) < 1:
                return
            first_time = datetime.strptime(lines[0], TIME_FORMAT)
    except Exception as e:
        print(f"⚠️ خطا در بررسی تاریخ‌ها: {e}")
        return
    # محاسبه مدت زمان سپری شده
    time_passed = datetime.now() - first_time
    print(f"مدت زمان سپری شده: {time_passed} (حد آستانه: {RETENTION_PERIOD})")
    if time_passed >= RETENTION_PERIOD:
        print("حذف فایل‌های قدیمی...")
        for pattern in FILE_TO_DELETE:
            # پیدا کردن تمام فایل‌هایی که با الگو مطابقت دارند
            for file_path in glob.glob(pattern):
                try:
                    os.remove(file_path)
                    print(f"🧹 فایل قدیمی {file_path} حذف شد.")
                    time.sleep(2)
                except Exception as e:
                    print(f"⚠️ خطا در حذف فایل {file_path}: {e}")
        # پس از حذف فایل‌ها، فایل زمان‌بندی را هم حذف کنید یا ریست کنید
        try:
            os.remove(FILENAME)
            print("فایل زمان‌بندی هم حذف شد.")
        except Exception as e:
            print(f"⚠️ خطا در حذف فایل زمان‌بندی: {e}")

# اجرای توابع
save_first_and_last_time()
check_expiry_and_delete()