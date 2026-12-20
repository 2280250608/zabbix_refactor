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

## ۹. توابع سازنده و قراردادهای اجرایی

این بخش مستند یکپارچه چهار تابع فایل است. اطلاعات اختصاصی هر تابع، از جمله فراخواننده، ورودی‌ها، وابستگی‌ها، جریان اجرا، خروجی، آثار جانبی، خطاها، نحوه استفاده، آزمون‌ها و نکات نگهداری، در زیربخش همان تابع قرار گرفته است.

### ۹.۱. `build_acknowledgement_service`

**هدف و مسئولیت**

ساخت نمونه `AlertAcknowledgementService` و آماده‌سازی وابستگی‌های موردنیاز آن شامل Repositoryهای Zabbix، Outbox، ممیزی تأیید هشدار و Trapper Sender.

این تابع عملیات تأیید هشدار یا ارسال پیام را اجرا نمی‌کند؛ مسئولیت آن ساخت و تزریق وابستگی‌هاست.

**محل و شرایط فراخوانی**

در جست‌وجوی ارجاعات کد پروژه، فراخوانی این تابع در `build_http_services` از همین فایل مشاهده شده است. مصرف‌کننده خارجی مستقیمی برای آن در محدوده جست‌وجوشده `app`، `interfaces` و `tests` پیدا نشده است.

در مسیر ساخت سرویس‌های HTTP، تنظیمات و Client مشترک به این تابع تحویل داده می‌شوند.

**ورودی‌ها و پارامترها**

امضا:

`build_acknowledgement_service(config=None, client=None)`

| پارامتر | وضعیت | رفتار |
|---|---|---|
| `config` | اختیاری | اگر `None` باشد، با `load_config()` بارگذاری می‌شود. |
| `client` | اختیاری | اگر `None` باشد، با `ZabbixClient(config=config)` ساخته می‌شود. |

برای این دو پارامتر اعتبارسنجی مستقلی در بدنه تابع وجود ندارد. اعتبار و ساختار تنظیمات به اجزایی وابسته است که آن‌ها را مصرف می‌کنند.

**وابستگی‌ها و منابع**

| وابستگی | مسیر واقعی ماژول |
|---|---|
| `load_config` | `infrastructure/configuration/loader.py` |
| `ZabbixClient` | `infrastructure/zabbix/client.py` |
| `HostRepository` | `infrastructure/zabbix/repositories/host_repository.py` |
| `TriggerRepository` | `infrastructure/zabbix/repositories/trigger_repository.py` |
| `EventRepository` | `infrastructure/zabbix/repositories/event_repository.py` |
| `AcknowledgementOutboxRepository` | `infrastructure/persistence/acknowledgement_outbox_repository.py` |
| `AuditRepository` | `infrastructure/persistence/audit_repository.py` |
| `AcknowledgementAudit` | `infrastructure/persistence/acknowledgement_audit.py` |
| `ZabbixTrapperSender` | `infrastructure/zabbix/trapper_sender.py` |
| `AlertAcknowledgementService` | `application/alerts/acknowledgement_service.py` |

منابع مسیری این تابع:

- `run/acknowledgement_outbox.json`
- `run/acknowledgement_audit.jsonl`

هر دو مسیر با `PROJECT_ROOT` ساخته می‌شوند. جزئیات قالب و عملیات فایل در Repositoryهای مربوط تعریف می‌شود، نه در این تابع.

**جریان اجرای واقعی**

1. اگر `config` برابر `None` باشد، `load_config()` اجرا می‌شود.
2. اگر `client` برابر `None` باشد، یک `ZabbixClient` با تنظیمات دریافت‌شده ساخته می‌شود.
3. `HostRepository`، `TriggerRepository` و `EventRepository` با همان Client ساخته می‌شوند.
4. `AcknowledgementOutboxRepository` با مسیر Outbox ساخته می‌شود.
5. `AuditRepository` به مسیر ممیزی تأیید هشدار متصل می‌شود.
6. نمونه `AcknowledgementAudit` با Repository ممیزی ساخته می‌شود.
7. نمونه `ZabbixTrapperSender` ساخته می‌شود.
8. وابستگی‌ها با پارامترهای نام‌دار به `AlertAcknowledgementService` تزریق و نمونه حاصل بازگردانده می‌شود.

