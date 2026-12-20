# مستند پوشه `application/fleet/`

## 1. شناسنامه

| مشخصه | مقدار |
|---|---|
| مسیر پوشه | `application/fleet/` |
| مسیر این مستند | `application/fleet.md` |
| لایه معماری | Application |
| قابلیت | دریافت و آماده‌سازی اطلاعات ناوگان و جزئیات خودرو |
| مسئولیت اصلی | هماهنگ‌سازی دریافت Hostها، ارزیابی سلامت، تبدیل داده به قرارداد خروجی و ساخت نمای کلی ناوگان |
| ورودی اصلی | درخواست جزئیات یک خودرو یا درخواست فهرست ناوگان از لایه HTTP |
| خروجی اصلی | رکورد استاندارد خودرو یا پاسخ تجمیعی ناوگان |
| منبع داده پایین‌دست | Repositoryهای Zabbix و سرویس سلامت |
| مصرف‌کننده HTTP | `interfaces/http/routes/fleet.py` از طریق Handler در `interfaces/http/routes/notifications.py` |

این پوشه منطق کاربردی Fleet را در خود نگه می‌دارد. اتصال مستقیم HTTP، احراز هویت، پیاده‌سازی Zabbix API و منطق ارزیابی جزئی سلامت در این پوشه انجام نمی‌شوند.

## 2. هدف و محدوده مسئولیت

پوشه `application/fleet/` مرز کاربردی میان داده‌های Host و ارزیابی سلامت از یک سو و پاسخ قابل مصرف API از سوی دیگر است.

مسئولیت‌های اصلی:

- دریافت Hostهای فعال ناوگان یا جست‌وجوی یک خودرو بر اساس شناسه نمایشی آن؛
- درخواست ارزیابی سلامت هر خودرو از `HealthService`؛
- تبدیل داده داخلی سلامت و تجهیزات به قرارداد خروجی با استفاده از Presenter؛
- ساخت رکورد خودرو همراه شناسه‌ها، نام، وضعیت فعال بودن و شمارنده‌های تشخیصی؛
- محاسبه شمارنده‌ها و توزیع وضعیت در نمای کلی ناوگان؛
- ثبت زمان و شاخص‌های عملکرد درخواست‌های Fleet در Log.

این پوشه مسئولیت‌های زیر را بر عهده ندارد:

- برقراری HTTP server یا پردازش مستقیم درخواست و پاسخ HTTP؛
- احراز هویت کاربر یا تصمیم‌گیری درباره مجوز دسترسی؛
- اجرای مستقیم درخواست‌های Zabbix API؛
- پیاده‌سازی الگوریتم‌های ارزیابی سلامت تجهیزات؛
- ارسال اعلان یا مدیریت تأیید هشدار؛
- ذخیره تاریخچه سلامت یا نگهداری داده پایدار.

## 3. جایگاه در معماری

این پوشه در لایه Application قرار دارد. سرویس‌های آن از Repository و سرویس سلامت استفاده می‌کنند و خروجی را برای Routeهای HTTP آماده می‌سازند.

ارتباط سطح بالا:

- لایه HTTP، متدهای FleetService را از طریق توابع واسط Route فراخوانی می‌کند.
- `FleetService` دریافت Host و ارزیابی سلامت را هماهنگ می‌کند.
- `vehicle_presenter.py` داده سلامت و تجهیزات را به قرارداد خروجی تبدیل می‌کند.
- `overview.py` فهرست رکوردهای آماده‌شده را به پاسخ تجمیعی ناوگان تبدیل می‌کند.
- `container.py` وابستگی‌های واقعی را می‌سازد و به FleetService تزریق می‌کند.

## 4. محتوای مستقیم پوشه

