# مستند `application/fleet/service.py`

## 1. شناسنامه

| مشخصه | مقدار |
|---|---|
| مسیر فایل | `application/fleet/service.py` |
| نوع | ماژول پایتون |
| لایه معماری | Application / Fleet |
| جزء اصلی | کلاس `FleetService` |
| مسئولیت | دریافت اطلاعات خودرو و ناوگان، ارزیابی سلامت، ساخت قرارداد خروجی و ثبت زمان/آمار اجرای درخواست |
| نوع عملیات | خواندنی (Read-only) |
| منابع داده | Zabbix از طریق Repository و HealthService |
| مصرف‌کنندگان HTTP | مسیرهای `/api/fleet` و `/api/vehicle` |
| Composition Root | `app/core/container.py` |
| آزمون اصلی | `tests/unit/test_fleet_service.py` |

این سرویس داده ناوگان را از Repository دریافت می‌کند و برای هر خودرو نتیجه ارزیابی سلامت را به Presenter می‌سپارد. سرویس عملیات تغییر Host یا عضویت گروه‌ها را انجام نمی‌دهد؛ مدیریت عضویت خودروها در سرویس مستقل مدیریت خودرو قرار دارد.

## 2. هدف و دلیل وجود

`FleetService` نقطه هماهنگ‌کننده لایه Application برای دو نیاز خواندنی است:

- دریافت نمای کلی تمام خودروهای فعال عضو گروه ناوگان؛
- دریافت جزئیات یک خودرو بر اساس شناسه فنی آن.

این کلاس مسئولیت‌های زیر را بر عهده دارد:

1. درخواست داده Host از `HostRepository`.
2. درخواست ارزیابی سلامت هر خودرو از `HealthService`.
3. تبدیل نتیجه ارزیابی به قرارداد ارائه با `present_vehicle_health`.
4. ساخت رکورد استاندارد خودرو و، در مسیر ناوگان، تحویل فهرست به `build_fleet_overview`.
5. ثبت زمان کل، زمان دریافت Host، زمان ارزیابی خودروها و آمار APIهای Zabbix در Log.

این سرویس خودش منطق تشخیص سلامت، قواعد وضعیت تجهیزات، ارتباط مستقیم JSON-RPC با Zabbix، ساخت پاسخ HTTP، احراز هویت یا مدیریت عضویت خودرو را پیاده‌سازی نمی‌کند.

## 3. جایگاه در معماری و جریان واقعی

### 3.1. ساخت و تزریق وابستگی‌ها

در `app/core/container.py`، تابع `build_fleet_service` وابستگی‌های واقعی را می‌سازد:

1. در صورت نبود Config، تنظیمات با `load_config()` بارگذاری می‌شوند.
2. در صورت نبود Client، یک `ZabbixClient` ساخته می‌شود.
3. `HostRepository` با Client و Config ساخته می‌شود.
4. `HealthRepository` با همان Client ساخته می‌شود.
5. `HealthService` با HealthRepository ساخته می‌شود.
6. این دو سرویس به `FleetService` تزریق می‌شوند.

در `build_http_services`، سرویس ناوگان ساخته و در مجموعه سرویس‌های HTTP بازگردانده می‌شود. در `interfaces/http/app.py`، این مجموعه به Handler تزریق می‌شود.

### 3.2. جریان دریافت نمای کلی ناوگان

```mermaid
flowchart TD
    A[HTTP GET /api/fleet] --> B[Handler]
    B --> C[get_fleet_payload]
    C --> D[FleetService.get_fleet]
    D --> E[HostRepository.get_active_vehicle_hosts]
    E --> F[فهرست Hostهای فعال و عددی]
    F --> G[حلقه روی Hostها]
    G --> H[FleetService._build_vehicle]
    H --> I[HealthService.evaluate_vehicle]
    I --> J[Vehicle Presenter]
    J --> K[رکورد استاندارد خودرو]
    K --> G
    G --> L[build_fleet_overview]
    L --> M[ثبت diagnostics در finally]
    M --> N[HTTP JSON response]
```

رفتار واقعی Repository در `infrastructure/zabbix/repositories/host_repository.py` مهم است: `get_active_vehicle_hosts` خودروها را از Host Group تنظیم‌شده در Zabbix می‌گیرد، نام فنی عددی و وضعیت فعال (`status == "0"`) را می‌پذیرد، موارد تکراری را بر اساس نام فنی حذف و خروجی را بر اساس شناسه عددی مرتب می‌کند.

### 3.3. جریان دریافت جزئیات یک خودرو

```mermaid
flowchart TD
    A[HTTP GET /api/vehicle?id=...] --> B[Handler]
    B --> C[get_vehicle_payload]
    C --> D[FleetService.get_vehicle]
    D --> E[اعتبارسنجی شناسه عددی]
    E --> F[HostRepository.get_by_name]
    F --> G{Host پیدا شد؟}
    G -- خیر --> H[None]
    G -- بله --> I[_build_vehicle]
    I --> J[HealthService و Presenter]
    J --> K[رکورد استاندارد خودرو]
    K --> L[ثبت diagnostics در finally]
    L --> M[HTTP JSON response یا 404]
```

Route پیش از فراخوانی سرویس پارامتر `id` را از نظر وجود، تکراری نبودن و عددی بودن بررسی می‌کند. سرویس نیز اعتبارسنجی عددی مستقل خود را دارد تا قراردادش فقط به HTTP وابسته نباشد.

## 4. وابستگی‌ها و قراردادهای مشترک