**خروجی و نتیجه**

خروجی، نمونه `AlertAcknowledgementService` است. این مقدار مستقیماً به فراخواننده برگردانده می‌شود و در `build_http_services` عضو اول Tuple خروجی را تشکیل می‌دهد.

**آثار جانبی**

- در صورت نیاز، تنظیمات و Client ساخته می‌شوند.
- اشیای Repository، Audit و Sender ایجاد می‌شوند.
- در بدنه تابع، عملیات صریح ارسال Trapper یا تأیید هشدار اجرا نمی‌شود.
- در بدنه تابع، دستور مستقیم خواندن یا نوشتن فایل وجود ندارد.

رفتار داخلی سازنده‌های وابسته، از جمله دسترسی احتمالی آن‌ها به فایل یا شبکه، از این تابع قابل نتیجه‌گیری نیست و باید در مستندات خودشان بررسی شود.

**خطاها و شرایط مرزی**

- خطای `load_config()` یا ساخت `ZabbixClient` در این تابع مهار نمی‌شود.
- خطای ساخت هر Repository، Audit یا Sender به فراخواننده منتقل می‌شود.
- برای مسیرهای Outbox و Audit، مدیریت خطای جداگانه‌ای در بدنه تابع وجود ندارد.
- تابع بلوک `try/except` یا سازوکار بازیابی ندارد.
- اگر `config` یا `client` تزریق‌شده ناقص یا نامعتبر باشند، رفتار نهایی به وابستگی مصرف‌کننده بستگی دارد.

**نحوه استفاده**

نمونه مطابق الگوی فراخوانی واقعی در `build_http_services`:

```python
acknowledgement_service = build_acknowledgement_service(
    config=config,
    client=client,
)
```

در این حالت Client از قبل ساخته شده و بین سرویس‌های مجموعه HTTP به اشتراک گذاشته می‌شود.

**آزمون‌ها**

در جست‌وجوی ارجاعات تستی پروژه، آزمون مستقیمی برای نام این تابع پیدا نشده است. فایل `tests/integration/test_provisioning_flow.py` که در جست‌وجو پیدا شد، صرفاً از `PROJECT_ROOT` برای ساخت مسیر فایل تنظیمات نمونه استفاده می‌کند و آزمون این سازنده محسوب نمی‌شود.

بنابراین پوشش مستقیم ساخت موفق سرویس، شکست ساخت وابستگی‌ها و رفتار Outbox و Audit برای این تابع در شواهد بررسی‌شده تأیید نشده است.

**نکات نگهداری و توسعه**

- تغییر پارامترهای `AlertAcknowledgementService` باید با تزریق وابستگی‌های این تابع هماهنگ شود.
- تغییر مسیرهای Outbox یا Audit باید با `PROJECT_ROOT` و Repositoryهای مصرف‌کننده تطبیق داده شود.
- تغییر امضا باید در `build_http_services` نیز بررسی شود.
- ساخت `ZabbixTrapperSender` را نباید با اجرای ارسال Trapper یکسان دانست.
- پیش از مستندسازی رفتار فایل یا شبکه، پیاده‌سازی داخلی وابستگی مربوط باید بررسی شود.

### ۹.۲. `build_report_service`

**هدف و مسئولیت**

ساخت نمونه `ReportService` و تزریق Repositoryهای میزبان و گزارش به آن. این تابع نقطه متمرکز ساخت وابستگی‌های زیرساختی سرویس گزارش است و منطق تولید گزارش را خودش اجرا نمی‌کند.

**محل و شرایط فراخوانی**

در جست‌وجوی ارجاعات کد پروژه، فراخوانی مشاهده‌شده در `build_http_services` از همین فایل است. مصرف‌کننده خارجی مستقیمی برای آن در محدوده جست‌وجوشده `app`، `interfaces` و `tests` پیدا نشده است.

**ورودی‌ها و پارامترها**

امضا:

`build_report_service(config=None, client=None)`

| پارامتر | وضعیت | رفتار |
|---|---|---|
| `config` | اختیاری | اگر `None` باشد، با `load_config()` بارگذاری می‌شود. |
| `client` | اختیاری | اگر `None` باشد، با `ZabbixClient(config=config)` ساخته می‌شود. |