| مورد | نوع | مسئولیت / وضعیت |
|---|---|---|
| `__init__.py` | Python package initializer | فقط Docstring مربوط به مسئولیت و وضعیت اولیه Package را دارد؛ export یا منطق اجرایی تعریف نمی‌کند. |
| `service.py` | ماژول سرویس کاربردی | پیاده‌سازی `FleetService`، ساخت رکورد خودرو، دریافت جزئیات و دریافت ناوگان، همراه اندازه‌گیری عملکرد. |
| `service.py.md` | مستند فایل | شرح مستقل کلاس، متدها، قراردادها و رفتار سرویس Fleet. |
| `overview.py` | ماژول تجمیع | محاسبه شمارنده‌ها و توزیع وضعیت و ساخت پاسخ نمای کلی ناوگان. |
| `overview.py.md` | مستند فایل | شرح مستقل تابع `build_fleet_overview` و قرارداد خروجی آن. |
| `presenters/` | زیرپوشه | تبدیل داده داخلی سلامت و تجهیزات به ساختار قابل ارائه در قرارداد خروجی. |
| `presenters.md` | مستند زیرپوشه | مستند معماری و ارتباط اجزای زیرپوشه Presenter. |

مستندهای Markdown در زمان اجرای برنامه وارد نمی‌شوند و صرفاً برای توسعه و نگهداری هستند.

## 5. معرفی زیرپوشه‌ها

### 5.1. `presenters/`

این زیرپوشه شامل ماژول اجرایی `vehicle_presenter.py` و فایل `__init__.py` است. Presenter داده سلامت را از داده تجهیزات جدا می‌کند و ساختار عمومی خروجی را می‌سازد.

مسیر مصرف اصلی:

`FleetService._build_vehicle → present_vehicle_health → present_equipment`

جزئیات فایل و قراردادهای خروجی در [مستند پوشه presenters](fleet/presenters.md) و [مستند vehicle_presenter.py](fleet/presenters/vehicle_presenter.py.md) ثبت شده‌اند.

## 6. ارتباط فایل‌های اصلی

### 6.1. `service.py`

نقطه هماهنگ‌کننده عملیات Fleet است. کلاس `FleetService` از `host_repository` برای یافتن Host و از `health_service` برای ارزیابی سلامت استفاده می‌کند. سپس داده را از Presenter عبور می‌دهد.

دو مسیر کاربردی اصلی دارد:

- `get_vehicle(vehicle_id)`: دریافت یک خودرو با شناسه عددی؛ در صورت نبود Host مقدار `None` برمی‌گرداند.
- `get_fleet()`: دریافت تمام Hostهای فعال، ساخت رکورد هر خودرو و ارسال فهرست به تابع نمای کلی.

### 6.2. `overview.py`

تابع `build_fleet_overview(vehicles, generated_at)` روی رکوردهای آماده‌شده کار می‌کند. این تابع منطق ارزیابی سلامت را اجرا نمی‌کند و به Repository یا سرویس خارجی وابسته نیست.

خروجی شامل `generated_at`، دیکشنری `counts` و فهرست `vehicles` است. شمارنده‌های وضعیت سلامت و شمارنده‌های ناپایداری Ping دو معیار جدا هستند؛ بنابراین `counts.unstable` لزوماً با `counts.status_distribution.unstable` برابر نیست.

### 6.3. رابطه میان سه جزء اجرایی

```mermaid
flowchart TD
    A[Fleet HTTP Route] --> B[FleetService]
    B --> C[HostRepository]
    B --> D[HealthService]
    D --> B
    B --> E[Vehicle Presenter]
    E --> B
    B --> F[Vehicle records]
    F --> G[build_fleet_overview]
    G --> H[Fleet response]
    B --> I[Vehicle detail response]
```

در مسیر جزئیات یک خودرو، خروجی مستقیماً از `FleetService` بازمی‌گردد و تابع `build_fleet_overview` اجرا نمی‌شود. در مسیر ناوگان، پس از ساخت تمام رکوردها، تابع نمای کلی اجرا می‌شود.

## 7. وابستگی‌ها و مرزهای ارتباطی

