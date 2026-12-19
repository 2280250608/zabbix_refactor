# مستند فنی و عملیاتی `app/core/container.py`

## ۱. شناسنامه

| مشخصه | مقدار |
|---|---|
| فایل منبع | `app/core/container.py` |
| فایل مستند | `app/core/container.py.md` |
| زبان پیاده‌سازی | Python |
| نقش معماری | Composition Root |
| لایه مرتبط | اتصال Application به Infrastructure |
| تعداد توابع سازنده | ۴ |
| کلاس تعریف‌شده | ندارد |

## ۲. هدف و دلیل وجود فایل

این فایل مسئول ساخت سرویس‌های اصلی برنامه و اتصال وابستگی‌های موردنیاز آن‌هاست.

سرویس‌های Application نباید مسئول ساخت تمام اجزای زیرساختی خود باشند. برای مثال، سرویس گزارش برای دسترسی به اطلاعات Zabbix به Repository نیاز دارد و Repository نیز برای ارتباط با Zabbix به `ZabbixClient` وابسته است.

`container.py` ساخت این زنجیره را متمرکز می‌کند:

1. دریافت تنظیمات برنامه
2. دریافت یا ساخت Client ارتباط با Zabbix
3. ساخت Repositoryهای موردنیاز
4. تزریق وابستگی‌ها به سرویس‌های Application
5. تحویل سرویس یا مجموعه سرویس‌های آماده به فراخواننده

این تمرکز، محل ساخت وابستگی‌ها را مشخص می‌کند و از پراکندگی منطق ساخت در لایه‌های مختلف جلوگیری می‌کند.

## ۳. جایگاه در معماری

این فایل در مرز اتصال دو بخش اصلی قرار دارد:

- **Application:** سرویس‌هایی که منطق کاربردی برنامه را اجرا می‌کنند.
- **Infrastructure:** Clientها، Repositoryها، Persistence و Providerهای ارتباطی.

مسیر مفهومی وابستگی:

`HTTP Layer → Application Service → Repository → ZabbixClient`

این فایل مسئول ساخت و اتصال اجزاست؛ نه اجرای منطق اصلی آن‌ها.

مدیریت چرخه عمر HTTP و Worker نیز در محدوده مسئولیت این فایل نیست.

## ۴. اجزای اصلی فایل

چهار تابع سازنده در فایل تعریف شده است:

| تابع | مسئولیت |
|---|---|
| `build_acknowledgement_service` | ساخت سرویس تأیید هشدار و وابستگی‌های Outbox و ممیزی |
| `build_report_service` | ساخت سرویس گزارش |
| `build_fleet_service` | ساخت سرویس ناوگان و سلامت |
| `build_http_services` | ساخت مجموعه سرویس‌های موردنیاز HTTP |

هیچ کلاس جدیدی در این فایل تعریف نشده است.

## ۵. اصل مهم طراحی

این فایل مسئول ساخت و اتصال وابستگی‌هاست، نه اجرای مستقیم عملیات کسب‌وکار.

در کد این ماژول:
- سرویس‌ها و Repositoryها ساخته و به یکدیگر متصل می‌شوند.
- نمونه `ZabbixTrapperSender` ساخته و به سرویس ACK تزریق می‌شود.
- سرویس اعلان Bale فقط در صورت فعال بودن تنظیمات مربوط ساخته می‌شود.
- راه‌اندازی HTTP Server یا Worker در این فایل انجام نمی‌شود.

ساخت وابستگی‌ها را نباید معادل اجرای عملیات آن‌ها در نظر گرفت. رفتار داخلی سازنده‌ها و سرویس‌های وابسته باید در فایل‌های مربوط بررسی شود.

## ۶. رفتار پیاده‌سازی‌شده و محدوده بررسی

این مستند رفتار قابل مشاهده در سورس فعلی `app/core/container.py` را توصیف می‌کند.