در بدنه تابع اعتبارسنجی مستقل برای نوع یا محتوای این پارامترها وجود ندارد. اگر Client تزریق شود، ساخت Client جدید انجام نمی‌شود.

**وابستگی‌ها و منابع**

| وابستگی | مسیر واقعی ماژول | نقش در این تابع |
|---|---|---|
| `load_config` | `infrastructure/configuration/loader.py` | تأمین تنظیمات در صورت نبود ورودی |
| `ZabbixClient` | `infrastructure/zabbix/client.py` | Client مورد استفاده Repositoryها |
| `HostRepository` | `infrastructure/zabbix/repositories/host_repository.py` | Repository میزبان |
| `ReportRepository` | `infrastructure/zabbix/repositories/report_repository.py` | Repository داده‌های گزارش |
| `ReportService` | `application/reports/service.py` | سرویس خروجی تابع |

نکته مهم: در این تابع `config` برای ساخت Client استفاده می‌شود؛ به `HostRepository` یا `ReportRepository` مستقیماً ارسال نمی‌شود.

**جریان اجرای واقعی**

1. در صورت نبود `config`، تنظیمات بارگذاری می‌شود.
2. در صورت نبود `client`، `ZabbixClient(config=config)` ساخته می‌شود.
3. `HostRepository(client=client)` ساخته می‌شود.
4. `ReportRepository(client=client)` ساخته می‌شود.
5. هر دو Repository با پارامترهای نام‌دار به `ReportService` تزریق می‌شوند.
6. نمونه سرویس بازگردانده می‌شود.

**خروجی و نتیجه**

خروجی یک نمونه `ReportService` است. در مسیر ساخت مجموعه HTTP، این مقدار عضو دوم Tuple خروجی `build_http_services` است.

**آثار جانبی**

- ممکن است تنظیمات و Client ساخته شوند.
- اشیای دو Repository و سرویس گزارش ساخته می‌شوند.
- در بدنه تابع، فراخوانی صریحی برای دریافت داده گزارش، اجرای Query یا نوشتن فایل وجود ندارد.
- رفتار سازنده‌های وابسته، جدا از آنچه در این تابع فراخوانی شده، در این مستند قابل تأیید نیست.

**خطاها و شرایط مرزی**

- خطای بارگذاری تنظیمات یا ساخت Client مدیریت نمی‌شود.
- خطای ساخت Repositoryها یا `ReportService` با `try/except` مهار نمی‌شود و به فراخواننده منتقل می‌شود.
- ورودی‌های تزریق‌شده اعتبارسنجی نمی‌شوند؛ ناسازگاری آن‌ها هنگام استفاده در وابستگی‌ها ممکن است آشکار شود.
- اگر `client` ارسال شود، تابع آن را بدون ساخت Client جدید به هر دو Repository می‌دهد.

**نحوه استفاده**

نمونه مطابق مصرف واقعی:

```python
report_service = build_report_service(
    config=config,
    client=client,
)
```

در این الگو تنظیمات و Client مجموعه HTTP به تابع داده می‌شوند تا Client مشترک باقی بماند.

**آزمون‌ها**

در جست‌وجوی ارجاعات تستی پروژه، آزمون مستقیمی برای نام این تابع پیدا نشده است. بنابراین سناریوهای ساخت موفق، تزریق Client، بارگذاری تنظیمات پیش‌فرض و شکست ساخت وابستگی‌ها به‌عنوان پوشش تست تأییدشده گزارش نمی‌شوند.

**نکات نگهداری و توسعه**

- تغییر امضای `ReportService` یا پارامترهای Repositoryها باید در این تابع بازبینی شود.
- اگر به `HostRepository` نیاز جدیدی برای دریافت تنظیمات داده شود، باید صریحاً در این تابع اعمال و مستند شود؛ نسخه فعلی `config` را به آن نمی‌دهد.
- تغییر ترتیب یا نام پارامترهای تزریق‌شده باید با سازنده واقعی سرویس تطبیق داده شود.
- تغییر امضای این تابع باید در `build_http_services` نیز بررسی شود.

### ۹.۳. `build_fleet_service`

**هدف و مسئولیت**

ساخت `FleetService` و اتصال Repository میزبان و `HealthService` به آن. این تابع ترکیب وابستگی‌های موردنیاز سرویس ناوگان را انجام می‌دهد و منطق محاسبه سلامت را در خود پیاده‌سازی نمی‌کند.