| وابستگی | مسیر واقعی | نوع ارتباط | کاربرد |
|---|---|---|---|
| `build_fleet_overview` | `application/fleet/overview.py` | مستقیم، فقط مسیر ناوگان | ساخت شمارنده‌ها و پاسخ تجمیعی |
| `present_vehicle_health` | `application/fleet/presenters/vehicle_presenter.py` | مستقیم، هر خودرو | جداسازی health و equipment و آماده‌سازی قرارداد خروجی |
| `collect_api_metrics` | `infrastructure/zabbix/request_metrics.py` | مستقیم، هر درخواست متدهای عمومی | فعال‌سازی محدوده جمع‌آوری آمار API |
| `HostRepository` | `infrastructure/zabbix/repositories/host_repository.py` | تزریق‌شده | جست‌وجوی Host یا دریافت خودروهای فعال |
| `HealthService` | `application/health/service.py` | تزریق‌شده | ارزیابی سلامت بر اساس Host ID |
| `ZabbixClient` | `infrastructure/zabbix/client.py` | غیرمستقیم از Repository | اجرای درخواست‌های Zabbix |
| `get_fleet_payload` و `get_vehicle_payload` | `interfaces/http/routes/fleet.py` | مصرف‌کننده HTTP | اعتبارسنجی وجود سرویس و نوع پاسخ |
| `build_fleet_service` | `app/core/container.py` | سازنده/تزریق وابستگی | ساخت نمونه واقعی سرویس |
| `FleetService` tests | `tests/unit/test_fleet_service.py` | آزمون | آزمون واحد و آزمون تجمیع |

### 4.1. قرارداد Host

سرویس از رکورد Host این فیلدها را می‌خواند:

| فیلد | کاربرد |
|---|---|
| `hostid` | شناسه داخلی Zabbix و ورودی ارزیابی سلامت |
| `host` | شناسه فنی خودرو و مقدار `vehicle_id` |
| `name` | نام نمایشی؛ در صورت falsy بودن رشته خالی |
| `status` | تعیین `host_enabled`؛ فقط رشته `"0"` فعال است |

در مسیر ناوگان، Repository رکوردهای دارای این فیلدها را برمی‌گرداند. در مسیر جزئیات، `get_by_name` باید Host یکتا یا `None` برگرداند.

### 4.2. قرارداد خروجی رکورد خودرو

خروجی `_build_vehicle` به شکل زیر است:

```python
{
    "schema_version": presented["schema_version"],
    "vehicle_id": str(host["host"]),
    "host_id": str(host["hostid"]),
    "name": host.get("name") or "",
    "host_enabled": str(host.get("status", "0")) == "0",
    "health": presented["health"],
    "problems_count": len(problems),
    "unknowns_count": len(unknowns),
    "disconnected_count": int(raw_health.get("disconnected_count", 0) or 0),
    "equipment": presented["equipment"],
}
```

جزئیات Schema بخش‌های `health` و `equipment` متعلق به قرارداد Presenter است و در مستند مستقل `application/fleet/presenters/vehicle_presenter.py.md` توضیح داده شده است.

## 5. اجزای داخلی ماژول

### 5.1. Importها

- `logging`: ثبت رخداد ناشناخته و گزارش تشخیصی.
- `time`: تأمین ساعت پیش‌فرض سرویس با `time.time`.
- `perf_counter`: اندازه‌گیری مدت عملیات، مستقل از ساعت تقویمی.
- `build_fleet_overview`: تجمیع خروجی ناوگان.
- `present_vehicle_health`: تبدیل نتیجه سلامت به ساختار قابل ارائه.
- `collect_api_metrics`: محدوده جمع‌آوری آمار درخواست‌های Zabbix.

### 5.2. Logger

`logger` با نام `fleet_monitoring.fleet` ساخته می‌شود. این ماژول دو نوع رخداد ثبت می‌کند:

- هشدار `fleet_unknown` هنگام آن‌که وضعیت خام سلامت خودرو `unknown` باشد؛
- گزارش سطح INFO با نام `fleet_diagnostics` در پایان هر اجرای `get_vehicle` یا `get_fleet`.

این ماژول Handler یا تنظیمات سراسری Logging را پیکربندی نمی‌کند.

## 6. کلاس و متدها

### 6.1. `FleetService.__init__(host_repository, health_service, clock=None)`

**هدف و مسئولیت:** نگهداری وابستگی‌های موردنیاز سرویس و تعیین منبع زمان. این سازنده هیچ درخواست Zabbix یا ارزیابی سلامت انجام نمی‌دهد.

**محل و شرایط فراخوانی:** در Composition Root یعنی `build_fleet_service` از `app/core/container.py`، پس از ساخت Repository و HealthService فراخوانی می‌شود. در تست‌ها نیز نمونه با Fakeها ساخته می‌شود.

**ورودی‌ها و پارامترها:**

| پارامتر | نوع مورد انتظار | الزامی | توضیح |
|---|---|---|---|
| `host_repository` | شیء دارای `get_by_name` و `get_active_vehicle_hosts` | بله | منبع اطلاعات Host |
| `health_service` | شیء دارای `evaluate_vehicle(host_id)` | بله | ارزیاب سلامت |
| `clock` | تابع بدون آرگومان با خروجی قابل استفاده به‌عنوان زمان | خیر | منبع زمان تولید نمای کلی؛ مقدار پیش‌فرض `None` |

**وابستگی‌ها و منابع:** در صورت falsy بودن `clock`، از `time.time` استفاده می‌شود. سازنده به Zabbix، فایل، پایگاه داده یا شبکه متصل نمی‌شود.

**جریان اجرای واقعی:**
1. `host_repository` روی نمونه ذخیره می‌شود.
2. `health_service` روی نمونه ذخیره می‌شود.
3. `clock` در صورت truthy بودن همان تابع ورودی است؛ در غیر این صورت `time.time` انتخاب می‌شود.

**خروجی و نتیجه:** نمونه آماده استفاده از `FleetService`؛ سازنده مقدار کاربردی مستقلی بازنمی‌گرداند.

**آثار جانبی:** فقط مقداردهی ویژگی‌های نمونه؛ بدون I/O.