جزئیات امضای توابع، وابستگی‌ها، مسیرهای ذخیره‌سازی، شرایط ساخت سرویس‌ها و خروجی‌ها در بخش‌های بعدی آمده است.

رفتاری که در سورس قابل مشاهده نیست، به‌عنوان قابلیت قطعی معرفی نمی‌شود.

## ۷. وابستگی‌ها و نقش آن‌ها

### ۷.۱. تنظیمات و ارتباط با Zabbix

| وابستگی | نقش |
|---|---|
| `load_config` | بارگذاری تنظیمات مرکزی در صورت ارسال‌نشدن تنظیمات |
| `ZabbixClient` | فراهم‌کردن Client ارتباط با API زبیکس |

توابع سازنده مستقل می‌توانند `config` و `client` دریافت کنند. اگر هر پارامتر `None` باشد، تابع مربوط مقدار موردنیاز را ایجاد می‌کند.

### ۷.۲. Repositoryها

| Repository | کاربرد |
|---|---|
| `HostRepository` | دسترسی به اطلاعات میزبان‌ها |
| `TriggerRepository` | دسترسی به Triggerها |
| `EventRepository` | دسترسی به Eventها |
| `ReportRepository` | تأمین داده سرویس گزارش |
| `HealthRepository` | تأمین داده سرویس سلامت |
| `AuditRepository` | دسترسی به سوابق ممیزی |
| `AcknowledgementOutboxRepository` | مدیریت Outbox تأیید هشدار |

Repositoryهای Zabbix با Client ساخته‌شده یا تزریق‌شده کار می‌کنند.

### ۷.۳. سرویس‌های ساخته‌شده و وابستگی‌های داخلی

سرویس‌های این فایل از نظر نقش و نحوه دسترسی به سه گروه تقسیم می‌شوند.

**الف) سرویس‌های اصلی ساخته‌شده**

| سرویس | محل ساخت | توضیح |
|---|---|---|
| `AlertAcknowledgementService` | `build_acknowledgement_service` | سرویس تأیید هشدار |
| `ReportService` | `build_report_service` | سرویس گزارش |
| `FleetService` | `build_fleet_service` | سرویس ناوگان |
| `AlertsHistoryService` | `build_http_services` | سرویس تاریخچه هشدارها |
| `VehicleNotificationService` | `build_http_services` | سرویس اعلان خودرو؛ مشروط به فعال بودن Bale |
| `VehicleManagementService` | `build_http_services` | سرویس مدیریت خودرو؛ با فراخوانی متد `build` |

**ب) سرویس‌های داخلی و وابستگی‌های Application**

| سرویس | محل ساخت | نحوه استفاده |
|---|---|---|
| `HealthService` | `build_fleet_service` | به `FleetService` تزریق می‌شود و مستقلاً در خروجی تابع برگردانده نمی‌شود. |
| `NotificationService` | `build_http_services` | در صورت فعال بودن Bale ساخته و به `VehicleNotificationService` تزریق می‌شود. |
| `VehicleProblemService` | `build_http_services` | در صورت فعال بودن Bale ساخته و به `VehicleNotificationService` تزریق می‌شود. |

**ج) قرارداد خروجی**

`build_http_services` یک Tuple شش‌عضوی برمی‌گرداند. `HealthService`، `NotificationService` و `VehicleProblemService` عضو مستقل این Tuple نیستند.

منطق داخلی سرویس‌ها در فایل‌های مربوط به خودشان قرار دارد. مسئولیت این فایل ساخت و اتصال آن‌هاست.

### ۷.۴. اجزای زنجیره اعلان

| وابستگی | نقش |
|---|---|
| `BaleProvider` | فراهم‌کردن ارائه‌دهنده ارتباط با Bale |
| `NotificationAudit` | اتصال ممیزی عملیات اعلان |
| `NotificationService` | سرویس کاربردی ارسال اعلان |
| `VehicleProblemService` | آماده‌سازی اطلاعات مشکلات خودرو |
| `VehicleNotificationService` | اتصال بررسی مشکلات خودرو، سرویس اعلان و سرویس ناوگان |