| جزء | مسیر واقعی | نوع ارتباط | نقش |
|---|---|---|---|
| `build_fleet_service` | `app/core/container.py` | ساخت و تزریق وابستگی | ایجاد Zabbix Client، HostRepository، HealthRepository، HealthService و FleetService |
| `HostRepository` | `infrastructure/zabbix/repositories/host_repository.py` | مستقیم از طریق تزریق | دریافت Host فعال یا جست‌وجوی خودرو |
| `HealthService` | `application/health/service.py` | مستقیم از طریق تزریق | ارزیابی سلامت خودرو |
| `HealthRepository` | `infrastructure/zabbix/repositories/health_repository.py` | غیرمستقیم از مسیر HealthService | تأمین داده ارزیابی سلامت |
| `present_vehicle_health` | `application/fleet/presenters/vehicle_presenter.py` | Import مستقیم در service.py | تبدیل داده سلامت و تجهیزات |
| `build_fleet_overview` | `application/fleet/overview.py` | Import مستقیم در service.py | ساخت شمارنده‌ها و نمای کلی |
| `collect_api_metrics` | `infrastructure/zabbix/request_metrics.py` | Import مستقیم در service.py | جمع‌آوری شاخص‌های درخواست Zabbix برای Log تشخیصی |
| Fleet Route | `interfaces/http/routes/fleet.py` | مصرف‌کننده بیرونی | اعتبارسنجی وجود سرویس و شکل کلی پاسخ |
| HTTP Handler | `interfaces/http/routes/notifications.py` | مسیریابی HTTP | رسیدگی به مسیرهای `/api/fleet` و `/api/vehicle` |

### 7.1. ساخت وابستگی‌ها

در `app/core/container.py`، تابع `build_fleet_service` در صورت دریافت نکردن config یا client، آن‌ها را می‌سازد؛ سپس `HostRepository`، `HealthRepository` و `HealthService` را ایجاد کرده و به `FleetService` تزریق می‌کند.

تابع `build_http_services` نیز یک Zabbix Client مشترک می‌سازد و همان FleetService را در مجموعه سرویس‌های HTTP قرار می‌دهد. همچنین این سرویس در ساخت `VehicleManagementService` استفاده می‌شود و در صورت فعال بودن صریح Bale، به `VehicleNotificationService` نیز تزریق می‌شود. این استفاده‌های ثانویه به معنی قرار گرفتن منطق آن قابلیت‌ها در پوشه Fleet نیست.

## 8. جریان‌های واقعی اجرا

### 8.1. دریافت نمای کلی ناوگان

1. درخواست HTTP به مسیر `GET /api/fleet` می‌رسد.
2. Handler در `interfaces/http/routes/notifications.py` وجود Query String را بررسی می‌کند؛ Query String پشتیبانی نمی‌شود.
3. در صورت پیکربندی نبودن FleetService، پاسخ 404 داده می‌شود.
4. تابع `get_fleet_payload` در `interfaces/http/routes/fleet.py`، متد `FleetService.get_fleet` را فراخوانی و دیکشنری بودن نتیجه را بررسی می‌کند.
5. سرویس، Hostهای فعال را از Repository دریافت می‌کند.
6. برای هر Host، `_build_vehicle` اجرا می‌شود؛ این متد ارزیابی سلامت و Presenter را فراخوانی می‌کند.
7. فهرست رکوردها با زمان `self.clock()` به `build_fleet_overview` داده می‌شود.
8. نتیجه به‌صورت JSON با HTTP 200 بازگردانده می‌شود؛ خطاهای مدیریت‌شده در Handler به پاسخ 500 تبدیل می‌شوند.

### 8.2. دریافت جزئیات یک خودرو

1. درخواست به مسیر `GET /api/vehicle?id=<vehicle_id>` می‌رسد.
2. Handler پارامترها را تجزیه می‌کند و وجود دقیقاً یک پارامتر `id` با مقدار عددی را الزامی می‌داند.
3. `get_vehicle_payload` متد `FleetService.get_vehicle` را فراخوانی می‌کند.
4. سرویس شناسه را به رشته تبدیل و فاصله‌های ابتدا و انتها را حذف می‌کند؛ مقدار غیرعددی باعث `ValueError` می‌شود.
5. Repository با `get_by_name` Host متناظر را پیدا می‌کند.
6. اگر Host موجود باشد، `_build_vehicle` رکورد آن را می‌سازد؛ اگر موجود نباشد، نتیجه `None` است.
7. Handler برای نتیجه تهی پاسخ 404 و برای نتیجه معتبر پاسخ 200 می‌دهد.

### 8.3. ثبت تشخیص عملکرد