**محل و شرایط فراخوانی**

در جست‌وجوی ارجاعات کد پروژه، فراخوانی مشاهده‌شده در `build_http_services` از همین فایل است. مصرف‌کننده خارجی مستقیمی برای آن در محدوده جست‌وجوشده `app`، `interfaces` و `tests` پیدا نشده است.

**ورودی‌ها و پارامترها**

امضا:

`build_fleet_service(config=None, client=None)`

| پارامتر | وضعیت | رفتار |
|---|---|---|
| `config` | اختیاری | اگر `None` باشد، با `load_config()` بارگذاری می‌شود. |
| `client` | اختیاری | اگر `None` باشد، با `ZabbixClient(config=config)` ساخته می‌شود. |

اعتبارسنجی مستقلی برای نوع یا محتوای پارامترها در بدنه تابع وجود ندارد.

**وابستگی‌ها و منابع**

| وابستگی | مسیر واقعی ماژول | نقش در این تابع |
|---|---|---|
| `load_config` | `infrastructure/configuration/loader.py` | بارگذاری تنظیمات پیش‌فرض |
| `ZabbixClient` | `infrastructure/zabbix/client.py` | Client مورد استفاده Repositoryها |
| `HostRepository` | `infrastructure/zabbix/repositories/host_repository.py` | دسترسی به میزبان‌ها؛ با دریافت config |
| `HealthRepository` | `infrastructure/zabbix/repositories/health_repository.py` | تأمین داده سرویس سلامت |
| `HealthService` | `application/health/service.py` | لایه سرویس سلامت |
| `FleetService` | `application/fleet/service.py` | سرویس خروجی تابع |

**جریان اجرای واقعی**

1. اگر `config` ارسال نشده باشد، تنظیمات با `load_config()` بارگذاری می‌شود.
2. اگر `client` ارسال نشده باشد، `ZabbixClient(config=config)` ساخته می‌شود.
3. `HostRepository(client=client, config=config)` ساخته می‌شود.
4. `HealthRepository(client=client)` ساخته می‌شود.
5. `HealthService(repository=health_repository)` ساخته می‌شود.
6. `FleetService` با `host_repository` و `health_service` ساخته و بازگردانده می‌شود.

**خروجی و نتیجه**

خروجی یک نمونه `FleetService` است. `HealthService` به‌صورت داخلی به آن تزریق می‌شود و عضو مستقل خروجی این تابع نیست. در مجموعه HTTP، `FleetService` عضو سوم Tuple خروجی `build_http_services` است.

**آثار جانبی**

- ممکن است تنظیمات و Client ساخته شوند.
- اشیای Repository و سرویس‌های Application ساخته و به یکدیگر متصل می‌شوند.
- در بدنه تابع، عملیات صریح دریافت داده سلامت یا ناوگان اجرا نمی‌شود.
- رفتار سازنده‌های وابسته در این مستند قابل تعمیم نیست.

**خطاها و شرایط مرزی**

- خطاهای بارگذاری تنظیمات، ساخت Client، Repositoryها یا سرویس‌ها در این تابع مدیریت نمی‌شوند.
- پارامترهای تزریق‌شده اعتبارسنجی مستقل ندارند.
- در صورت ناسازگاری تنظیمات یا Client، خطا ممکن است هنگام ساخت وابستگی یا استفاده بعدی از آن رخ دهد.
- تابع مسیر جایگزین یا بازیابی برای شکست ساخت وابستگی‌ها ندارد.

**نحوه استفاده**

نمونه مطابق مصرف واقعی:

```python
fleet_service = build_fleet_service(
    config=config,
    client=client,
)
```

ارسال Client مشترک باعث می‌شود Repositoryهای ساخته‌شده در این تابع از همان نمونه استفاده کنند.

**آزمون‌ها**

در جست‌وجوی ارجاعات تستی پروژه، آزمون مستقیمی برای نام این تابع پیدا نشده است. در نتیجه پوشش مستقیم ساخت `FleetService`، تزریق `HealthRepository` و مسیرهای شکست ساخت در شواهد بررسی‌شده تأیید نشده است.

**نکات نگهداری و توسعه**