ساخت زنجیره اعلان در این فایل شرطی است و به تنظیمات Bale وابسته است. در صورت غیرفعال بودن Bale، این زنجیره ساخته نمی‌شود.
## ۸. ریشه پروژه و مسیرهای ذخیره‌سازی

### ۸.۱. ثابت `PROJECT_ROOT`

تعریف:

`PROJECT_ROOT = Path(__file__).resolve().parents[2]`

معنای اجزا:

- `__file__`: مسیر فایل فعلی
- `Path`: تبدیل مسیر به شیء مسیر
- `resolve()`: محاسبه مسیر مطلق
- `parents[2]`: انتخاب والد سوم مسیر فایل

این مقدار مبنای ساخت مسیرهای ذخیره‌سازی زیر است.

### ۸.۲. فایل‌های مورد استفاده

| مسیر نسبت به ریشه پروژه | کاربرد |
|---|---|
| `run/acknowledgement_outbox.json` | Outbox تأیید هشدار |
| `run/acknowledgement_audit.jsonl` | سوابق ممیزی تأیید هشدار |
| `run/notification_audit.jsonl` | سوابق ممیزی اعلان |

مسیرها با `PROJECT_ROOT` ساخته می‌شوند؛ بنابراین به پوشه کاری جاری فرایند وابسته نیستند.

فایل ممیزی تأیید هشدار در دو محل ساخت Repository استفاده می‌شود: در سرویس ACK و در سرویس تاریخچه هشدارها.

قالب داخلی و سیاست نگهداری این فایل‌ها در این ماژول تعریف نشده است.

## ۹. بررسی توابع سازنده

### ۹.۱. `build_acknowledgement_service`

امضا:

`build_acknowledgement_service(config=None, client=None)`

مراحل اجرا:

1. اگر `config` ارسال نشده باشد، `load_config()` فراخوانی می‌شود.
2. اگر `client` ارسال نشده باشد، `ZabbixClient(config=config)` ساخته می‌شود.
3. سه Repository میزبان، Trigger و Event ساخته می‌شوند.
4. Outbox از مسیر `run/acknowledgement_outbox.json` ساخته می‌شود.
5. `AuditRepository` به مسیر `run/acknowledgement_audit.jsonl` متصل می‌شود.
6. `AcknowledgementAudit` روی Repository ممیزی ساخته می‌شود.
7. `ZabbixTrapperSender` ساخته می‌شود.
8. همه وابستگی‌ها به `AlertAcknowledgementService` تزریق می‌شوند.

**خروجی:** نمونه `AlertAcknowledgementService`.

ساخت Sender به معنی ارسال مقدار به Zabbix نیست؛ ارسال به اجرای عملیات سرویس وابسته است.

### ۹.۲. `build_report_service`

امضا:

`build_report_service(config=None, client=None)`

مراحل اجرا:

1. تنظیمات در صورت نیاز بارگذاری می‌شوند.
2. Client در صورت نیاز ساخته می‌شود.
3. `HostRepository` ساخته می‌شود.
4. `ReportRepository` ساخته می‌شود.
5. هر دو Repository به `ReportService` تزریق می‌شوند.

**خروجی:** نمونه `ReportService`.

در این تابع `config` برای ساخت Client استفاده می‌شود؛ تنظیمات مستقیماً به `HostRepository` داده نشده است.

### ۹.۳. `build_fleet_service`

امضا:

`build_fleet_service(config=None, client=None)`

مراحل اجرا:

1. تنظیمات در صورت نیاز بارگذاری می‌شوند.
2. Client در صورت نیاز ساخته می‌شود.
3. `HostRepository` با `client` و `config` ساخته می‌شود.
4. `HealthRepository` با Client ساخته می‌شود.
5. `HealthService` با Health Repository ساخته می‌شود.
6. Host Repository و Health Service به `FleetService` تزریق می‌شوند.

