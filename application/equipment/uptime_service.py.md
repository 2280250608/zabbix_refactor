# مستند فنی RouterUptimeService

## 1. شناسنامه

| مشخصه | مقدار |
|---|---|
| مسیر سورس | `application/equipment/uptime_service.py` |
| مسیر مستند | `application/equipment/uptime_service.py.md` |
| نوع فایل | Python Module |
| لایه معماری | Application |
| کلاس اصلی | `RouterUptimeService` |
| مسئولیت | دریافت و ارائه اطلاعات Uptime روتر |
| وابستگی اصلی | `HealthRepository` و تابع Domain |
| تست مستقیم | `tests/unit/test_uptime_service.py` |
| وضعیت اتصال عملیاتی | محل فراخوانی مستقیم در مخزن شناسایی نشده است |

## 2. هدف و دلیل وجود فایل

این فایل سرویس کاربردی دریافت اطلاعات Uptime روتر است. سرویس داده‌های Item مربوط به یک Host را از Repository می‌گیرد و محاسبه و انتخاب نمونه معتبر را به تابع مستقل Domain واگذار می‌کند.

مسئولیت‌های اصلی:

- دریافت Itemهای فعال Host از `HealthRepository`.
- واگذاری محاسبه به `get_router_uptime_info`.
- انتقال زمان مرجع محاسبه در صورت تزریق `clock`.
- انتقال محدودیت تازگی نمونه با `max_age_seconds`.
- بازگرداندن نتیجه محاسبه‌شده به مصرف‌کننده.

### 2.1. خارج از محدوده مسئولیت

این سرویس:

- مستقیماً Zabbix API را فراخوانی نمی‌کند؛ ارتباط از طریق Repository انجام می‌شود.
- الگوریتم انتخاب Item معتبر یا محاسبه Uptime را پیاده‌سازی نمی‌کند.
- وضعیت یا تاریخچه‌ای ذخیره نمی‌کند.
- هشدار یا Notification ارسال نمی‌کند.
- Worker، زمان‌بندی یا سرویس HTTP ایجاد نمی‌کند.
- سیاست سلامت روتر را تعیین نمی‌کند.

## 3. جایگاه در معماری

`RouterUptimeService` در لایه Application قرار دارد و میان دریافت داده در Infrastructure و محاسبات Domain هماهنگی ایجاد می‌کند.

| لایه | جزء | مسئولیت |
|---|---|---|
| Application | `RouterUptimeService` | هماهنگی دریافت Item و محاسبه |
| Infrastructure | `HealthRepository` | دریافت Itemهای فعال Host از Zabbix |
| Infrastructure | `ZabbixClient` | اجرای درخواست API از طریق Repository |
| Domain | `get_router_uptime_info` | انتخاب نمونه و محاسبه اطلاعات Uptime |

### 3.1. نمودار وابستگی

```mermaid
flowchart TD
    A[Consumer] --> B[RouterUptimeService]
    B --> C[HealthRepository]
    C --> D[ZabbixClient]
    B --> E[get_router_uptime_info]
    E --> F[Uptime Result]
    F --> A
```

این نمودار قرارداد وابستگی کلاس را نشان می‌دهد، نه اثبات وجود یک مصرف‌کننده عملیاتی مشخص.

### 3.2. محل ساخت و فراخوانی

- سازنده کلاس در صورت دریافت‌نشدن Repository، یک `HealthRepository` می‌سازد.
- جست‌وجوی مخزن برای `RouterUptimeService` و `get_uptime` محل فراخوانی دیگری نشان نداد.
- این کلاس در `app/core/container.py` در فهرست سرویس‌های ساخته‌شده ثبت نشده است.
- بنابراین در وضعیت بررسی‌شده، وجود کلاس و تست مستقیم آن تأیید شده، اما اتصال آن به جریان اجرایی اصلی تأیید نشده است.

## 4. وابستگی‌ها و قراردادها

| وابستگی | مسیر | نوع | کاربرد |
|---|---|---|---|
| `HealthRepository` | `infrastructure/zabbix/repositories/health_repository.py` | مستقیم؛ پیش‌فرض قابل ساخت | دریافت Itemهای Host |
| `get_router_uptime_info` | `domain/equipment/uptime.py` | مستقیم | محاسبه خروجی Uptime |
| `ZabbixClient` | `infrastructure/zabbix/client.py` | غیرمستقیم از طریق Repository | ارتباط API با Zabbix |

### 4.1. قرارداد Repository

متد مورد استفاده سرویس:

`get_host_items(host_id)`

این متد Itemهای فعال Host را از Zabbix دریافت می‌کند. خروجی مورد انتظار، مجموعه‌ای از رکوردهای Item است که فیلدهای مورد استفاده محاسبه‌گر Domain را دارند؛ از جمله:

- `itemid`
- `key_`
- `lastclock`
- `lastvalue`

Repository مقدار `host_id` را به رشته تبدیل می‌کند و درخواست `item.get` را با فیلتر `status: 0` انجام می‌دهد.

### 4.2. قرارداد محاسبه‌گر Domain

تابع `get_router_uptime_info(items, now=None, max_age_seconds=180)` در `domain/equipment/uptime.py` مسئول انتخاب نمونه معتبر و محاسبه مقادیر خروجی است.

دو کلید Uptime شناخته‌شده در آن عبارت‌اند از:

- `system.hw.uptime[hrSystemUptime.0]`
- `system.net.uptime[sysUpTime.0]`

در صورت برابر بودن زمان نمونه، کلید اول اولویت بالاتری دارد. نمونه فاقد زمان معتبر، مقدار غیرمتناهی یا مقدار منفی Uptime کنار گذاشته می‌شود.

## 5. اجزای داخلی فایل

فایل شامل دو Import و یک کلاس است:

| جزء | توضیح |
|---|---|
| `get_router_uptime_info` | تابع محاسباتی Domain |
| `HealthRepository` | Repository دریافت Itemهای Host |
| `RouterUptimeService` | هماهنگ‌کننده عملیات دریافت و محاسبه |

ثابت، متغیر سطح ماژول، تابع مستقل، Decorator یا ساختار داده دیگری در این فایل تعریف نشده است.

## 6. شرح یکپارچه اجزای اجرایی

### 6.1. `RouterUptimeService.__init__(repository=None, clock=None, max_age_seconds=180)`

**هدف و مسئولیت**

ساخت نمونه سرویس و آماده‌سازی وابستگی‌ها و پارامترهای محاسبه.

**محل و شرایط فراخوانی**

هنگام ایجاد نمونه `RouterUptimeService` توسط مصرف‌کننده یا تست فراخوانی می‌شود. در سورس بررسی‌شده، مصرف‌کننده دیگری در مخزن پیدا نشده است.

**ورودی‌ها**

| پارامتر | مقدار پیش‌فرض | کاربرد |
|---|---|---|
| `repository` | `None` | Repository دریافت Itemهای Host؛ در صورت مقدار ندادن، `HealthRepository()` ساخته می‌شود |
| `clock` | `None` | زمان مرجع اختیاری برای محاسبه؛ به محاسبه‌گر Domain منتقل می‌شود |
| `max_age_seconds` | `180` | حداکثر سن مجاز نمونه بر حسب ثانیه |

**وابستگی‌ها و جریان اجرا**

1. اگر `repository` مقدار ارزیابی‌شونده به‌عنوان False داشته باشد، `HealthRepository()` ساخته می‌شود.
2. مقدار `clock` بدون تبدیل در ویژگی نمونه ذخیره می‌شود.
3. مقدار `max_age_seconds` بدون اعتبارسنجی محلی در ویژگی نمونه ذخیره می‌شود.

**خروجی**

مقدار بازگشتی مستقلی ندارد؛ ویژگی‌های `repository`، `clock` و `max_age_seconds` روی نمونه تنظیم می‌شوند.

**آثار جانبی**

در صورت نبود Repository، ساخت `HealthRepository` انجام می‌شود. خود سازنده درخواست دریافت Item یا محاسبه Uptime انجام نمی‌دهد. ساخت Repository ممکن است مطابق پیاده‌سازی آن، Client پیش‌فرض Zabbix را ایجاد کند.

**خطاها و شرایط مرزی**

- اعتبارسنجی نوع یا بازه `max_age_seconds` در این سازنده انجام نمی‌شود.
- مقدار `clock` در این لایه اعتبارسنجی نمی‌شود؛ تبدیل آن در محاسبه‌گر Domain صورت می‌گیرد.
- استفاده از `repository or HealthRepository()` به این معناست که Repositoryهای False-y نیز با Repository پیش‌فرض جایگزین می‌شوند.

**نحوه استفاده**

```python
service = RouterUptimeService(
    repository=health_repository,
    clock=1020,
    max_age_seconds=180,
)
```

**آزمون‌ها**

