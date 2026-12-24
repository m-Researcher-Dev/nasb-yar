from utils.selenium_seting import (
    create_driver,
    wait_for_element,
    human_sleep,
    human_type,
    scroll_to_bottom,
    wait_for_elements,
)
from utils.get_html import extract_download_link
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.by import By
import re, sys, os


from ddgs import DDGS
from openai import OpenAI
import re
import urllib.parse
from unidecode import unidecode
from itertools import zip_longest


# با مشخصات سیستم در هوش مصنوعی جستجو می‌کند
def AI_search(
    prompt: str,
    API=True,
):
    if API:
        print(prompt)
        api_key = os.getenv("NASBYAR_AI_API_KEY") or os.getenv("OPENAI_API_KEY", "")
        if not api_key:
            raise RuntimeError(
                "AI API key is not configured; set NASBYAR_AI_API_KEY or OPENAI_API_KEY"
            )
        base_url = os.getenv("NASBYAR_AI_BASE_URL", "https://api.gapgpt.app/v1")
        client = OpenAI(base_url=base_url, api_key=api_key)

        response = client.chat.completions.create(
            model="deepseek-chat", messages=[{"role": "user", "content": prompt}]
        )
        # print(response)
        return response.choices[0].message.reasoning_content

    elif not API:
        driver = create_driver(headless=True)
        try:
            driver.get("https://copilot.microsoft.com/    ")
            human_sleep(2, 3)

            input_element = wait_for_element(driver, By.ID, "userInput")
            if not input_element:
                print("Input element not found.")
                return None

            human_type(input_element, prompt)
            human_sleep(1, 2)
            input_element.send_keys(Keys.ENTER)
            human_sleep(15, 20)  # Increased timeout for AI processing

            response_container = wait_for_element(
                driver, By.CSS_SELECTOR, "div[class='ac-container']", timeout=60
            )
            if response_container:
                print("AI Response:\n", response_container.text)
                return response_container.text
            else:
                print("AI response not found.")
                return None

        finally:
            driver.quit()
    return None


def search_google(query, app_name, site=None):
    results = []
    print(f"DEBUG: Original query = '{query}'", file=sys.stderr, flush=True)

    try:
        with DDGS() as ddgs:
            # 🧹 پاکسازی app_name
            app_name = app_name.strip()

            # 🧹 پاکسازی و اصلاح site
            if site:
                site = site.strip().lower()
                # حذف http/https و اسلش‌های اضافه
                if site.startswith("http"):
                    from urllib.parse import urlparse

                    parsed = urlparse(site)
                    site = parsed.netloc  # مثلاً p30download.ir

                # اگر .ir نداشت، اضافه کن (البته اختیاری — بعضی سایت‌ها .com هم دارن)
                if site and not site.endswith((".ir", ".com", ".org", ".net")):
                    site += ".ir"

            # 🧠 ساخت عبارت جستجوی ساده و دقیق
            search_term = f"دانلود {app_name}"
            if site:
                search_term += f" site:{site}"
            else:
                search_term += " site:.ir"

            print(f"DEBUG: Final search term: '{search_term}'", file=sys.stderr)

            # 🌐 استفاده از موتورهای مناسب
            backends = "brave,duckduckgo,yandex,mullvad_google"
            search_results = list(
                ddgs.text(search_term, max_results=15, backend=backends)
            )

            for result in search_results:
                url = result["href"]
                print(f"DEBUG: Found URL: {url}", file=sys.stderr)
                if result == search_results[0]:
                    results.append(url)
                # ✅ فیلتر نهایی: فقط اگر site داده شده و در URL نیست، اسکیپ کن
                if site and site not in url:
                    print(f"DEBUG: Skipped (not from {site}): {url}", file=sys.stderr)
                    continue

                # ✅ تطبیق هوشمند
                if is_app_in_url(app_name, url) or is_app_in_url(
                    app_name, result.get("title", "")
                ):
                    print(f"DEBUG: ✅ Matched: {url}", file=sys.stderr)
                    results.append(url)

            # اگر نتیجه‌ای پیدا نشد، اولین لینک رو برگردون
            if not results and search_results:
                fallback_url = search_results[0]["href"]
                print(
                    f"DEBUG: No direct match, returning first result: {fallback_url}",
                    file=sys.stderr,
                )
                return [fallback_url]

    except Exception as e:
        print(f"DDGS search error: {str(e)}", file=sys.stderr)
        return "internet not access"

    return results


def get(list_links,app_name, system_arch, windows_version):
    if not list_links:
        return None
    driver = create_driver(headless=True)
    CSS_SELECTOR_control = {
        "soft98.ir": 'dl[class="cbdmd118"][id="dbdll"]',
        "www.yasdl.com": 'ul[class="desc-text tab-content row"] > strong',
        "p30download.ir": '[id="dlbox"]',
    }
    try:
        for link in list_links:
            try:
                driver.get(link)
                scroll_to_bottom(driver)
                human_sleep(0.5, 1)
                for key, value in CSS_SELECTOR_control.items():
                    if key in link:
                        link_elemnt = wait_for_element(
                            driver, By.CSS_SELECTOR, value, timeout=50
                        )
                        if link_elemnt:
                            outer_html = link_elemnt.get_attribute("outerHTML")
                            download_link = extract_download_link(outer_html,app_name, system_arch, windows_version)
                            if download_link:
                                return download_link
                            else:
                                continue
                human_sleep(0.5, 1)
            except Exception as e:
                print(f"Error processing {link}: {str(e)}")
    except:
        pass


def normalize_text(text):
    text = text.lower()
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"[^a-z0-9\s\-_]", "", text)
    return text


def is_app_in_url(app_name, url):
    try:
        decoded_url = urllib.parse.unquote(url, encoding="utf-8").lower()
    except Exception:
        decoded_url = url.lower()

    normalized_app = normalize_text(app_name)

    patterns = [
        re.escape(normalized_app),
        re.escape(normalized_app.replace(" ", "-")),
        re.escape(normalized_app.replace(" ", "_")),
        re.escape(normalized_app.replace(" ", "")),
        re.escape(unidecode(normalized_app)),
        re.escape(unidecode(normalized_app).replace(" ", "-")),
    ]

    unique_patterns = set(filter(None, patterns))

    for pattern in unique_patterns:
        if re.search(pattern, decoded_url):
            return True
    return False