**خطاها و شرایط مرزی:** سازنده نوع یا قابلیت اشیای تزریق‌شده را اعتبارسنجی نمی‌کند. وابستگی نامعتبر هنگام اجرای متد مربوط خطا ایجاد می‌کند. چون انتخاب ساعت با `clock or time.time` انجام می‌شود، callableهای falsy نیز به ساعت پیش‌فرض تبدیل می‌شوند.

**نحوه استفاده:**
```python
service = FleetService(
    host_repository=host_repository,
    health_service=health_service,
    clock=lambda: 1700000000,
)
```

**آزمون‌ها:** تست‌های `TestFleetService` در `tests/unit/test_fleet_service.py` نمونه سرویس را با Fake Repository و Fake HealthService می‌سازند و در برخی موارد ساعت ثابت تزریق می‌کنند. آزمون جداگانه‌ای برای رفتار ساعت پیش‌فرض در فایل بررسی‌شده وجود ندارد.

**نکات نگهداری و توسعه:** امضای سازنده قرارداد تزریق وابستگی است. تغییر نام متدهای Repository یا HealthService باید با `build_fleet_service` و Fakeهای تست هماهنگ شود. تزریق clock امکان آزمون‌پذیری زمان تولید نمای کلی را فراهم می‌کند.

### 6.2. `FleetService._build_vehicle(host)`

**هدف و مسئولیت:** تبدیل یک Host دریافتی از Repository به رکورد خودرو مطابق قرارداد Fleet API. این متد ارزیابی سلامت را به HealthService واگذار و نتیجه را با Presenter آماده می‌کند.

**محل و شرایط فراخوانی:** از `get_vehicle` پس از یافتن Host و از `get_fleet` برای هر Host فعال فراخوانی می‌شود. خروجی در جزئیات خودرو مستقیماً بازگردانده می‌شود یا به فهرست ورودی `build_fleet_overview` افزوده می‌شود.

**ورودی‌ها و پارامترها:** یک دیکشنری Host با کلیدهای الزامی `hostid` و `host` و کلیدهای اختیاری `name` و `status`. مقدار `hostid` و `host` با `str` تبدیل می‌شود. ساختار Host باید با قرارداد Repository سازگار باشد.

**وابستگی‌ها و منابع:**
- `self.health_service.evaluate_vehicle(host_id)` برای ارزیابی سلامت؛
- `present_vehicle_health(raw_health)` برای تبدیل ساختار سلامت؛
- Logger ماژول برای هشدار وضعیت unknown.

این متد Repository را مستقیماً فراخوانی نمی‌کند و مستقیماً با Zabbix یا فایل و پایگاه داده ارتباط ندارد؛ ارزیابی سلامت ممکن است از طریق وابستگی خود به Repository و Zabbix درخواست خارجی ایجاد کند.

**جریان اجرای واقعی:**
1. `host["hostid"]` به رشته تبدیل می‌شود.
2. ارزیابی سلامت با همین Host ID انجام می‌شود.
3. فهرست `problems` و `unknowns` از نتیجه خام خوانده می‌شود؛ مقدار falsy یا غایب به فهرست خالی تبدیل می‌شود.
4. اگر وضعیت خام `unknown` باشد، حداکثر هشت دلیل اول به رشته متنی تبدیل و با جداکننده ` | ` ترکیب می‌شوند. اگر دلیلی موجود نباشد، مقدار `no_unknown_reasons` ثبت می‌شود.
5. رخداد هشدار شامل شناسه فنی خودرو، Host ID، تعداد unknownها و دلایل ثبت می‌شود.
6. `present_vehicle_health` داده خام را به دو بخش `health` و `equipment` تبدیل می‌کند.
7. رکورد نهایی با نسخه Schema، شناسه‌ها، نام، فعال بودن Host، خلاصه سلامت، تعداد مشکلات، تعداد unknownها، تعداد قطع‌شدگی و تجهیزات ساخته می‌شود.

**خروجی و نتیجه:** یک دیکشنری مطابق قرارداد بخش 4.2. مقدار `host_enabled` فقط وقتی True است که `str(host.get("status", "0")) == "0"`. این تبدیل مستقل از فیلتر فعال بودن Repository است؛ بنابراین در جزئیات خودرو نیز مقدار واقعی status نمایش داده می‌شود.

**آثار جانبی:**
- اجرای HealthService ممکن است باعث درخواست‌های خواندنی Zabbix شود.
- در وضعیت خام unknown، یک Log سطح WARNING ثبت می‌شود.
- خود متد Host یا داده خام سلامت را تغییر نمی‌دهد.
- Presenter برای آماده‌سازی سلامت از کپی داده استفاده می‌کند؛ جزئیات آن در مستند Presenter آمده است.

**خطاها و شرایط مرزی:**
- نبود `hostid` یا `host` باعث `KeyError` می‌شود.
- خطای HealthService یا Presenter بدون تبدیل در این متد منتشر می‌شود.
- اگر خروجی HealthService دیکشنری نباشد یا ساختار مورد انتظار را نداشته باشد، عملیات `get` یا Presenter ممکن است خطا دهد.
- مقدار `problems` و `unknowns` باید رفتار فهرست‌مانند داشته باشد؛ نوع نامعتبر ممکن است در `len` یا برش خطا ایجاد کند.
- مقدار نامعتبر `disconnected_count` ممکن است هنگام `int` باعث `ValueError` یا `TypeError` شود.
- برای Host فاقد `status` مقدار پیش‌فرض `"0"` استفاده می‌شود و در خروجی فعال تلقی می‌شود.
- وضعیت unknown تنها بر اساس `raw_health["status"]` دقیقاً برابر `unknown` هشدار تولید می‌کند.

**نحوه استفاده:**
```python
vehicle = service._build_vehicle({
    "hostid": "1001",
    "host": "1050",
    "name": "Vehicle 1050",
    "status": "0",
})
```
این متد خصوصی است و نقطه استفاده عمومی آن `get_vehicle` یا `get_fleet` است.