آزمون‌ها از Repository جعلی استفاده می‌کنند و ساخت سرویس با وابستگی تزریق‌شده را در سناریوهای دریافت داده بررسی می‌کنند.

**نکات نگهداری و توسعه**

تغییر نام یا معنای پارامترها باید با محل ساخت نمونه‌ها و تست‌ها تطبیق داده شود. اگر اعتبارسنجی پارامترها افزوده شد، رفتار و قرارداد محاسبه‌گر Domain نیز باید بررسی شود.

### 6.2. `RouterUptimeService.get_uptime(host_id)`

**هدف و مسئولیت**

دریافت Itemهای Host و واگذاری محاسبه اطلاعات Uptime به تابع Domain.

**محل و شرایط فراخوانی**

متد عمومی سرویس است. محل فراخوانی آن در جست‌وجوی مخزن شناسایی نشد؛ تست واحد مستقیماً آن را فراخوانی می‌کند.

**ورودی‌ها**

| پارامتر | کاربرد |
|---|---|
| `host_id` | شناسه Host در Zabbix؛ بدون اعتبارسنجی محلی به Repository داده می‌شود |

**وابستگی‌ها**

- `self.repository.get_host_items(host_id)`
- `get_router_uptime_info(items, now=self.clock, max_age_seconds=self.max_age_seconds)`

**جریان اجرای واقعی**

1. متد `get_host_items` را روی Repository فراخوانی می‌کند.
2. شناسه Host را بدون تبدیل یا تغییر به Repository می‌دهد.
3. مجموعه Itemهای برگشتی را دریافت می‌کند.
4. همان مجموعه را به تابع Domain تحویل می‌دهد.
5. مقدار `clock` نمونه را با پارامتر `now` و مقدار `max_age_seconds` را به محاسبه‌گر منتقل می‌کند.
6. نتیجه محاسبه‌گر را بدون تغییر بازمی‌گرداند.

**خروجی**

دیکشنری نتیجه محاسبه‌گر Domain با فیلدهای زیر:

| فیلد | معنا |
|---|---|
| `uptime_seconds` | Uptime محاسبه‌شده بر حسب ثانیه؛ برای نمونه نامعتبر یا کهنه `None` |
| `last_boot_timestamp` | زمان Unix تقریبی آخرین Boot؛ ممکن است `None` باشد |
| `last_update` | زمان نمونه Zabbix |
| `age_seconds` | سن نمونه بر حسب ثانیه |
| `fresh` | معتبر بودن تازگی نمونه |
| `itemid` | شناسه Item انتخاب‌شده؛ در نبود نمونه معتبر `None` |

اگر هیچ Item معتبر یافت نشود، محاسبه‌گر خروجی نامعتبر/ناشناخته با مقادیر تهی و `fresh=False` برمی‌گرداند.

**آثار جانبی**

- خواندن Itemهای Host از Zabbix از طریق Repository.
- هیچ نوشتن داده، تغییر وضعیت، ثبت Audit یا ارسال Notification در این متد انجام نمی‌شود.

**خطاها و شرایط مرزی**

- خطاهای ارتباطی یا API که Repository مدیریت نکند، از این متد عبور می‌کنند.
- اگر Repository داده خالی برگرداند، محاسبه‌گر نتیجه ناشناخته برمی‌گرداند.
- خطاهای ناشی از داده‌های نامعتبر Item در محاسبه‌گر برای هر Item قابل چشم‌پوشی هستند؛ جزئیات آن در مستند Domain آمده است.
- این متد برای `host_id` اعتبارسنجی مستقلی انجام نمی‌دهد.

**نحوه استفاده**

```python
result = service.get_uptime("1050")
if result["fresh"]:
    uptime_seconds = result["uptime_seconds"]
```

**آزمون‌ها**

در `tests/unit/test_uptime_service.py` موارد زیر بررسی شده‌اند:

- انتقال شناسه Host به Repository و استفاده از داده برگشتی.
- بازگرداندن نتیجه محاسبه شامل Uptime، زمان Boot و شناسه Item.
- رفتار نبود Item Uptime.
- رعایت محدودیت سفارشی تازگی نمونه.

**نکات نگهداری و توسعه**

تغییر شکل خروجی تابع Domain بر قرارداد خروجی این متد اثر مستقیم دارد. هنگام تغییر باید تست سرویس و مصرف‌کنندگان احتمالی بازبینی شوند.

## 7. جریان کامل عملیات