هر دو مسیر عمومی سرویس در محدوده `collect_api_metrics()` اجرا می‌شوند. مدت کل عملیات، زمان جست‌وجوی Host، تعداد و زمان API callها، روش‌های API، تعداد خودروها، وضعیت‌های گزارش‌شده، خودروهای کندتر و پرچم شکست در Log با نام `fleet_diagnostics` ثبت می‌شود. در صورت Exception، مقدار `metrics.failed` فعال و خطا دوباره پرتاب می‌شود؛ ثبت تشخیص در بلوک `finally` انجام می‌شود.

## 9. قراردادهای مشترک پوشه

- شناسه نمایشی خودرو در خروجی با کلید `vehicle_id` و شناسه Host با کلید `host_id` ارائه می‌شود.
- وضعیت فعال بودن Host از مقدار `host.status` استخراج می‌شود؛ مقدار رشته‌ای `"0"` به معنی فعال بودن است.
- داده سلامت و تجهیزات خروجی از Presenter عبور می‌کند؛ قرارداد جزئی آن در مستند Presenter قرار دارد.
- پاسخ نمای کلی دارای `generated_at`، `counts` و `vehicles` است.
- وضعیت‌های توزیع‌شده در Overview عبارت‌اند از `healthy`، `problem`، `unknown`، `disconnected` و `unstable`.
- شمارنده ناپایداری روتر بر اساس پرچم severe و وضعیت Ping محاسبه می‌شود؛ توزیع وضعیت سلامت بر اساس `health.status` محاسبه می‌شود.
- خروجی این پوشه داده لحظه‌ای حاصل از فراخوانی Repository و HealthService است؛ در این پوشه سازوکار ذخیره تاریخچه تعریف نشده است.

## 10. آزمون‌ها و کنترل کیفیت

آزمون‌های مرتبط شناسایی‌شده:

| مسیر | محدوده پوشش |
|---|---|
| `tests/unit/test_fleet_service.py` | شمارنده‌های Overview، تفکیک SNMP از سلامت روتر، شمارش severe/partial بدون دوباره‌شماری، عدم تغییر فهرست ورودی، ساخت رکورد خودرو، جزئیات خودرو، شناسه نامعتبر، نبود Host و ناوگان خالی |
| `tests/unit/test_vehicle_presenter.py` | نگاشت وضعیت، تبدیل Router/NVR/Cameras، معیارهای ICMP، ناپایداری شدید و جزئی، جداسازی health و equipment |
| `tests/unit/test_fleet_http_route.py` | پاسخ HTTP نمای کلی و جزئیات، Query نامعتبر، شناسه نامعتبر/تکراری، نبود خودرو و نبود FleetService |

این مستند فایل‌های آزمون و سناریوهای موجود را بررسی می‌کند؛ اجرای تست‌ها در زمان تهیه این مستند انجام نشده است. پوشش کامل همه شاخه‌های خطا، داده‌های با نوع نامعتبر و همه حالت‌های شکست Repository از این آزمون‌ها قابل تأیید نیست.

## 11. نکات توسعه و نگهداری

1. منطق ارزیابی سلامت باید در `HealthService` و لایه‌های مربوط به آن باقی بماند؛ `FleetService` هماهنگ‌کننده دریافت و آماده‌سازی پاسخ است.
2. تغییر قرارداد رکورد خودرو باید هم‌زمان با Presenter، `FleetService`، Routeهای HTTP و مصرف‌کنندگان API بررسی شود.
3. تغییر کلیدهای ورودی Overview باید با خروجی Presenter و آزمون‌های `test_fleet_service.py` هماهنگ شود.
4. تغییر معنای شمارنده‌های `unstable` یا `status_distribution` باید صریح و همراه با آزمون انجام شود؛ این دو معیار فعلی یکسان نیستند.
5. تغییر رفتار Host فعال/غیرفعال باید با قرارداد Zabbix Host و آزمون‌های سرویس بررسی شود.
6. هر تغییر در امضا یا نحوه ساخت `FleetService` باید در `app/core/container.py` و نقاط تزریق آن بازبینی شود.
7. تغییر مسیرهای API یا شکل خطاها باید در `interfaces/http/routes/fleet.py`، Handler و آزمون Route بررسی شود.
8. شاخص‌های `fleet_diagnostics` برای عیب‌یابی عملکرد هستند؛ تغییر نام یا قالب آن‌ها ممکن است بر جست‌وجو و تحلیل Log اثر بگذارد.
9. فایل‌های Markdown داخل پوشه بخشی از اجرای برنامه نیستند؛ به‌روزرسانی مستندات باید همراه تغییر رفتار سورس انجام شود.