**آزمون‌ها:** آزمون `test_builds_vehicle_records_from_hosts_and_health` در `tests/unit/test_fleet_service.py` شناسه‌های Host، ترتیب ارزیابی، زمان، وضعیت فعال بودن، شمارنده unknown و disconnected و ساخت خروجی ناوگان را بررسی می‌کند. آزمون `test_get_vehicle_returns_vehicle_details` نیز خروجی Presenter را از منظر جداسازی health و equipment و نسخه Schema بررسی می‌کند. آزمون مستقلی برای تمام ورودی‌های نامعتبر Host و HealthService در فایل مشاهده‌شده وجود ندارد.

**نکات نگهداری و توسعه:**
- تغییر نام یا نوع فیلدهای Host باید با `HostRepository` و تست Fakeها هماهنگ شود.
- تغییر ساختار خروجی Presenter باید با قرارداد رکورد Fleet، Route و مصرف‌کنندگان Frontend بررسی شود.
- تغییر معنای `host_enabled` نباید با فیلتر فعال بودن Repository اشتباه گرفته شود.
- اضافه کردن فیلد جدید به رکورد خودرو یک تغییر قرارداد API است و باید آزمون و مصرف‌کنندگان آن بازبینی شوند.
- دلایل unknown در Log محدود به هشت مورد است؛ تغییر این محدودیت باید با ملاحظات حجم و حساسیت Log سنجیده شود.

### 6.3. `FleetService._log_diagnostics(operation, started, metrics, host_lookup_ms, evaluation_times, result)`

**هدف و مسئولیت:** تولید یک Log ساختاریافته از عملکرد درخواست جزئیات خودرو یا نمای کلی ناوگان. این متد برای مشاهده زمان‌ها، تعداد درخواست‌های Zabbix، روش‌های API، تعداد خودروها، وضعیت‌ها و کندترین ارزیابی‌ها استفاده می‌شود؛ داده خروجی سرویس را تغییر نمی‌دهد.

**محل و شرایط فراخوانی:** به‌صورت `staticmethod` و در بلوک `finally` هر دو متد `get_vehicle` و `get_fleet` فراخوانی می‌شود؛ بنابراین در مسیر موفق و مسیر خطا اجرا می‌شود.

**ورودی‌ها و پارامترها:**

| پارامتر | کاربرد |
|---|---|
| `operation` | برچسب عملیات؛ در حال حاضر `vehicle` یا `fleet` |
| `started` | زمان شروع اندازه‌گیری بر مبنای `perf_counter` |
| `metrics` | شیء آمار جمع‌آوری‌شده در محدوده درخواست |
| `host_lookup_ms` | مدت جست‌وجوی Host بر حسب میلی‌ثانیه |
| `evaluation_times` | فهرست زوج‌های شناسه خودرو و مدت ارزیابی |
| `result` | نتیجه نهایی موجود تا لحظه اجرای Log؛ در صورت خطا ممکن است None باشد |

**وابستگی‌ها و منابع:** از `perf_counter`، ویژگی‌های `api_methods`، `api_calls`، `api_time_ms` و `failed` در metrics و Logger ماژول استفاده می‌کند. داده‌های metrics توسط `collect_api_metrics` و Decoratorهای API در محدوده ContextVar جمع‌آوری می‌شوند.

**جریان اجرای واقعی:**
1. مدت کل از اختلاف `perf_counter()` و `started` محاسبه می‌شود.
2. شمار APIها بر اساس نام متد و به ترتیب الفبایی به رشته تبدیل می‌شود؛ در نبود متد مقدار `-` است.
3. پنج ارزیابی با بیشترین زمان انتخاب و به شکل شناسه:زمان مرتب می‌شوند.
4. تعداد خودروها ابتدا از طول `evaluation_times` گرفته می‌شود.
5. اگر نتیجه دیکشنری و عملیات `fleet` باشد، توزیع وضعیت از `counts.status_distribution` و تعداد خودرو از `counts.total` استخراج می‌شود.
6. اگر نتیجه دیکشنری و عملیات غیر fleet باشد، وضعیت از `result.health.status` استخراج می‌شود.
7. یک Log سطح INFO با زمان کل، زمان lookup، تعداد و زمان API، روش‌ها، تعداد خودرو، تعداد ارزیابی‌ها، توزیع وضعیت‌ها، پنج مورد کندتر و پرچم failed ثبت می‌شود.

**خروجی و نتیجه:** مقدار بازگشتی ندارد؛ یک Log سطح INFO با پیشوند `fleet_diagnostics` تولید می‌کند.

**آثار جانبی:** ثبت Log. این متد درخواست شبکه‌ای یا تغییر داده انجام نمی‌دهد.

**خطاها و شرایط مرزی:**
- متد فرض می‌کند `metrics` ویژگی‌های مورد استفاده را دارد و `evaluation_times` شامل زوج‌های قابل مرتب‌سازی است.
- فقط اگر `result` دیکشنری باشد، وضعیت‌ها از آن استخراج می‌شوند؛ نتیجه None در مسیر خطا باعث استفاده از شمارنده‌های پیش‌فرض می‌شود.
- در عملیات `fleet`، اگر `counts` یا `status_distribution` غایب یا falsy باشند، دیکشنری خالی استفاده می‌شود.
- خطای احتمالی در خود متد Log در بلوک `finally` می‌تواند بر خطای اصلی یا نتیجه متد اثر بگذارد؛ در پیاده‌سازی فعلی محافظی برای بلعیدن خطای Logging وجود ندارد.

**نحوه استفاده:** این متد ابزار داخلی کلاس است و به‌صورت خودکار از بلوک‌های `finally` فراخوانی می‌شود. فراخوانی دستی آن فقط زمانی معنا دارد که تمام ورودی‌های اندازه‌گیری آماده باشند.

**آزمون‌ها:** در `tests/unit/test_fleet_service.py` آزمون مستقلی برای محتوای Log، مرتب‌سازی پنج ارزیابی کندتر یا رفتار شکست Logger مشاهده نمی‌شود. آزمون‌های سرویس اجرای مسیرهایی را که در پایان به این متد می‌رسند پوشش می‌دهند، اما صحت متن Log را اثبات نمی‌کنند.