```mermaid
sequenceDiagram
    participant Consumer
    participant Service as RouterUptimeService
    participant Repo as HealthRepository
    participant Zabbix as Zabbix API
    participant Domain as uptime domain

    Consumer->>Service: get_uptime(host_id)
    Service->>Repo: get_host_items(host_id)
    Repo->>Zabbix: item.get (active items)
    Zabbix-->>Repo: host items
    Repo-->>Service: items
    Service->>Domain: get_router_uptime_info(items, clock, max_age)
    Domain-->>Service: uptime result
    Service-->>Consumer: result
```

### 7.1. منطق تازگی نمونه

مبنای تشخیص تازگی در Domain است:

- سن نمونه برابر بیشینه صفر و اختلاف زمان فعلی/مرجع با `lastclock` است.
- نمونه زمانی تازه است که سن آن از `max_age_seconds` بیشتر نباشد.
- برای نمونه تازه، Uptime فعلی با افزودن سن نمونه به مقدار Uptime ثبت‌شده محاسبه می‌شود.
- برای نمونه کهنه، `uptime_seconds` مقدار `None` خواهد داشت و `fresh=False` است.

جزئیات الگوریتم انتخاب کلید و محاسبه Boot در `domain/equipment/uptime.py` قرار دارد و نباید در این سرویس تکرار یا بازنویسی شود.

## 8. ورودی، خروجی و قرارداد داده

### 8.1. ورودی Repository

Repository برای Host موردنظر Itemهای فعال را می‌خواند. فیلدهای خروجی درخواست Zabbix شامل `itemid`، `name`، `key_`، `lastvalue`، `lastclock`، `state` و `status` هستند.

### 8.2. خروجی سرویس

خروجی سرویس مستقیماً خروجی `get_router_uptime_info` است؛ این سرویس آن را فیلتر، تبدیل یا غنی‌سازی نمی‌کند.

### 8.3. معنای Unknown

نبود نمونه معتبر یا کهنه بودن نمونه به معنای در دسترس نبودن داده معتبر Uptime است؛ این وضعیت به‌تنهایی معادل قطع بودن روتر نیست.

## 9. آثار جانبی و منابع

| منبع یا اثر | رفتار |
|---|---|
| Zabbix API | خواندن Itemها از طریق Repository |
| فایل و Persistence | استفاده‌ای ندارد |
| Cache | استفاده‌ای ندارد |
| Audit و Log | در این فایل انجام نمی‌شود |
| Notification | ارسال نمی‌شود |
| Worker/Thread/Process | ایجاد نمی‌شود |

## 10. خطاها و عیب‌یابی

| وضعیت | رفتار قابل اتکا | محل بررسی |
|---|---|---|
| Host نامعتبر یا پیدا نشدن آن | رفتار خطا توسط Repository تعیین می‌شود | `HealthRepository.get_host_items` و Zabbix |
| خطای ارتباط/API | در صورت مدیریت‌نشدن در Repository به فراخواننده منتقل می‌شود | `ZabbixClient` و Repository |
| Item Uptime موجود نیست | نتیجه با `fresh=False` و مقادیر Uptime تهی | داده Itemهای Host |
| نمونه کهنه است | `fresh=False` و `uptime_seconds=None` | `lastclock` و `max_age_seconds` |
| داده Item نامعتبر است | محاسبه‌گر آن نمونه را نادیده می‌گیرد | `key_`، `lastclock` و `lastvalue` |
| خروجی غیرمنتظره | سرویس خروجی Domain را بدون تغییر منتقل می‌کند | تست و تابع Domain |

این سرویس لایه تبدیل خطا یا نگاشت استثنا به پاسخ HTTP ندارد.

## 11. تست‌ها و پوشش آزمون

فایل تست مستقیم:

`tests/unit/test_uptime_service.py`

کلاس تست:

`RouterUptimeServiceTests`

سناریوهای موجود:

| تست | هدف |
|---|---|
| `test_reads_items_from_shared_repository` | دریافت داده از Repository تزریق‌شده، انتقال Host ID و نتیجه محاسبه |
| `test_no_uptime_item_returns_unknown_sample` | خروجی ناشناخته در نبود Item |
| `test_custom_max_age_is_respected` | رد نمونه‌ای که از حد تازگی عبور کرده است |

تست‌ها از `FakeHealthRepository` استفاده می‌کنند؛ بنابراین درخواست واقعی به Zabbix ارسال نمی‌شود.

مواردی که در این فایل تست صریح ندارند:

- رفتار خطای Repository و انتقال استثنا.
- رفتار Repository پیش‌فرض در صورت تزریق‌نشدن.
- مقادیر مرزی و نامعتبر `clock` و `max_age_seconds`.
- ورودی نامعتبر `host_id`.