- قرارداد سازنده `FleetService` و `HealthService` باید با تزریق فعلی هماهنگ بماند.
- `config` به `HostRepository` داده می‌شود، اما به `HealthRepository` داده نمی‌شود؛ تغییر این رفتار باید آگاهانه و بر اساس قرارداد Repository انجام شود.
- تغییر امضا باید در `build_http_services` و مصرف‌کنندگان آن بررسی شود.
- جزئیات پردازش سلامت باید در مستندات سرویس‌ها و Repositoryهای مربوط نگهداری شود، نه در این مستند.

### ۹.۴. `build_http_services`

**هدف و مسئولیت**

ساخت و تجمیع سرویس‌هایی که لایه HTTP برای پاسخ‌گویی به درخواست‌ها نیاز دارد. این تابع یک `ZabbixClient` می‌سازد و آن را در سرویس‌های اصلی و Repositoryهای مرتبط به اشتراک می‌گذارد؛ سپس سرویس‌های تاریخچه هشدار، اعلان مشروط و مدیریت خودرو را نیز آماده می‌کند.

این تابع خود HTTP Server را ایجاد یا راه‌اندازی نمی‌کند.

**محل و شرایط فراخوانی**

در جست‌وجوی ارجاعات کد پروژه، مصرف‌کننده خارجی این تابع `interfaces/http/app.py` است: تابع `create_server` آن را فراخوانی می‌کند، Tuple خروجی را باز می‌کند و اعضا را به `create_notification_handler` تحویل می‌دهد.

در همین فایل، این تابع سه سازنده دیگر را نیز فراخوانی می‌کند:

- `build_acknowledgement_service`
- `build_report_service`
- `build_fleet_service`

**ورودی‌ها و پارامترها**

امضا:

`build_http_services(config=None)`

| پارامتر | وضعیت | رفتار |
|---|---|---|
| `config` | اختیاری | اگر `None` باشد، با `load_config()` بارگذاری می‌شود. |

تابع پارامتر `client` ندارد؛ بنابراین امکان تزریق مستقیم Client از فراخواننده وجود ندارد. Client داخل تابع ساخته می‌شود. اعتبارسنجی مستقل برای ساختار کلی `config` در این تابع تعریف نشده است.

**وابستگی‌ها و منابع**

| وابستگی | مسیر واقعی ماژول | نقش |
|---|---|---|
| `load_config` | `infrastructure/configuration/loader.py` | بارگذاری تنظیمات |
| `ZabbixClient` | `infrastructure/zabbix/client.py` | Client مشترک این مجموعه |
| سه تابع سازنده دیگر | همین فایل | ساخت ACK، گزارش و ناوگان |
| `AlertsHistoryService` | `application/alerts/history_service.py` | سرویس تاریخچه هشدار |
| `HostRepository` | `infrastructure/zabbix/repositories/host_repository.py` | دسترسی به میزبان‌ها |
| `TriggerRepository` | `infrastructure/zabbix/repositories/trigger_repository.py` | دسترسی به Triggerها |
| `EventRepository` | `infrastructure/zabbix/repositories/event_repository.py` | دسترسی به Eventها |
| `AuditRepository` | `infrastructure/persistence/audit_repository.py` | اتصال به فایل‌های ممیزی |
| `NotificationAudit` | `infrastructure/notifications/audit.py` | ممیزی اعلان |
| `BaleProvider` | `infrastructure/notifications/providers/bale.py` | Provider اعلان Bale |
| `NotificationService` | `application/notifications/service.py` | سرویس کاربردی اعلان |
| `VehicleProblemService` | `application/notifications/problem_service.py` | سرویس اطلاعات مشکلات خودرو |
| `VehicleNotificationService` | `application/notifications/vehicle_service.py` | سرویس اعلان خودرو |
| `VehicleManagementService` | `application/vehicles/management_service.py` | ساخت سرویس مدیریت خودرو |

منابع فایل این تابع:

- `run/acknowledgement_audit.jsonl` برای Repository ممیزی سرویس تاریخچه هشدارها
- `run/notification_audit.jsonl` برای ممیزی اعلان، فقط در صورت فعال بودن Bale

**جریان اجرای واقعی**