**نکات نگهداری و توسعه:**
- نام فیلدهای Log ممکن است در داشبورد یا جست‌وجوی لاگ عملیاتی مصرف شود؛ تغییر آن‌ها باید با ابزارهای پایش Log هماهنگ شود.
- واحد زمان همه فیلدهای مدت، میلی‌ثانیه است.
- `evaluation_times` زمان کل `_build_vehicle` را ثبت می‌کند؛ این زمان شامل ارزیابی سلامت و Presenter است، نه فقط زمان API.
- مقدار `api_time_ms` مجموع مدت درخواست‌های API ثبت‌شده است و الزاماً با زمان کل عملیات برابر نیست؛ زمان‌های غیر API نیز در زمان کل وجود دارند.

### 6.4. `FleetService.get_vehicle(vehicle_id)`

**هدف و مسئولیت:** دریافت اطلاعات یک خودرو بر اساس شناسه فنی، ارزیابی سلامت آن و بازگرداندن رکورد استاندارد خودرو. اگر Host پیدا نشود، `None` برمی‌گرداند.

**محل و شرایط فراخوانی:** از `get_vehicle_payload` در `interfaces/http/routes/fleet.py` فراخوانی می‌شود و Route نتیجه را برای پاسخ `/api/vehicle?id=...` مصرف می‌کند. متد می‌تواند مستقل از HTTP نیز از طریق سرویس فراخوانی شود.

**ورودی‌ها و پارامترها:**
- `vehicle_id`: مقدار قابل تبدیل به رشته؛ پس از تبدیل و حذف فاصله ابتدا و انتها، باید فقط شامل رقم باشد.
- مقدار خالی، شناسه منفی، شناسه دارای حروف یا شناسه با جداکننده پذیرفته نمی‌شود.
- متد صرفاً عددی بودن را بررسی می‌کند؛ مثبت بودن عدد را جداگانه کنترل نمی‌کند، بنابراین رشته‌ای مانند `"0"` از این بررسی عبور می‌کند.

**وابستگی‌ها و منابع:**
- `self.host_repository.get_by_name(vehicle_id)` برای جست‌وجوی Host؛
- `self._build_vehicle(host)` برای ساخت رکورد؛
- `collect_api_metrics()` برای جمع‌آوری آمار API؛
- `perf_counter` و `_log_diagnostics` برای اندازه‌گیری و ثبت Log.

Repository در پیاده‌سازی واقعی از `host.get` در Zabbix استفاده می‌کند و در صورت نبود Host، `None` برمی‌گرداند. این سرویس مستقیماً API را صدا نمی‌زند.

**جریان اجرای واقعی:**
1. شناسه به رشته تبدیل و با `strip` پاک‌سازی می‌شود.
2. اگر `isdigit()` برقرار نباشد، پیش از ورود به محدوده metrics، `ValueError("Invalid vehicle ID.")` ایجاد می‌شود.
3. زمان شروع و متغیرهای اندازه‌گیری مقداردهی می‌شوند.
4. با ورود به `collect_api_metrics` محدوده آمار مستقل درخواست فعال می‌شود.
5. زمان شروع جست‌وجوی Host ثبت و `get_by_name` اجرا می‌شود.
6. مدت lookup بر حسب میلی‌ثانیه محاسبه می‌شود.
7. اگر Host وجود داشته باشد، `_build_vehicle` اجرا و مدت آن در `evaluation_times` ثبت می‌شود.
8. اگر Host وجود نداشته باشد، نتیجه همان None باقی می‌ماند.
9. نتیجه بازگردانده می‌شود؛ بلوک `finally` پیش از خروج، `_log_diagnostics("vehicle", ...)` را اجرا می‌کند.
10. در صورت هر Exception داخل بلوک try، مقدار `metrics.failed` برابر True می‌شود و Exception دوباره منتشر می‌شود.

**خروجی و نتیجه:**
- Host موجود: دیکشنری رکورد خودرو مطابق بخش 4.2.
- Host ناموجود: `None`.
- شناسه نامعتبر: `ValueError`.
- خطای Repository، HealthService یا Presenter: Exception اصلی منتشر می‌شود، مگر خطایی در ثبت diagnostics رخ دهد.

**آثار جانبی:**
- درخواست خواندنی Zabbix برای یافتن Host و احتمالاً درخواست‌های ارزیابی سلامت.
- ثبت WARNING در صورت unknown بودن سلامت خام.
- ثبت INFO از نوع `fleet_diagnostics` در پایان مسیر داخل محدوده try.
- تغییر داده Zabbix یا عضویت Host انجام نمی‌شود.

**خطاها و شرایط مرزی:**
- اعتبارسنجی شناسه پیش از شروع metrics انجام می‌شود؛ در نتیجه شناسه نامعتبر Log مربوط به diagnostics تولید نمی‌کند.
- اگر Repository برای Host ناموجود None بدهد، خطا نیست و خروجی None است.
- اگر Repository نتیجه مبهم یا پاسخ نامعتبر دریافت کند، خطای Repository منتشر می‌شود.
- اگر Host فاقد کلیدهای لازم باشد یا ارزیابی سلامت شکست بخورد، خطا منتشر می‌شود و `metrics.failed` تنظیم می‌شود.
- اگر خطایی هنگام اجرای `_log_diagnostics` در finally رخ دهد، ممکن است نتیجه None یا Exception اصلی تحت تأثیر قرار گیرد.

**نحوه استفاده:**
```python
vehicle = fleet_service.get_vehicle("1050")
if vehicle is None:
    # Hostی با نام فنی موردنظر پیدا نشد.
    ...
```

در مسیر HTTP، `get_vehicle_payload` نبود سرویس را با `LookupError` و پاسخ غیر دیکشنری را با `TypeError` مدیریت می‌کند؛ Handler برای نتیجه None پاسخ 404 خودرو ناموجود می‌دهد.