## 12. رفتار پیاده‌سازی‌شده، قرارداد و پیشنهادها

### 12.1. رفتار پیاده‌سازی‌شده

- FleetService از HostRepository و HealthService تزریق‌شده استفاده می‌کند.
- هر خودرو پیش از قرار گرفتن در خروجی از مسیر Presenter عبور می‌کند.
- نمای کلی با `build_fleet_overview` ساخته می‌شود.
- درخواست جزئیات خودرو در صورت نبود Host مقدار `None` برمی‌گرداند.
- درخواست نمای کلی و جزئیات از طریق Routeهای HTTP قابل دسترسی هستند.
- شاخص‌های تشخیصی عملکرد در Log ثبت می‌شوند.

### 12.2. قراردادهای قابل مشاهده

- شناسه خودرو در `get_vehicle` باید عددی باشد.
- مسیر `/api/fleet` در پیاده‌سازی فعلی Query String را نمی‌پذیرد.
- خروجی Fleet Route باید دیکشنری باشد.
- مسیر جزئیات در صورت نبود خودرو به 404 نگاشت می‌شود.

### 12.3. پیشنهادهای آتی

- در صورت نیاز عملی، می‌توان آزمون‌های صریح بیشتری برای داده ناقص یا دارای نوع نامعتبر در مرز Fleet اضافه کرد.
- اگر مصرف‌کنندگان به تعریف یکسانی از ناپایداری نیاز دارند، می‌توان قرارداد و نام‌گذاری شمارنده‌های روتر و وضعیت کلی را در یک تغییر مستقل بازبینی کرد؛ در وضعیت فعلی این معیارها عمداً از مسیرهای داده متفاوت محاسبه می‌شوند.

پیشنهادها قابلیت پیاده‌سازی‌شده نیستند و در این مستندسازی هیچ تغییری در سورس یا تست‌ها اعمال نمی‌شود.

## 13. عیب‌یابی در سطح پوشه

| نشانه | مسیر بررسی |
|---|---|
| فهرست ناوگان خالی است | `HostRepository.get_active_vehicle_hosts` و گروه/وضعیت Hostها در Zabbix |
| جزئیات خودرو پیدا نمی‌شود | شناسه ارسالی و `HostRepository.get_by_name` |
| وضعیت سلامت یا تجهیزات ناقص است | `HealthService.evaluate_vehicle` و سپس `present_vehicle_health` |
| شمارنده‌های نمای کلی نادرست‌اند | مسیرهای داده در `build_fleet_overview` و قرارداد Presenter |
| شمارنده unstable با توزیع وضعیت برابر نیست | تفاوت معیار Ping/severe با `health.status` را بررسی کنید |
| پاسخ API برابر 404 است | پیکربندی FleetService یا نبود Host متناظر |
| پاسخ API برابر 400 است | Query String مسیر Fleet یا قالب/تعداد پارامترهای مسیر Vehicle |
| پاسخ API برابر 500 است | Log سرویس، Exception در Repository/HealthService/Presenter و پیام `fleet_diagnostics` |
| زمان پاسخ زیاد است | فیلدهای `total_ms`، `host_lookup_ms`، `api_ms` و `slowest_vehicles` در Log تشخیصی |

## 14. محدوده این مستند

این فایل معماری پوشه `application/fleet/`، ارتباط فایل‌های مستقیم و جریان‌های اصلی را توضیح می‌دهد. جزئیات پیاده‌سازی هر تابع و قراردادهای اختصاصی در مستند فایل‌های مربوط باقی می‌ماند:

- [مستند service.py](fleet/service.py.md)
- [مستند overview.py](fleet/overview.py.md)
- [مستند پوشه presenters](fleet/presenters.md)

جزئیات Route، Repository، HealthService و Container در مستندات همان اجزا نگهداری می‌شود و این مستند جایگزین آن‌ها نیست.
