import re
from bs4 import BeautifulSoup
from typing import Dict, List, Optional
from urllib.parse import urlparse, unquote


class UniversalDownloadLinkExtractor:
    def __init__(self, html: str):
        # حذف فاصله‌های اضافی درون مقادیر href و src
        html = re.sub(
            r'(href|src)\s*=\s*["\']([^"\']*)\s*["\']',
            lambda m: f'{m.group(1)}="{m.group(2).strip()}"',
            html,
        )
        self.soup = BeautifulSoup(html, "html.parser")

        # شناسه‌های منحصر به فرد برای هر سایت
        self.SITE_SIGNATURES = {
            "p30download": [
                {"tag": "p", "attrs": {"dir": "rtl"}},
                {"text": "مگابایت", "probability": 0.9},
                {
                    "tag": "img",
                    "attrs": {"src": lambda x: x and "p30download.ir" in x},
                    "probability": 0.8,
                },
                {
                    "tag": "a",
                    "attrs": {"href": lambda x: x and "sharezilla.ir" in x},
                    "probability": 0.95,
                },
            ],
            "soft98": [
                {"tag": "dl", "attrs": {"class": "cbdmd118", "id": "dbdll"}},
                {"text": "دانلود", "probability": 0.8},
            ],
            "yasdl": [
                {"tag": "ul", "attrs": {"class": "desc-text tab-content row"}},
                {"tag": "strong"},
                {"text": "Direct Download", "probability": 0.7},
            ],
        }
        self.arch_keywords = {
            "x64": ["64-bit", "x64", "amd64", "۶۴ بیت", "64 بیت", "win64"],
            "x86": ["32-bit", "x86", "i386", "۳۲ بیت", "32 بیت", "win32"],
            "arm64": ["arm64", "aarch64", "arm"],
        }
        self.platform_keywords = {
            "windows": ["windows", "win", "ویندوز"],
            "mac": ["mac", "macos", "اپل", "مک"],
            "linux": ["linux", "لینوکس"],
        }
        self.version_types = {
            "installer": ["install", "setup", "نصب"],
            "portable": ["portable", "پرتابل", "بدون نصب", "قابل حمل"],
        }

    def _detect_site_type(self) -> str:
        """تشخیص نوع سایت بر اساس ساختار HTML"""
        max_score = 0
        detected_site = "unknown"
        for site_name, signatures in self.SITE_SIGNATURES.items():
            current_score = 0
            for sig in signatures:
                prob = sig.get("probability", 0.7)
                if "tag" in sig and "attrs" in sig:
                    if self.soup.find(sig["tag"], attrs=sig["attrs"]):
                        current_score += prob
                elif "text" in sig:
                    if self.soup.find(string=re.compile(sig["text"], re.IGNORECASE)):
                        current_score += prob
            if current_score > max_score:
                max_score = current_score
                detected_site = site_name
        return detected_site if max_score > 1.0 else "unknown"

    def _get_download_containers(self) -> list:
        """یافتن بخش‌های حاوی لینک‌های دانلود بر اساس نوع سایت"""
        site_type = self._detect_site_type()

        if site_type == "p30download":
            # بهبود سلکتور برای شناسایی لینک‌های دانلود واقعی
            selectors = [
                'p[dir="rtl"] a[href*="sharezilla.ir"]',
                'a[href*="sharezilla.ir"][href*="/d/"]',
                'a[href*=".exe"], a[href*=".zip"], a[href*=".rar"], a[href*=".7z"]',
            ]

            for selector in selectors:
                links = self.soup.select(selector)
                if links:
                    # فیلتر کردن لینک‌های غیردانلود
                    filtered_links = []
                    for link in links:
                        href = link.get("href", "")
                        if any(x in href for x in ["/d/", "/software/", "/ul/"]):
                            filtered_links.append(link)
                    if filtered_links:
                        return filtered_links

            # اگر با سلکتورهای بالا چیزی پیدا نشد، همه لینک‌های sharezilla را برگردان
            return self.soup.select('a[href*="sharezilla.ir"]')

        elif site_type == "soft98":
            return self.soup.select("dl.cbdmd118#dbdll a[href]")
        elif site_type == "yasdl":
            return self.soup.select("ul.desc-text.tab-content.row a[href]")
        else:
            # روش عمومی برای سایت‌های ناشناخته - بهبود یافته
            download_keywords = ["دانلود", "download", "داونلود", "ダウンロード"]
            file_extensions = [
                ".exe",
                ".zip",
                ".rar",
                ".7z",
                ".msi",
                ".dmg",
                ".pkg",
                ".deb",
            ]

            # روش 1: لینک‌هایی با متن حاوی کلمات کلیدی دانلود
            links_method1 = []
            for keyword in download_keywords:
                links = self.soup.find_all(
                    "a", href=True, string=re.compile(keyword, re.IGNORECASE)
                )
                links_method1.extend(links)

            # روش 2: لینک‌هایی که href آن‌ها شامل پسوندهای فایل است
            links_method2 = []
            for ext in file_extensions:
                links = self.soup.find_all(
                    "a", href=re.compile(re.escape(ext), re.IGNORECASE)
                )
                links_method2.extend(links)

            # روش 3: لینک‌هایی درون عناصر راست‌به‌چپ
            rtl_elements = self.soup.find_all(attrs={"dir": "rtl"})
            links_method3 = []
            for element in rtl_elements:
                links_method3.extend(element.find_all("a", href=True))

            # ترکیب و حذف تکراری‌ها
            all_links = links_method1 + links_method2 + links_method3
            unique_links = []
            seen_urls = set()

            for link in all_links:
                href = link.get("href", "")
                if (
                    href
                    and href not in seen_urls
                    and not href.startswith(("javascript:", "#"))
                ):
                    seen_urls.add(href)
                    unique_links.append(link)

            return unique_links

    def _extract_filename_from_url(self, url: str) -> str:
        """استخراج نام فایل از URL"""
        try:
            parsed_url = urlparse(url)
            path = unquote(parsed_url.path)
            filename = path.split("/")[-1] if "/" in path else path
            return filename
        except:
            return ""

    def extract_links(self) -> List[Dict]:
        """استخراج تمام لینک‌های دانلود با متادیتای کامل"""
        links = []
        containers = self._get_download_containers()

        for a in containers:
            if not a.get("href") or a["href"].startswith(("javascript:", "#")):
                continue

            href = a["href"]
            link_text = a.get_text(strip=True)
            filename = self._extract_filename_from_url(href)

            # تشخیص ویژگی‌های لینک
            link_data = {
                "url": href,
                "text": link_text,
                "filename": filename,
                "platform": self._detect_platform(link_text + " " + filename),
                "architecture": self._detect_architecture(link_text + " " + filename),
                "version_type": self._detect_version_type(link_text + " " + filename),
                "file_type": self._detect_file_type(href),
                "size": self._extract_size(link_text),
            }
            links.append(link_data)

        return links

    # متدهای کمکی
    def _detect_platform(self, text: str) -> str:
        text = text.lower()
        for platform, keywords in self.platform_keywords.items():
            if any(kw in text for kw in keywords):
                return platform
        return "unknown"

    def _detect_architecture(self, text: str) -> str:
        text = text.lower()
        if any(kw in text for kw in self.arch_keywords["x64"]):
            return "x64"
        if any(kw in text for kw in self.arch_keywords["x86"]):
            return "x86"
        if any(kw in text for kw in self.arch_keywords["arm64"]):
            return "arm64"
        return "unknown"

    def _detect_version_type(self, text: str) -> str:
        text = text.lower()
        for vtype, keywords in self.version_types.items():
            if any(kw in text for kw in keywords):
                return vtype
        return "unknown"

    def _detect_file_type(self, url: str) -> str:
        url = url.lower()
        extensions = {
            ".exe": "executable",
            ".msi": "msi",
            ".dmg": "dmg",
            ".pkg": "pkg",
            ".deb": "deb",
            ".rpm": "rpm",
            ".appimage": "appimage",
            ".zip": "zip",
            ".rar": "rar",
            ".7z": "7z",
            ".tar.": "tar",
        }
        for ext, file_type in extensions.items():
            if ext in url:
                return file_type
        return "unknown"

    def _extract_size(self, text: str) -> str:
        size_match = re.search(
            r"(\d+\.?\d*)\s*(مگابایت|MB|مگ|گیگابایت|GB|گیگ)", text, re.IGNORECASE
        )
        if size_match:
            size, unit = size_match.groups()
            unit = "MB" if any(u in unit.lower() for u in ["مگ", "mb"]) else "GB"
            return f"{size} {unit}"
        return "unknown"

    def get_best_link(
        self, target_arch: str = "x64", target_platform: str = "windows"
    ) -> Optional[Dict]:
        """دریافت بهترین لینک دانلود بر اساس معیارهای ورودی"""
        all_links = self.extract_links()
        if not all_links:
            return None

        # اولویت‌بندی لینک‌ها
        scored_links = []
        for link in all_links:
            # حذف لینک‌های کرک و غیردانلود
            if any(
                keyword in link["text"].lower()
                for keyword in ["کرک", "crack", "key", "patch"]
            ):
                continue

            if "کرک" in link["filename"].lower():
                continue

            score = 0
            # added
            if "part" in link["url"]:
                return all_links
            # تطابق معماری
            if link["architecture"] == target_arch:
                score += 100
            elif link["architecture"] == "unknown":
                score -= 30

            # تطابق پلتفرم
            if link["platform"] == target_platform:
                score += 50
            elif link["platform"] == "unknown":
                score -= 20

            # اولویت با فایل‌های ZIP (تغییر اصلی)
            if link["file_type"] == "zip":
                score += 50  # بالاترین امتیاز برای ZIP
            elif link["file_type"] in ["rar", "7z"]:
                score += 40  # امتیاز بالا برای سایر فایل‌های فشرده
            elif link["file_type"] == "executable":
                score += 30  # امتیاز متوسط برای فایل‌های اجرایی
            elif link["file_type"] == "msi":
                score += 25
            elif link["file_type"] != "unknown":
                score += 10

            # نوع نسخه
            if link["version_type"] in ["installer", "unknown"]:
                score += 20
            elif link["version_type"] == "portable":
                score += -100

            # امتیاز اضافی برای لینک‌های مستقیم (بدون صفحه میانی)
            if any(x in link["url"] for x in [".exe", ".zip", ".rar", ".7z"]):
                score += 15

            scored_links.append((score, link))

        # برگرداندن بهترین لینک
        if not scored_links:
            return None

        scored_links.sort(reverse=True, key=lambda x: x[0])
        return scored_links[0][1]


# تابع اصلی برای استفاده خارجی
def extract_download_link(
    html: str, app_name: str, target_arch: str = "x64", target_platform: str = "windows"
) -> Optional[str]:
    """
    استخراج بهترین لینک دانلود از HTML
    پارامترها:
        html: محتوای HTML
        target_arch: معماری مورد نظر (پیش‌فرض: x64)
        target_platform: پلتفرم مورد نظر (پیش‌فرض: windows)
    نتیجه:
        آدرس URL لینک دانلود یا None در صورت عدم یافتن
    """
    parts_list = []
    try:
        extractor = UniversalDownloadLinkExtractor(html)
        best_link = extractor.get_best_link(
            target_arch=target_arch.lower(),
            target_platform=target_platform.lower(),
        )
        if type(best_link) is list:
            for i in best_link:
                if "part" in i["url"].lower() and "FitGirl".lower() in i["url"].lower():

                    print(i["url"], i["size"])
                    parts_list.append(i["url"])
            return parts_list

        if app_name.lower() in best_link["url"].lower():
            return best_link["url"] if best_link else None
        else:
            return None
            
    except Exception as e:
        print(f"خطا در استخراج لینک: {str(e)}")
        return None
