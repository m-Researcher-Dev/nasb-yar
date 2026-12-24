import json
import os
import re
from functools import total_ordering
from typing import List, Dict, Optional, Union, Pattern


@total_ordering
class Version:
    """کلاس برای مدیریت و مقایسه نسخه‌های نرم‌افزاری"""
    
    def __init__(self, version_str: str):
        self.components: List[Union[int, str]] = []
        
        if version_str == "unknown":
            return
            
        parts = version_str.split('.')
        for part in parts:
            self.components.append(self._parse_component(part))
    
    def _parse_component(self, part: str) -> Union[int, str]:
        """تبدیل جزء نسخه به عدد در صورت امکان"""
        try:
            return int(part)
        except ValueError:
            return part
    
    def __eq__(self, other) -> bool:
        if not isinstance(other, Version):
            return NotImplemented
        return self.components == other.components
    
    def __lt__(self, other) -> bool:
        if not isinstance(other, Version):
            return NotImplemented
            
        # مدیریت حالت unknown
        if not self.components and not other.components:
            return False
        if not self.components:
            return True
        if not other.components:
            return False
            
        # مقایسه جزء به جزء
        for a, b in zip(self.components, other.components):
            if a == b:
                continue
            
            # مقایسه انواع مختلف
            type_order = {(int, int): lambda x, y: x < y,
                         (int, str): lambda x, y: False,
                         (str, int): lambda x, y: True,
                         (str, str): lambda x, y: x < y}
            
            comparator = type_order.get((type(a), type(b)))
            if comparator:
                return comparator(a, b)
        
        return len(self.components) < len(other.components)
    
    def __hash__(self) -> int:
        """متد hash برای قابلیت استفاده در ساختارهای دادۀ هش‌شونده"""
        return hash(tuple(
            (i, type(x).__name__, x) if isinstance(x, str) else x 
            for i, x in enumerate(self.components)
        ))
    
    def __str__(self) -> str:
        return '.'.join(map(str, self.components)) if self.components else "unknown"
    
    def __repr__(self) -> str:
        return f"Version('{self}')"