1. اگر `config` برابر `None` باشد، `load_config()` اجرا می‌شود.
2. یک نمونه `ZabbixClient(config=config)` ساخته می‌شود.
3. سازنده ACK، گزارش و ناوگان با همان `config` و همان Client فراخوانی می‌شوند.
4. `AlertsHistoryService` ساخته می‌شود و به آن `HostRepository(client=client, config=config)`، `TriggerRepository(client=client)`، `EventRepository(client=client)` و `AuditRepository` متصل به فایل ممیزی ACK تزریق می‌شود.
5. متغیر `notification_service` ابتدا برابر `None` قرار می‌گیرد.
6. تنظیمات Bale از `config["notifications"]["bale"]` به‌صورت امن نسبت به غیر-dict بودن بخش `notifications` استخراج می‌شود. اگر `notifications` دیکشنری نباشد، دیکشنری خالی جایگزین می‌شود. برای `bale` نیز مقدار پیش‌فرض دیکشنری خالی است.
7. اگر `bale_config.get("enabled", False)` درست باشد، Repository ممیزی اعلان و `NotificationAudit` ساخته می‌شوند.
8. `BaleProvider` با `token`، `chat_id` و `timeout` ساخته می‌شود. مقدار پیش‌فرض `timeout` برابر ۱۵ است.
9. `NotificationService` با Provider و Audit ساخته می‌شود.
10. `VehicleProblemService` با Repositoryهای میزبان، Trigger و Event ساخته می‌شود؛ سپس به همراه `NotificationService` و `FleetService` به `VehicleNotificationService` تزریق می‌شود.
11. `VehicleManagementService.build(config=config, client=client, fleet_service=fleet_service)` فراخوانی می‌شود.
12. Tuple شش‌عضوی سرویس‌ها با ترتیب مشخص بازگردانده می‌شود.

**خروجی و قرارداد مصرف‌کننده**

خروجی یک Tuple شش‌عضوی با ترتیب زیر است:

| اندیس | نام مقدار | مقدار بازگشتی |
|---:|---|---|
| ۰ | `acknowledgement_service` | نمونه `AlertAcknowledgementService` |
| ۱ | `report_service` | نمونه `ReportService` |
| ۲ | `fleet_service` | نمونه `FleetService` |
| ۳ | `alerts_history_service` | نمونه `AlertsHistoryService` |
| ۴ | `notification_service` | نمونه `VehicleNotificationService` یا `None` |
| ۵ | `vehicle_management_service` | نتیجه `VehicleManagementService.build(...)` |

ترتیب Tuple بخشی از قرارداد مصرف‌کننده است. در `interfaces/http/app.py`، تابع `create_server` همین شش مقدار را با همین ترتیب باز می‌کند و به `create_notification_handler` می‌دهد. تغییر ترتیب یا تعداد اعضا باید هم‌زمان در مصرف‌کننده بازبینی شود.

`HealthService`، `NotificationService` و `VehicleProblemService` عضو مستقل Tuple نیستند؛ آن‌ها درون زنجیره وابستگی‌ها استفاده می‌شوند.

**آثار جانبی**

- ممکن است تنظیمات بارگذاری شوند.
- یک Client ساخته می‌شود و در چند Repository و سرویس به اشتراک گذاشته می‌شود.
- اشیای سرویس و Repository ساخته می‌شوند.
- در صورت فعال بودن Bale، Provider و زنجیره سرویس اعلان نیز ساخته می‌شوند.
- در بدنه تابع، HTTP Server، Thread یا Worker ساخته یا راه‌اندازی نمی‌شود.
- عملیات صریح ارسال اعلان در این تابع فراخوانی نشده است؛ ساخت Provider و سرویس به معنی ارسال پیام نیست.
- دسترسی واقعی به فایل یا شبکه در سازنده‌های وابسته باید جداگانه بررسی شود؛ این تابع به‌تنهایی عملیات خواندن/نوشتن یا درخواست API را صریحاً اجرا نمی‌کند.

**خطاها و شرایط مرزی**