**آزمون‌ها:**
- `test_get_vehicle_returns_vehicle_details`: ساختار رکورد، شناسه‌ها، فعال بودن Host، وضعیت سلامت، جداسازی equipment و نسخه Schema.
- `test_get_vehicle_returns_none_when_host_is_missing`: نتیجه None در نبود Host.
- `test_get_vehicle_rejects_non_numeric_id`: رد شناسه غیرعددی.
این تست‌ها در `tests/unit/test_fleet_service.py` قرار دارند. آزمون مستقل برای شناسه دارای فاصله، رشته خالی، صفر، خطای Repository و خطای HealthService در فایل بررسی‌شده مشاهده نمی‌شود.

**نکات نگهداری و توسعه:**
- شناسه ورودی، نام فنی Host است نه Host ID داخلی Zabbix؛ متد پس از جست‌وجو Host ID را برای HealthService استفاده می‌کند.
- اگر قرارداد شناسه تغییر کند، Route، Repository و تست‌ها باید هماهنگ شوند.
- معنای None برای Host ناموجود بخشی از قرارداد مصرف‌کننده HTTP است.
- ثبت زمان lookup و ارزیابی جداگانه برای تحلیل عملکرد مسیر جزئیات اهمیت دارد.

### 6.5. `FleetService.get_fleet()`

**هدف و مسئولیت:** دریافت تمام خودروهای فعال از Repository، ساخت رکورد استاندارد برای هر خودرو و بازگرداندن نمای کلی شامل شمارنده‌ها، زمان تولید و فهرست خودروها.

**محل و شرایط فراخوانی:** از `get_fleet_payload` در `interfaces/http/routes/fleet.py` فراخوانی می‌شود و Handler آن را برای پاسخ `GET /api/fleet` مصرف می‌کند. همچنین همان نمونه FleetService به سرویس اعلان و مدیریت خودرو تزریق می‌شود؛ وجود تزریق به‌تنهایی به معنای فراخوانی این متد از همه آن اجزا نیست.

**ورودی‌ها و پارامترها:** پارامتر صریح ندارد. داده موردنیاز از `self.host_repository` و زمان از `self.clock` تأمین می‌شود.

**وابستگی‌ها و منابع:**
- `get_active_vehicle_hosts` از HostRepository؛
- `_build_vehicle` برای هر Host؛
- `build_fleet_overview` برای تجمیع خروجی؛
- `collect_api_metrics` و `_log_diagnostics` برای آمار و Log؛
- `self.clock()` برای زمان تولید.

در مسیر واقعی، Repository به Host Group تنظیم‌شده در Zabbix مراجعه می‌کند و فقط Hostهای فعال با نام فنی عددی را برمی‌گرداند.

**جریان اجرای واقعی:**
1. زمان شروع عملیات و ساختارهای اندازه‌گیری مقداردهی می‌شوند.
2. محدوده جمع‌آوری metrics فعال می‌شود.
3. زمان شروع lookup ثبت و `get_active_vehicle_hosts` فراخوانی می‌شود.
4. مدت lookup ثبت می‌شود.
5. فهرست خالی `vehicles` ساخته می‌شود.
6. Hostها به ترتیب تحویلی Repository پیمایش می‌شوند.
7. برای هر Host، زمان شروع ارزیابی ثبت می‌شود.
8. `_build_vehicle(host)` اجرا می‌شود.
9. شناسه نمایشی ارزیابی از `host` و در صورت نبود آن از `hostid` گرفته می‌شود؛ زمان اجرای ساخت رکورد در `evaluation_times` ذخیره می‌شود.
10. رکورد ساخته‌شده به فهرست `vehicles` افزوده می‌شود.
11. پس از تکمیل حلقه، `build_fleet_overview(vehicles, self.clock())` اجرا می‌شود.
12. نتیجه ذخیره و بازگردانده می‌شود.
13. در بلوک finally، diagnostics حتی در مسیر Exception اجرا می‌شود.

**خروجی و نتیجه:** دیکشنری خروجی `build_fleet_overview` شامل `generated_at`، `counts` و `vehicles`. ساختار شمارنده‌ها و معنای دقیق آن‌ها در مستند `application/fleet/overview.py.md` تشریح شده است.

اگر هیچ Host فعالی وجود نداشته باشد، حلقه اجرا نمی‌شود و نمای کلی خالی با شمارنده کل صفر و فهرست خالی ساخته می‌شود؛ زمان تولید همچنان از clock گرفته می‌شود.

**آثار جانبی:**
- درخواست خواندنی Zabbix برای دریافت Hostها و ارزیابی سلامت هر خودرو.
- Log سطح WARNING برای هر خودرو با وضعیت خام unknown.
- Log سطح INFO از نوع `fleet_diagnostics` در پایان.
- ایجاد یا تغییر Host، گروه، Item، Trigger یا داده پایدار انجام نمی‌شود.
- ارزیابی‌ها به‌صورت ترتیبی در حلقه اجرا می‌شوند؛ در این متد موازی‌سازی یا Thread جدید ایجاد نمی‌شود.

**خطاها و شرایط مرزی:**
- خطای دریافت Hostها، ساخت رکورد هر خودرو، تبدیل داده Presenter یا ساخت Overview به بیرون منتشر می‌شود.
- با رخ دادن خطا در میانه حلقه، ادامه خودروهای بعدی انجام نمی‌شود؛ خروجی جزئی به‌عنوان نتیجه موفق بازگردانده نمی‌شود.
- در مسیر Exception، `metrics.failed` برابر True می‌شود و diagnostics با نتیجه فعلی (معمولاً None) اجرا می‌شود.
- اگر clock خروجی نامعتبر بدهد، خطای تبدیل زمان ممکن است در `build_fleet_overview` رخ دهد.
- هر Host برگشتی از Repository باید کلیدهای لازم برای `_build_vehicle` را داشته باشد.
- زمان کل عملیات با زمان APIها متفاوت است؛ زمان ساخت Presenter و پردازش محلی نیز در زمان کل وجود دارد.