این موارد در صورت نیاز باید با تست مستقل پوشش داده شوند؛ نبود تست به معنی وجود یا نبود قطعی رفتار خاص نیست.

## 12. نحوه استفاده و ملاحظات عملیاتی

نمونه استفاده با Repository تزریق‌شده:

```python
repository = HealthRepository(client=zabbix_client)
service = RouterUptimeService(
    repository=repository,
    max_age_seconds=180,
)
result = service.get_uptime(host_id)

if result["fresh"]:
    print(result["uptime_seconds"])
else:
    # داده Uptime معتبر و تازه در دسترس نیست.
    pass
```

نکات:

- برای تست مستقل، Repository جعلی یا Mock تزریق شود.
- `clock` برای کنترل زمان در تست و محاسبه قابل پیش‌بینی است.
- مقدار `max_age_seconds` بر حسب ثانیه است.
- این فایل Entry Point اجرایی یا دستور CLI ندارد.
- سرویس مستقلاً Worker یا زمان‌بندی راه‌اندازی نمی‌کند.

## 13. امنیت، محدودیت‌ها و راهنمای تغییر

### 13.1. ملاحظات امنیتی

این سرویس ورودی `host_id` را در سطح Application اعتبارسنجی یا مجوزدهی نمی‌کند. کنترل دسترسی، در صورت نیاز، باید در لایه فراخواننده اعمال شود. اطلاعات محرمانه در این فایل تعریف نشده است.

### 13.2. قراردادهای حساس

- Repository باید متد `get_host_items` را ارائه کند.
- محاسبه‌گر Domain باید ساختار خروجی مستندشده را حفظ کند.
- زمان‌ها بر مبنای Unix timestamp و ثانیه هستند.
- `max_age_seconds` حد تازگی نمونه را تعیین می‌کند.
- این سرویس فقط خواندنی است.

### 13.3. هنگام تغییر چه چیزهایی بازبینی شوند؟

- تغییر ورودی یا خروجی Domain: تست سرویس و تمام مصرف‌کنندگان احتمالی.
- تغییر قرارداد Repository: پیاده‌سازی `HealthRepository` و Fakeهای تست.
- تغییر سیاست تازگی: تست‌های مرزی و رفتار مصرف‌کننده در برابر `fresh=False`.
- افزودن اتصال به Container یا Route: مستند جریان اجرایی و تست Integration مربوط.

## 14. تفکیک رفتار موجود، انتظار و پیشنهاد بهبود

### 14.1. رفتار پیاده‌سازی‌شده

- دریافت Itemهای Host از Repository.
- انتقال داده و پارامترهای زمان به محاسبه‌گر Domain.
- بازگرداندن مستقیم نتیجه محاسبه‌گر.
- امکان تزریق Repository، زمان مرجع و حداکثر سن نمونه.
- انجام عملیات خواندنی بدون Persistence یا Notification.

### 14.2. رفتار مورد انتظار از قرارداد فعلی

- مصرف‌کننده باید نتیجه `fresh` را پیش از استفاده از `uptime_seconds` بررسی کند.
- مقدار ناشناخته Uptime نباید به‌تنهایی به‌عنوان وضعیت قطع روتر تفسیر شود.
- منطق انتخاب و محاسبه نمونه باید در لایه Domain باقی بماند.

### 14.3. پیشنهادهای بهبود؛ پیاده‌سازی‌نشده

- اگر سرویس قرار است در جریان اصلی استفاده شود، محل ساخت و مصرف آن باید به‌صورت صریح در Container یا Entry Point مربوط ثبت و با تست Integration تأیید شود.
- می‌توان برای `host_id` و `max_age_seconds` اعتبارسنجی کاربردی افزود؛ این تغییر باید با قرارداد سایر سرویس‌ها هماهنگ باشد.
- در صورت نیاز عملیاتی، سناریوهای خطای Repository و ورودی‌های مرزی به تست‌ها اضافه شوند.

این موارد پیشنهاد هستند و در سورس فعلی به‌عنوان قابلیت موجود پیاده‌سازی نشده‌اند.

---

## پیوست: منابع بررسی‌شده

- `application/equipment/uptime_service.py`
- `domain/equipment/uptime.py`
- `infrastructure/zabbix/repositories/health_repository.py`
- `app/core/container.py`
- `tests/unit/test_uptime_service.py`
- `DOCUMENTATION_STANDARD.md`