class DownloadCache:
    """کلاس مدیریت کش دانلود فایل‌ها"""
    
    # الگوهای regex برای استخراج نسخه از URL
    VERSION_PATTERNS: List[Pattern] = [
        re.compile(r'(\d+\.\d+\.\d+)'),          # 1.2.3
        re.compile(r'(\d+\.\d+)'),               # 1.2
        re.compile(r'[vV](\d+\.\d+\.\d+)'),     # v1.2.3
        re.compile(r'[vV](\d+\.\d+)'),          # v1.2
        re.compile(r'(\d+_\d+_\d+)'),           # 1_2_3
        re.compile(r'(\d+_\d+)'),               # 1_2
        re.compile(r'(\d+-\d+-\d+)'),           # 1-2-3
        re.compile(r'(\d+-\d+)'),               # 1-2
    ]
    
    def __init__(self, db_file: str = 'data/download_cache.json'):
        self.db_file = db_file
        self.cache: List[Dict] = []
        self._load_cache()
    
    def _load_cache(self) -> None:
        """بارگذاری کش از فایل JSON"""
        if not os.path.exists(self.db_file):
            self.cache = []
            return
            
        try:
            with open(self.db_file, 'r', encoding='utf-8') as f:
                self.cache = json.load(f)
        except (json.JSONDecodeError, FileNotFoundError) as e:
            print(f"خطا در بارگذاری کش: {e}")
            self.cache = []
    
    def _save_cache(self) -> None:
        """ذخیره کش در فایل JSON"""
        try:
            os.makedirs(os.path.dirname(self.db_file), exist_ok=True)
            with open(self.db_file, 'w', encoding='utf-8') as f:
                json.dump(self.cache, f, indent=2, ensure_ascii=False)
        except (IOError, OSError) as e:
            print(f"خطا در ذخیره کش: {e}")
    
    def extract_version_from_url(self, url: str) -> str:
        """استخراج نسخه از URL با استفاده از regex"""
        for pattern in self.VERSION_PATTERNS:
            match = pattern.search(url)
            if match:
                version = match.group(1)
                # نرمال‌سازی جداکننده‌ها
                version = version.replace('_', '.').replace('-', '.')
                return version
        
        return "unknown"
    
    def add_entry(self, site_name: str, local_path: str, download_url: str) -> None:
        """افزودن ورودی جدید به کش"""
        filename = os.path.basename(local_path)
        version = self.extract_version_from_url(download_url)
        
        new_entry = {
            "site_name": site_name,
            "local_path": local_path,
            "download_url": download_url,
            "version": version,
            "filename": filename
        }
        
        # حذف ورودی‌های تکراری
        self._remove_duplicate_entries(site_name, local_path)
        self.cache.append(new_entry)
        self._save_cache()
    
    def _remove_duplicate_entries(self, site_name: str, local_path: str) -> None:
        """حذف ورودی‌های تکراری بر اساس سایت و مسیر"""
        self.cache = [
            entry for entry in self.cache 
            if not (entry["site_name"] == site_name and 
                   entry["local_path"] == local_path)
        ]
    
    def update_version(self, local_path: str, actual_version: str) -> bool:
        """به‌روزرسانی نسخه یک فایل موجود"""
        for entry in self.cache:
            if entry["local_path"] == local_path:
                entry["version"] = actual_version
                self._save_cache()
                return True
        return False
    
    def find_local_path(self, filename_pattern: str, preferred_sites: Optional[List[str]] = None) -> Optional[str]:
        """
        یافتن مسیر فایل با استفاده از تطبیق جزئی نام فایل
        
        پارامترها:
            filename_pattern: الگوی regex برای جستجو در نام فایل
            preferred_sites: لیست سایت‌های ترجیحی (به ترتیب اولویت)
            
        بازگشت:
            مسیر فایل یا None در صورت عدم یافتن
        """
        if preferred_sites is None:
            preferred_sites = []
        
        # کامپایل الگوی regex
        try:
            regex_pattern = re.compile(filename_pattern, re.IGNORECASE)
        except re.error as e:
            print(f"الگوی regex نامعتبر: {e}")
            return None
        
        # فیلتر ورودی‌های منطبق
        matched_entries = self._get_matching_entries(regex_pattern)
        if not matched_entries:
            return None
        
        # گروه‌بندی و یافتن جدیدترین نسخه
        latest_entries = self._get_latest_version_entries(matched_entries)
        if not latest_entries:
            return None
            
        # انتخاب بهترین نتیجه
        return self._select_best_entry(latest_entries, preferred_sites)
    
    def _get_matching_entries(self, regex_pattern: Pattern) -> List[Dict]:
        """دریافت ورودی‌های منطبق با الگوی regex"""
        return [
            entry for entry in self.cache 
            if regex_pattern.search(entry["filename"])
        ]
    
    def _get_latest_version_entries(self, entries: List[Dict]) -> List[Dict]:
        """گروه‌بندی ورودی‌ها بر اساس نسخه و یافتن جدیدترین"""
        version_groups = {}
        
        for entry in entries:
            try:
                version_key = Version(entry["version"])
            except (ValueError, TypeError):
                version_key = Version("unknown")
            
            if version_key not in version_groups:
                version_groups[version_key] = []
            version_groups[version_key].append(entry)
        
        if not version_groups:
            return []
        
        # یافتن جدیدترین نسخه
        try:
            latest_version = max(version_groups.keys())
        except (TypeError, ValueError):
            # در صورت خطا، اولین کلید استفاده می‌شود
            latest_version = next(iter(version_groups.keys()))
        
        return version_groups[latest_version]
    
    def _select_best_entry(self, entries: List[Dict], preferred_sites: List[str]) -> str:
        """انتخاب بهترین ورودی از بین گزینه‌های موجود"""
        if len(entries) == 1:
            return entries[0]["local_path"]
        
        # اولویت‌دهی به سایت‌های ترجیحی
        for site in preferred_sites:
            for entry in entries:
                if entry["site_name"] == site:
                    return entry["local_path"]
        
        # بازگرداندن اولین ورودی
        return entries[0]["local_path"]
    
    def get_all_entries(self, filename: Optional[str] = None) -> List[Dict]:
        """دریافت تمام ورودی‌های کش"""
        if filename:
            return [entry for entry in self.cache if entry["filename"] == filename]
        return self.cache.copy()
    
    def get_entry_by_path(self, local_path: str) -> Optional[Dict]:
        """دریافت ورودی بر اساس مسیر محلی"""
        return next(
            (entry for entry in self.cache if entry["local_path"] == local_path),
            None
        )
    
    def clear_cache(self) -> None:
        """پاک کردن تمام کش"""
        self.cache = []
        self._save_cache()
    
    def remove_entry(self, local_path: str) -> bool:
        """حذف ورودی بر اساس مسیر محلی"""
        initial_count = len(self.cache)
        self.cache = [entry for entry in self.cache if entry["local_path"] != local_path]
        
        if len(self.cache) < initial_count:
            self._save_cache()
            return True
        return False