**نحوه استفاده:**
```python
overview = fleet_service.get_fleet()
vehicles = overview["vehicles"]
counts = overview["counts"]
```

برای مصرف HTTP، Route از `get_fleet_payload` استفاده می‌کند که وجود سرویس و دیکشنری بودن نتیجه را بررسی می‌کند.

**آزمون‌ها:**
- `test_builds_vehicle_records_from_hosts_and_health`: ارزیابی هر Host با Host ID، زمان تولید، شمارنده‌ها، شناسه خودرو، فعال بودن و شمارنده‌های تشخیصی.
- `test_empty_fleet`: نمای کلی با ناوگان خالی.
آزمون‌ها در `tests/unit/test_fleet_service.py` قرار دارند. سناریوی خطای Host در میانه حلقه، خطای clock، خطای Repository و شکست HealthService در فایل بررسی‌شده به‌صورت تست مستقل مشاهده نمی‌شود.

**نکات نگهداری و توسعه:**
- فیلتر فعال بودن و عضویت در ناوگان در Repository انجام می‌شود؛ تغییر این تعریف باید در `HostRepository.get_active_vehicle_hosts` بررسی شود.
- اجرای ترتیبی باعث می‌شود زمان کل با تعداد خودروها و مدت ارزیابی هر خودرو رشد کند؛ هر تغییر به اجرای موازی نیازمند بررسی ایمنی وابستگی‌ها، ContextVar metrics و ترتیب خروجی است.
- نام فیلدهای خروجی خودرو و شمارنده‌ها قرارداد API هستند؛ تغییر آن‌ها باید با Overview، Route و Frontend هماهنگ شود.
- منبع زمان از `clock` تزریق‌شده است؛ تغییر معنای timestamp باید با مصرف‌کنندگان API بررسی شود.
- این متد همه Hostهای عضو گروه را دریافت نمی‌کند؛ فقط خروجی فیلترشده فعال Repository را استفاده می‌کند.

## 7. ثبت آمار و تفسیر Logهای عملکردی

هر دو متد عمومی در محدوده `collect_api_metrics()` اجرا می‌شوند. در `infrastructure/zabbix/request_metrics.py` این context manager یک نمونه `ZabbixRequestMetrics` می‌سازد، آن را در `ContextVar` قرار می‌دهد و در پایان مقدار قبلی Context را بازمی‌گرداند.

درخواست‌های API که با `track_api_call` پوشش داده شده‌اند، تعداد و زمان هر متد را به metrics فعال اضافه می‌کنند. اگر درخواست خارج از محدوده فعال metrics باشد، Decorator تابع اصلی را بدون ثبت آمار اجرا می‌کند.

نمونه قالب Log تولیدشده:

```text
fleet_diagnostics operation=<vehicle|fleet> total_ms=... host_lookup_ms=... api_calls=... api_ms=... api_methods=... vehicle_count=... vehicles_evaluated=... vehicle_statuses=... slowest_vehicles=... failed=...
```

تفسیر فیلدها:

| فیلد | معنا |
|---|---|
| `operation` | نوع درخواست |
| `total_ms` | زمان کل از ابتدای متد تا مرحله ثبت diagnostics |
| `host_lookup_ms` | مدت جست‌وجو یا دریافت Hostها |
| `api_calls` | تعداد درخواست‌های API ثبت‌شده |
| `api_ms` | مجموع زمان APIها |
| `api_methods` | تعداد درخواست به تفکیک نام متد Zabbix |
| `vehicle_count` | تعداد خودرو در نتیجه یا تعداد ارزیابی‌شده در صورت نبود نتیجه قابل استخراج |
| `vehicles_evaluated` | تعداد خودروهایی که ساخت رکورد آن‌ها تکمیل و زمانشان ثبت شده است |
| `vehicle_statuses` | توزیع وضعیت خروجی |
| `slowest_vehicles` | حداکثر پنج ارزیابی با بیشترین زمان |
| `failed` | آیا Exception در بلوک اصلی متد رخ داده است |

نکته: `failed` خطای رخ‌داده در بلوک اصلی را ثبت می‌کند؛ خطای احتمالی خود diagnostics جداگانه مدیریت نشده است. همچنین خطای اعتبارسنجی شناسه در `get_vehicle` پیش از ورود به محدوده metrics رخ می‌دهد و Log تشخیصی تولید نمی‌کند.

## 8. مسیرهای HTTP و رفتار پاسخ

Routeهای مرتبط در `interfaces/http/routes/fleet.py` قرار دارند:

- `get_fleet_payload(fleet_service)`: اگر سرویس None باشد `LookupError` و اگر نتیجه دیکشنری نباشد `TypeError` ایجاد می‌کند؛ در غیر این صورت نتیجه را بدون تغییر بازمی‌گرداند.
- `get_vehicle_payload(fleet_service, vehicle_id)`: نبود سرویس را با `LookupError` و نتیجه غیر None و غیر دیکشنری را با `TypeError` رد می‌کند؛ None را برای مدیریت 404 حفظ می‌کند.

Handler در `interfaces/http/routes/notifications.py` درخواست‌های GET را پردازش می‌کند. برای ناوگان، پاسخ موفق 200 است و خطای سرویس به پاسخ 500 داخلی تبدیل می‌شود. برای جزئیات خودرو، شناسه نامعتبر 400، سرویس تنظیم‌نشده 404 و Host ناموجود 404 با علت `vehicle_not_found` خواهد داشت. جزئیات کامل سیاست HTTP و هویت درخواست در مستند Handler مربوط قرار می‌گیرد؛ این فایل فقط قرارداد سرویس را تعریف می‌کند.

## 9. رفتار پیاده‌سازی‌شده، قرارداد و پیشنهادهای بررسی