**خروجی:** نمونه `FleetService`.

### ۹.۴. `build_http_services`

امضا:

`build_http_services(config=None)`

این تابع نقطه تجمیع سرویس‌های موردنیاز HTTP است.

ابتدا تنظیمات را در صورت نیاز بارگذاری می‌کند و سپس یک `ZabbixClient` می‌سازد.

همان Client به سه تابع سازنده ACK، گزارش و ناوگان تزریق می‌شود. در ادامه سرویس تاریخچه هشدارها ساخته می‌شود و در صورت فعال بودن Bale، زنجیره اعلان نیز ایجاد می‌شود.

در انتها سرویس مدیریت خودرو با استفاده از `VehicleManagementService.build` و با دریافت تنظیمات، Client و Fleet Service ساخته می‌شود.

## ۱۰. اشتراک Client و ساخت سرویس‌های HTTP

### ۱۰.۱. اشتراک `ZabbixClient`

در `build_http_services` فقط یک Client ساخته می‌شود:

`client = ZabbixClient(config=config)`

این نمونه به توابع زیر تزریق می‌شود:

- `build_acknowledgement_service`
- `build_report_service`
- `build_fleet_service`

همچنین Repositoryهای سرویس تاریخچه هشدارها و سرویس اعلان از همین Client استفاده می‌کنند.

این طراحی وابستگی‌های Zabbix را در محدوده مجموعه سرویس‌های HTTP مشترک می‌سازد.

### ۱۰.۲. ساخت سرویس تاریخچه هشدارها

`AlertsHistoryService` با این وابستگی‌ها ساخته می‌شود:

- `HostRepository(client=client, config=config)`
- `TriggerRepository(client=client)`
- `EventRepository(client=client)`
- `AuditRepository` متصل به فایل ممیزی ACK

بنابراین مسیر ممیزی مورد استفاده این سرویس با مسیر ممیزی تأیید هشدار مشترک است.

### ۱۰.۳. شرط ساخت سرویس اعلان Bale

ابتدا تنظیمات Bale از بخش `notifications` خوانده می‌شود. اگر مقدار `notifications` یک دیکشنری نباشد، دیکشنری خالی در نظر گرفته می‌شود.

سپس شرط زیر بررسی می‌شود:

`bale_config.get("enabled", False)`

اگر این مقدار درست باشد، اجزای زیر ساخته می‌شوند:

1. `AuditRepository` متصل به `run/notification_audit.jsonl`
2. `NotificationAudit`
3. `BaleProvider`
4. `NotificationService`
5. `VehicleProblemService`
6. `VehicleNotificationService`

پارامترهای Provider:

| پارامتر | منبع |
|---|---|
| `token` | `bale_config["token"]` |
| `chat_id` | `bale_config["chat_id"]` |
| `timeout` | `bale_config.get("timeout", 15)` |

در صورت فعال‌بودن Bale، نبودن کلیدهای الزامی `token` یا `chat_id` می‌تواند هنگام ساخت Provider باعث `KeyError` شود.

اگر Bale فعال نباشد، `notification_service` برابر `None` باقی می‌ماند و زنجیره اعلان ساخته نمی‌شود.

## ۱۱. خروجی `build_http_services`

خروجی تابع یک Tuple شش‌عضوی با ترتیب ثابت زیر است:

| اندیس | مقدار بازگشتی | نوع مورد انتظار |
|---:|---|---|
| ۰ | `acknowledgement_service` | `AlertAcknowledgementService` |
| ۱ | `report_service` | `ReportService` |
| ۲ | `fleet_service` | `FleetService` |
| ۳ | `alerts_history_service` | `AlertsHistoryService` |
| ۴ | `notification_service` | `VehicleNotificationService` یا `None` |
| ۵ | `vehicle_management_service` | سرویس مدیریت خودرو |

عضو پنجم در حالت غیرفعال بودن اعلان Bale مقدار `None` دارد. کد مصرف‌کننده باید این حالت را در نظر بگیرد.

