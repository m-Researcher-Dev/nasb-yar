

from translate import Translator
import time

def is_persian(text: str) -> bool:
    """
    بررسی می‌کند که آیا متن ورودی فارسی است یا خیر.

    Args:
        text (str): متن ورودی.

    Returns:
        bool: True اگر متن شامل کاراکتر فارسی باشد، False در غیر این صورت.
    """
    for ch in text:
        if '\u0600' <= ch <= '\u06FF' or '\u0750' <= ch <= '\u077F':
            return True
    return False

def translate_text_custom(text: str, max_retries=3, delay=1) -> str:
    """
    متن را به صورت خودکار بین فارسی و انگلیسی ترجمه می‌کند (بر اساس زبان ورودی).

    Args:
        text (str): متن ورودی برای ترجمه.
        max_retries (int): حداکثر تعداد تلاش مجدد در صورت خطا.
        delay (int): تاخیر اولیه بین تلاش‌ها (ثانیه).

    Returns:
        str: متن ترجمه‌شده یا پیام خطا.
    """
    if not text:
        return "[خطا] متن خالی است"

    translator = Translator(from_lang="fa", to_lang="en") if is_persian(text) else Translator(from_lang="en", to_lang="fa")

    for attempt in range(max_retries):
        try:
            translated = translator.translate(text)
            return translated
        except Exception as e:
            if attempt < max_retries - 1:
                time.sleep(delay * (2 ** attempt))  # Exponential backoff
            else:
                return f"[خطا در ترجمه] {e}"
def check_language(text):
    """
    زبان متن را بر اساس وجود کاراکتر فارسی تشخیص می‌دهد.

    Args:
        text (str): متن ورودی.

    Returns:
        str: 'fa' اگر متن فارسی باشد، 'en' در غیر این صورت.
    """
    # اگر حداقل یک حرف فارسی بین کدهای یونیکد فارسی پیدا شود
    for char in text:
        if '\u0600' <= char <= '\u06FF':
            return "fa"
    return "en"

# print(translate_text_custom("سلام دنیا") ) # تست ترجمه از فارسی به انگلیسی