- خطای `load_config()` یا ساخت `ZabbixClient` مدیریت نمی‌شود.
- خطای ساخت هر سرویس یا Repository در مسیر اجرا، کل ساخت مجموعه را متوقف می‌کند و در این تابع مهار نمی‌شود.
- اگر بخش `notifications` دیکشنری نباشد، تنظیمات Bale به‌صورت دیکشنری خالی در نظر گرفته می‌شود و زنجیره اعلان فعال نخواهد شد، مگر اینکه ساختار معتبر دیگری در همان ورودی فراهم باشد.
- اگر Bale فعال باشد ولی کلید `token` یا `chat_id` موجود نباشد، دسترسی با براکت به کلیدهای مفقود می‌تواند `KeyError` ایجاد کند.
- اگر کلید `enabled` وجود نداشته باشد، مقدار پیش‌فرض `False` است و سرویس اعلان ساخته نمی‌شود.
- اگر Bale غیرفعال باشد، عضو پنجم Tuple برابر `None` باقی می‌ماند.
- تابع برای شکست ساخت بخشی از سرویس‌ها، خروجی ناقص یا بازیابی مرحله‌ای تعریف نکرده است.

**نحوه استفاده**

مصرف‌کننده واقعی در `interfaces/http/app.py` خروجی را به این شکل باز می‌کند:

```python
(
    acknowledgement_service,
    report_service,
    fleet_service,
    alerts_history_service,
    notification_service,
    vehicle_management_service,
) = build_http_services()
```

سپس این مقادیر را به `create_notification_handler` تحویل می‌دهد. چون تابع Client را خودش می‌سازد، برای کنترل Client در آزمون باید ساخت Client و وابستگی‌های ساخته‌شده درون تابع جایگزین یا کنترل شوند؛ امضای فعلی نقطه تزریق مستقیم Client ندارد.

**آزمون‌ها**

در جست‌وجوی ارجاعات تستی پروژه، آزمون مستقیمی برای نام این تابع پیدا نشده است. فایل `tests/integration/test_provisioning_flow.py` که در جست‌وجو یافت شد، فقط از `PROJECT_ROOT` برای مسیر تنظیمات نمونه استفاده می‌کند و آزمون `build_http_services` نیست.

بنابراین آزمون مستقیم موارد زیر در شواهد بررسی‌شده تأیید نشده است:

- ترتیب و تعداد اعضای Tuple
- اشتراک یک نمونه Client میان سرویس‌ها
- رفتار Bale در حالت فعال و غیرفعال
- نبود `token` یا `chat_id`
- شکست ساخت هر یک از سرویس‌ها
- قرارداد تحویل Tuple به `create_notification_handler`

این موارد سناریوهای قابل بررسی برای آزمون‌های آینده‌اند و نباید به‌عنوان تست موجود معرفی شوند.

**نکات نگهداری و توسعه**

- ترتیب و تعداد اعضای Tuple باید با بازکردن خروجی در `interfaces/http/app.py` هماهنگ بماند.
- تغییر امضای هر یک از سه سازنده داخلی باید در فراخوانی آن‌ها در همین تابع اعمال شود.
- تغییر ساختار تنظیمات Bale باید با شرط استخراج `bale_config` و کلیدهای `enabled`، `token`، `chat_id` و `timeout` هماهنگ شود.
- تغییر مسیر فایل‌های ممیزی باید هم در سازنده‌های مربوط و هم در مستندات Repositoryها بررسی شود.
- برای تزریق مستقیم Client به این تابع، تغییر امضای آن لازم است؛ چنین قابلیتی در پیاده‌سازی فعلی وجود ندارد.
- چرخه عمر HTTP Server در `interfaces/http/app.py` قرار دارد و نباید به این تابع نسبت داده شود.

## ۱۰. محدوده و موارد نیازمند بررسی مستقل

این فایل وظیفه ساخت و اتصال وابستگی‌ها را بر عهده دارد. جزئیات رفتار داخلی اجزای زیر در این فایل تعریف نشده و باید در مستندات مستقل آن‌ها بررسی شود:

- ارتباط، احراز هویت و چرخه عمر `ZabbixClient`
- رفتار متدها و قرارداد داده Repositoryها
- قالب و سیاست نگهداری فایل‌های Outbox و Audit
- منطق داخلی تأیید هشدار، گزارش و سلامت ناوگان
- رفتار واقعی ارسال اعلان در `BaleProvider` و سرویس‌های اعلان
- جزئیات ساخت سرویس مدیریت خودرو
- چرخه عمر HTTP Server و Handler در `interfaces/http/app.py`