### رفتار پیاده‌سازی‌شده
- دو عملیات خواندنی `get_vehicle` و `get_fleet`.
- دریافت Host از Repository و ارزیابی سلامت از HealthService.
- تبدیل سلامت و تجهیزات از طریق Presenter.
- ساخت نمای کلی ناوگان با تابع مستقل Overview.
- ثبت هشدار برای سلامت خام unknown.
- اندازه‌گیری زمان عملیات و ثبت آمار API در Log.
- اجرای ترتیبی ارزیابی خودروها در مسیر ناوگان.

### قرارداد قابل مشاهده
- شناسه فنی خودرو در `get_vehicle` باید رشته‌ای عددی پس از strip باشد.
- Host ناموجود در مسیر جزئیات با None نمایش داده می‌شود.
- رکورد خودرو دارای `schema_version`، شناسه‌ها، نام، وضعیت فعال بودن، health، شمارنده‌های تشخیصی و equipment است.
- نمای کلی از Hostهای فعال و عددی گروه ناوگان ساخته می‌شود.

### موارد قابل بررسی، نه قابلیت موجود
- افزودن تست برای خطاهای Repository، HealthService، Presenter و clock.
- افزودن تست مستقیم برای محتوای diagnostics و رفتار logger ناموفق.
- تعیین و مستندسازی صریح رفتار شناسه صفر در صورت نامعتبر بودن آن در قرارداد دامنه؛ کد فعلی فقط `isdigit` را بررسی می‌کند.
- بررسی نیاز به ادامه ارزیابی سایر خودروها در صورت خطای یک خودرو؛ رفتار فعلی توقف کل عملیات است.

این موارد پیشنهاد یا نکته بررسی هستند و به‌عنوان رفتار پیاده‌سازی‌شده معرفی نمی‌شوند.

## 10. عیب‌یابی

| نشانه | محل بررسی | علت محتمل |
|---|---|---|
| نمای کلی خالی است | `HostRepository.get_active_vehicle_hosts` و تنظیم `zabbix.host_group` | گروه تنظیم‌شده خالی/اشتباه است یا Host فعال عددی در آن وجود ندارد |
| خودرو در نمای کلی نیست | گروه Host و فیلد `status` در Zabbix | Repository فقط Host فعال با نام فنی عددی را می‌پذیرد |
| جزئیات خودرو None است | `HostRepository.get_by_name` | Host با نام فنی داده‌شده پیدا نشده است |
| خطای شناسه خودرو | ورودی `get_vehicle` و پارامتر HTTP | مقدار پس از strip فقط عددی نیست |
| وضعیت خودرو unknown است | خروجی `HealthService.evaluate_vehicle` و Log با پیشوند `fleet_unknown` | ارزیاب سلامت دلیل نامشخص بودن را در `unknowns` قرار داده است |
| خطای ساخت رکورد | Host خام، خروجی HealthService و Presenter | فیلد الزامی یا نوع داده با قرارداد سازگار نیست |
| پاسخ API کند است | `fleet_diagnostics` | زمان lookup، زمان ارزیابی، تعداد APIها و پنج خودرو کندتر را مقایسه کنید |
| `api_ms` کمتر از `total_ms` است | فیلدهای diagnostics | زمان کل شامل پردازش محلی و زمان‌های غیر API نیز هست |
| تعداد خودروهای ارزیابی‌شده کمتر از کل است | `vehicles_evaluated` و `failed` | احتمال توقف حلقه به علت خطا در یکی از خودروها |
| Log تشخیصی برای شناسه نامعتبر وجود ندارد | ابتدای `get_vehicle` | اعتبارسنجی پیش از ورود به محدوده metrics انجام می‌شود |

## 11. نکات نگهداری و توسعه

1. این سرویس باید نقش هماهنگ‌کننده Application را حفظ کند؛ منطق ارزیابی سلامت به `HealthService` و تبدیل قرارداد به Presenter تعلق دارد.
2. تغییر فیلتر خودروهای فعال باید در Repository انجام شود، نه با فیلتر موازی و تکراری در این سرویس.
3. تغییر ساختار رکورد خودرو باید با Presenter، Overview، Route و مصرف‌کنندگان Frontend هماهنگ شود.
4. تغییر نام یا قالب Logهای diagnostics ممکن است روی پایش عملیاتی اثر بگذارد.
5. تغییر روش جمع‌آوری metrics باید با `ContextVar` و Decoratorهای `track_api_call` سازگار باشد.
6. اگر ارزیابی موازی در آینده مطرح شد، باید اثر آن بر ترتیب فهرست، ایمنی Repository و HealthService، محدوده ContextVar و اندازه‌گیری زمان جداگانه بررسی شود؛ کد فعلی موازی نیست.
7. این فایل سرویس اجرایی مستقل یا دستور راه‌اندازی جداگانه ندارد؛ در برنامه HTTP از طریق `build_http_services` ساخته و تزریق می‌شود.
8. این سرویس عملیات تغییر عضویت یا ایجاد/حذف Host انجام نمی‌دهد؛ چنین عملیات‌هایی در `VehicleManagementService` و Repository مربوط پیاده‌سازی شده‌اند.

## 12. دامنه و محدودیت مستند

این مستند بر اساس سورس فعلی `application/fleet/service.py`، سازنده وابستگی‌ها در `app/core/container.py`، Repository واقعی Host، Presenter، Overview، آمار درخواست‌های Zabbix، Routeهای Fleet، Handler HTTP و آزمون `tests/unit/test_fleet_service.py` تهیه شده است.

رفتار داخلی کامل HealthService و ارزیاب‌های سلامت، ZabbixClient، احراز هویت HTTP و منطق Frontend در این مستند بازنویسی نشده است؛ برای آن‌ها باید به مستندات مستقل همان اجزا مراجعه شود. اجرای تست یا تغییر سورس در فرایند تهیه این مستند انجام نشده است.