ترتیب اعضای Tuple بخشی از قرارداد عملی این تابع است. تغییر آن می‌تواند مصرف‌کننده‌هایی را که از بازکردن Tuple استفاده می‌کنند دچار خطا کند.

## ۱۲. خطاها و محدودیت‌های قابل مشاهده

| وضعیت | نتیجه قابل انتظار از کد فعلی |
|---|---|
| خطا در `load_config` | خطا به فراخواننده منتقل می‌شود |
| خطا در ساخت Client یا Repository | ساخت زنجیره متوقف می‌شود |
| فعال‌بودن Bale بدون `token` | احتمال `KeyError` |
| فعال‌بودن Bale بدون `chat_id` | احتمال `KeyError` |
| غیرفعال بودن Bale | سرویس اعلان `None` خواهد بود |
| تغییر ساختار مسیر پروژه | مقدار `PROJECT_ROOT` باید دوباره بررسی شود |

در این فایل برای خطاهای ساخت وابستگی‌ها مدیریت خطای اختصاصی یا سازوکار بازیابی تعریف نشده است.

## ۱۳. ملاحظات آزمون و نگهداری

### ۱۳.۱. آزمون‌پذیری

سه تابع `build_acknowledgement_service`، `build_report_service` و `build_fleet_service` پارامترهای اختیاری `config` و `client` دارند؛ بنابراین در آزمون‌ها می‌توان تنظیمات و Client جایگزین را مستقیماً به آن‌ها تزریق کرد.

در صورت ارسال‌نشدن `config`، تنظیمات با `load_config()` بارگذاری می‌شود و در صورت ارسال‌نشدن `client`، Client جدید ساخته می‌شود.

`build_http_services` فقط پارامتر `config` را می‌پذیرد و `ZabbixClient` را داخل خودش می‌سازد؛ امکان تزریق مستقیم Client به این تابع وجود ندارد. بنابراین آزمون آن باید ساخت Client و وابستگی‌های مرتبط را کنترل یا جایگزین کند.

توجه: `VehicleManagementService.build` در داخل `build_http_services` با دریافت `config`، `client` و `fleet_service` فراخوانی می‌شود؛ این موضوع به معنی امکان تزریق مستقیم Client به خود `build_http_services` نیست.
### ۱۳.۲. هنگام تغییر سازنده‌ها

در تغییر هر تابع موارد زیر بررسی شوند:

- امضای سازنده سرویس Application
- پارامترهای موردنیاز Repositoryها
- استفاده از Client مشترک
- مسیر فایل‌های Outbox و Audit
- قرارداد خروجی تابع
- آزمون‌های سازنده و مصرف‌کننده آن

### ۱۳.۳. نکات عملیاتی

- این فایل سرویس‌ها را می‌سازد، اما HTTP Server یا Worker را راه‌اندازی نمی‌کند.
- ساخت Provider به معنی ارسال موفق اعلان نیست.
- غیرفعال بودن Bale به معنی بازگرداندن `None` برای سرویس اعلان است.
- مسیرهای ذخیره‌سازی به ریشه محاسبه‌شده پروژه متکی‌اند.

## ۱۴. موارد خارج از محدوده این مستند

موارد زیر باید در مستند مستقل اجزای مربوط بررسی شوند:

- جزئیات ارتباط و احراز هویت `ZabbixClient`
- رفتار و قرارداد متدهای Repositoryها
- قالب و سیاست نگهداری فایل‌های Outbox و Audit
- منطق داخلی تأیید هشدار
- منطق گزارش و سلامت ناوگان
- رفتار واقعی ارسال اعلان توسط Bale Provider
- محل فراخوانی `build_http_services` و چرخه عمر سرویس‌های HTTP

این اجزا در این فایل ساخته یا به هم متصل می‌شوند، اما پیاده‌سازی داخلی آن‌ها در `container.py` قرار ندارد.
