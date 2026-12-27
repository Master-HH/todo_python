# Todo App

## فناوری‌های مورد استفاده

- Python 3.11.9
- Django 5.2.19
- Django REST Framework 3.18.3
- SQLite
- Azar Datepicker 1.2.0 برای انتخاب تاریخ شمسی

## پیش‌نیازها

- Python  3.11.9

## دریافت و آماده‌سازی پروژه

در PowerShell وارد ریشهٔ پروژه شوید:

```powershell
cd C:\dev\workspace\python\software_engineer_arak
```

## ایجاد محیط مجازی

در Windows PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

در Windows CMD:

```cmd
py -3.11 -m venv .venv
.venv\Scripts\activate.bat
```

در Linux/macOS:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
```

## نصب وابستگی‌ها

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

این پروژه package manager جاوااسکریپت ندارد. فایل‌های لازم تقویم شمسی از قبل به‌صورت محلی در `static/vendor/azar-datepicker-1.2.0/` قرار گرفته‌اند؛ بنابراین برنامه در زمان اجرا به CDN عمومی وابسته نیست.

## تنظیم متغیرهای محیطی

برای اجرای توسعه، هیچ متغیر محیطی اجباری نیست. تنظیمات زیر در صورت نیاز قابل استفاده‌اند:

```powershell
$env:DJANGO_SECRET_KEY = "یک-کلید-طولانی-و-تصادفی"
$env:DJANGO_DEBUG = "true"
$env:DJANGO_ALLOWED_HOSTS = "127.0.0.1,localhost"
```

در محیط production حتماً `DJANGO_SECRET_KEY` را مقداردهی کنید، `DJANGO_DEBUG` را `false` بگذارید و فقط میزبان‌های مجاز واقعی را در `DJANGO_ALLOWED_HOSTS` قرار دهید. هیچ فایل `.env` به‌صورت خودکار بارگذاری نمی‌شود و هیچ اعتبارنامهٔ واقعی در مخزن وجود ندارد.

## آماده‌سازی پایگاه داده

```powershell
python manage.py migrate
```

برای ساخت حساب مدیر Django:

```powershell
python manage.py createsuperuser
```

مهاجرت‌ها اطلاعات بازیابی کاربر، نسخهٔ توکن و محدودکنندهٔ تلاش بازیابی را اضافه می‌کنند. کارهای حذف‌شده از پایگاه داده پاک می‌شوند؛ کاربران قدیمی در نخستین ورود باید اطلاعات بازیابی را تکمیل کنند.

## اجرای پروژه

```powershell
python manage.py runserver
```

سپس `http://127.0.0.1:8000/` را باز کنید.

## اجرای تست‌ها

```powershell
python manage.py test tasks -v 2
node --check static\app.js
```

تست‌های Django ثبت‌نام، هش گذرواژه و پاسخ امنیتی، تبدیل تاریخ جلالی/میلادی و سال کبیسه، تکمیل حساب قدیمی، بازیابی گذرواژه، محدودسازی تلاش‌ها، بی‌اعتباری JWT، مالکیت کار، ویرایش، وضعیت، جست‌وجوی عنوان، حذف فیزیکی و تغییر گذرواژه را پوشش می‌دهند.

### خطای فعال‌سازی محیط مجازی در PowerShell

اگر اجرای اسکریپت مسدود است، در همان پنجرهٔ PowerShell دستور زیر را اجرا کنید و سپس دوباره محیط را فعال کنید:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

### مهاجرت اجرا نمی‌شود

از فعال‌بودن محیط مجازی و اجرای فرمان از ریشهٔ پروژه مطمئن شوید:

```powershell
python manage.py showmigrations tasks
python manage.py migrate
```

## تغییرات فاز دوم مهندسی نرم‌افزار

- جست‌وجوی وظیفه در عملیات جزئیات اکنون از ابتدا به کاربر احراز هویت‌شده محدود است. در نتیجه شناسهٔ وظیفهٔ ناموجود و شناسهٔ متعلق به کاربر دیگر هر دو پاسخ 404 یکسان می‌گیرند و وجود وظایف سایر کاربران افشا نمی‌شود.
- آزمون‌های مرزی عنوان وظیفه (۲۵۵ و ۲۵۶ نویسه)، عنوان خالی، توضیحات بیش از ۵۰۰۰ نویسه، نوع نامعتبر وضعیت و ماندگاری داده پس از بارگذاری مجدد از پایگاه داده به مجموعهٔ آزمون‌ها افزوده شده‌اند.
- آزمون کنترل مالکیت به‌روزرسانی شده است تا رفتار 404 یکسان را بررسی کند.

برای اجرای کامل آزمون‌های خودکار:

```powershell
python manage.py test tasks -v 2
node --check static/app.js
```

اجرای آزمون‌های Django باید در محیطی انجام شود که وابستگی‌های فایل `requirements.txt` نصب شده باشند. نتیجهٔ اجرای آزمون‌ها باید پس از اجرا در همان محیط ثبت شود؛ وجود آزمون در کد به‌تنهایی به معنی موفقیت اجرای آن نیست.
