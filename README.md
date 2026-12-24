<div align="center">

<img src="assets/nasbyar-banner.svg" alt="Nasb-Yar to DORJ project banner" width="100%">

# Nasb-Yar / نصب‌یار

**The award-winning predecessor in the DORJ product journey.**

🏆 **3rd Place Nationally — Young Khwarizmi Festival 1404 (Computer Science)**  
🏆 **رتبه سوم کشوری — جشنواره جوان خوارزمی ۱۴۰۴ (گروه کامپیوتر)**

[![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org/)
[![Windows](https://img.shields.io/badge/Platform-Windows-0078D6?style=for-the-badge&logo=windows&logoColor=white)](https://www.microsoft.com/windows)
[![AI](https://img.shields.io/badge/AI-OpenAI--compatible%20API-412991?style=for-the-badge&logo=openai&logoColor=white)](https://platform.openai.com/)

</div>

---

## 🇬🇧 Project Story

**Nasb-Yar** is the original Windows software installer that received the national third-place award at the Young Khwarizmi Festival 1404 in Computer Science.

It explored a natural-language workflow for discovering, downloading, extracting, and installing Windows applications. Its ideas and product direction later evolved into **DORJ**.

> **Nasb-Yar and DORJ are one product journey, not two unrelated products.** This repository preserves the earlier award-winning generation; DORJ is the next-generation client-server platform.

### Key capabilities in this generation

- Natural-language application requests
- Windows software discovery and download workflow
- Installer and archive handling (EXE, MSI, ZIP, 7z, RAR)
- Hardware and installed-version inspection through Windows APIs and Registry
- Browser automation and web-based UI
- OpenAI-compatible API integration for application identification and explanations
- Windows launcher for runtime bootstrap

### Technology

Python · Flask · Selenium · PyAutoGUI · pywinauto · Windows Registry · OpenAI-compatible APIs

### Run from source

```powershell
git clone https://github.com/m-Researcher-Dev/nasb-yar.git
cd nasb-yar
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
$env:NASBYAR_AI_API_KEY="your-api-key"
python app.py
```

Optional provider settings can be supplied through environment variables:

- `NASBYAR_AI_BASE_URL`
- `NASBYAR_ARCHIVE_PASSWORDS`

Never commit real API keys, passwords, or private configuration.

### Current relationship to DORJ

The project has continued as **DORJ**, a more modular client-server Windows software distribution platform with a native C++ desktop client and a separate backend.

[➡️ Explore DORJ — current public project showcase](https://github.com/m-Researcher-Dev/dorj-view)

---

## 🇮🇷 داستان پروژه

**نصب‌یار** نسل اولیه محصولی است که رتبه سوم کشوری جشنواره جوان خوارزمی ۱۴۰۴ در گروه کامپیوتر را کسب کرد.

این نسخه با هدف ساده‌سازی فرایند پیدا کردن، دانلود، استخراج و نصب نرم‌افزارهای ویندوز توسعه یافت و امکان دریافت درخواست به زبان طبیعی، بررسی مشخصات سیستم و استفاده از APIهای سازگار با OpenAI را فراهم می‌کرد.

ایده و مسیر توسعه نصب‌یار بعداً به **دورج (DORJ)** تکامل پیدا کرد. بنابراین نصب‌یار و دورج دو محصول بی‌ارتباط نیستند؛ این مخزن نسل اولیه و برنده جایزه را نگه می‌دارد و مخزن دورج، نسل بعدی محصول را معرفی می‌کند.

### راه‌اندازی

```powershell
git clone https://github.com/m-Researcher-Dev/nasb-yar.git
cd nasb-yar
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
$env:NASBYAR_AI_API_KEY="your-api-key"
python app.py
```

برای مشاهده مسیر فعلی محصول به [معرفی عمومی دورج](https://github.com/m-Researcher-Dev/dorj-view) مراجعه کنید.

---

<div align="center">

*From an award-winning installer to a smarter software platform.*

</div>


---

## License

No open-source license is currently provided in this repository. Please contact the author before reusing, modifying, or redistributing the project.
