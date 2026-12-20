# مستند فنی RebootAlertService

## 1. شناسنامه

| مشخصه | مقدار |
|---|---|
| مسیر سورس | `application/alerts/reboot_service.py` |
| مسیر مستند | `application/alerts/reboot_service.py.md` |
| نوع فایل | Python Module |
| لایه معماری | Application |
| کلاس اصلی | `RebootAlertService` |
| مسئولیت | هماهنگی ارزیابی هشدارهای Reboot و Overnight برای خودروهای فعال |
| ورودی اصلی | نمونه Uptime روتر، Hostها، Triggerها و Problemهای فعال |
| خروجی اصلی | خلاصه خودروها، هشدارهای فعال، هشدارهای تازه شناسایی‌شده و Pendingها |
| تست مستقیم | `tests/unit/test_reboot_alert_service.py` |

## 2. هدف و محدوده مسئولیت

این سرویس هماهنگ‌کننده اجرای یک چرخه ارزیابی هشدارهای Reboot و Overnight ناوگان است. برای هر خودرو ابتدا Host فعال و Triggerهای هشدار آن را پیدا می‌کند، Problemهای فعال Zabbix را دریافت می‌کند، وضعیت قبلی محلی را می‌خواند و نمونه Uptime روتر را به سیاست Domain می‌دهد.

سپس، در صورت تازه بودن نمونه، رکورد وضعیت را به‌روزرسانی می‌کند و هشدارهای تازه را در `pending_alerts` نگه می‌دارد. این سرویس وضعیت Problem فعال را از Zabbix می‌گیرد؛ وجود یک هشدار در State محلی به‌تنهایی به معنی فعال بودن Problem نیست.

مسئولیت‌های اصلی:

- دریافت شناسه خودروهای فعال و بررسی Host متناظر.
- محدود کردن پردازش به Hostهای موجود و فعال در Zabbix.
- دریافت Triggerهای هشدار Reboot و Overnight.
- دریافت Problemهای فعال و نگاشت آن‌ها به Trigger.
- خواندن State قبلی هر خودرو.
- دریافت نمونه Uptime و واگذاری تصمیم تشخیص به `evaluate_reboot_alerts`.
- حفظ Markerهای ارسال‌نشده و ادغام هشدارهای تازه با Pendingهای موجود.
- ذخیره تغییرات State برای نمونه‌های تازه.
- تولید نتیجه تجمیعی و جزئیات هر خودرو.

### 2.1. خارج از محدوده مسئولیت

این کلاس:

- منطق اصلی تشخیص Reboot و تعلق Boot به روز قبل را خودش پیاده‌سازی نمی‌کند؛ این تصمیم در Domain انجام می‌شود.
- Trigger یا Problem در Zabbix ایجاد یا تغییر نمی‌دهد.
- ACK کردن Eventها را انجام نمی‌دهد.
- پیام Bale یا Trapper ارسال نمی‌کند.
- Pendingها را به‌عنوان ارسال‌شده علامت نمی‌زند.
- Worker، Thread، Scheduler یا زمان‌بندی ایجاد نمی‌کند.
- مستقیماً JSON را نمی‌خواند یا نمی‌نویسد؛ ذخیره‌سازی را به State Repository می‌سپارد.
- Route یا API HTTP تعریف نمی‌کند.

**نکته معماری:** در `app/core/container.py` فعلی، این سرویس در `build_http_services` ساخته یا به خروجی سرویس‌های HTTP اضافه نشده است. در مسیرهای بررسی‌شده، نقطه فراخوانی اجرایی مستقیمی برای `run_once` تأیید نشد. بنابراین این مستند رفتار خود سرویس و قرارداد وابستگی‌های آن را شرح می‌دهد؛ نحوه اتصال آن به Worker یا فرمان اجرایی باید از Entry Point واقعی مربوطه جداگانه بررسی شود.

## 3. جایگاه در معماری و جریان داده

### 3.1. لایه Application

`RebootAlertService` در لایه Application قرار دارد و چند جزء را برای یک عملیات کاربردی کنار هم قرار می‌دهد:

- Repositoryهای Zabbix برای Host، Trigger و Problem.
- سرویس Uptime برای دریافت نمونه معتبر روتر.
- سیاست Domain برای تصمیم‌گیری خالص درباره هشدار.
- Repository پایدار برای State خودروها.

سرویس ترتیب اجرا و هماهنگی اجزا را مدیریت می‌کند؛ تشخیص دامنه‌ای در `domain/alerts/reboot_policy.py` و ذخیره‌سازی در `infrastructure/persistence/reboot_alert_state_repository.py` انجام می‌شود.

### 3.2. نمودار جریان واقعی `run_once`

```mermaid
flowchart TD
    A[run_once] --> B[Get active vehicle IDs]
    B --> C[Load and validate active Hosts]
    C --> D[Get fleet alert Triggers]
    D --> E[Get active Zabbix Problems]
    E --> F[Build Problem map by Trigger]
    F --> G[For each active Host]
    G --> H[Read previous vehicle State]
    H --> I[Get router Uptime]
    I --> J[evaluate_reboot_alerts]
    J --> K{Uptime fresh?}
    K -->|Yes| L[Preserve markers and merge Pending]
    L --> M{Record changed?}
    M -->|Yes| N[Save vehicle State]
    M -->|No| O[Build result]
    N --> O
    K -->|No| P[Keep previous State]
    P --> O
    O --> Q[Aggregate counters and vehicle result]
    Q --> R[Return summary]
```

### 3.3. جریان داده

| مرحله | ورودی | خروجی مصرف‌شده در مرحله بعد |
|---|---|---|
| فهرست خودرو | HostRepository | شناسه خودروها |
| اعتبارسنجی Host | شناسه خودرو | Host ID و شناسه خودرو |
| دریافت Trigger | Host IDها | نگاشت `(host_id, alert_type)` به Trigger |
| دریافت Problem | Trigger IDها | Problemهای فعال |
| خواندن State | شناسه خودرو | رکورد قبلی یا دیکشنری خالی |
| دریافت Uptime | Host ID | نمونه Uptime |
| ارزیابی Domain | Uptime، State و وضعیت Trigger/Problem | رکورد ارزیابی‌شده، هشدارها و changed |
| نگهداری Pending | رکورد ارزیابی‌شده و State قبلی | رکورد آماده ذخیره |
| ذخیره State | شناسه خودرو و رکورد | State پایدار |
| ساخت نتیجه | داده‌های هر خودرو و شمارنده‌ها | دیکشنری نهایی |

## 4. وابستگی‌ها و قراردادها

### 4.1. وابستگی‌های مستقیم

| وابستگی | مسیر واقعی | نقش و قرارداد مصرف‌شده |
|---|---|---|
| `RouterUptimeService` | `application/equipment/uptime_service.py` | `get_uptime(host_id)`؛ ارائه نمونه Uptime |
| `evaluate_reboot_alerts` | `domain/alerts/reboot_policy.py` | ارزیابی خالص نمونه و State قبلی |
| `RebootAlertStateRepository` | `infrastructure/persistence/reboot_alert_state_repository.py` | `get_vehicle` و `save_vehicle` |
| `HostRepository` | `infrastructure/zabbix/repositories/host_repository.py` | `get_active_vehicle_ids` و `get_by_name` |
| `TriggerRepository` | `infrastructure/zabbix/repositories/trigger_repository.py` | `get_fleet_alert_triggers(host_ids)` |
| `EventRepository` | `infrastructure/zabbix/repositories/event_repository.py` | `get_active_problems(trigger_ids)` |

### 4.2. ساخت وابستگی‌ها در سازنده

تمام پارامترهای سازنده اختیاری هستند. اگر هر پارامتر مقدار Truthy نداشته باشد، کلاس پیاده‌سازی پیش‌فرض را می‌سازد:

| پارامتر | پیش‌فرض واقعی |
|---|---|
| `host_repository` | `HostRepository()` |
| `trigger_repository` | `TriggerRepository()` |
| `event_repository` | `EventRepository()` |
| `uptime_service` | `RouterUptimeService()` |
| `state_repository` | `RebootAlertStateRepository(path="run/router_reboot_alerts.json")` |

این ساخت پیش‌فرض می‌تواند به‌طور غیرمستقیم Client زبیکس و HealthRepository پیش‌فرض را نیز ایجاد کند. برای تست، استفاده از Fake یا Mockهای تزریق‌شده مانع اتصال واقعی می‌شود.

### 4.3. قرارداد داده ورودی از Repositoryها

**HostRepository**

- `get_active_vehicle_ids()` باید شناسه خودروها را برگرداند.
- `get_by_name(vehicle_id)` باید دیکشنری Host یا مقدار Falsy برگرداند.
- فیلدهای مصرف‌شده از Host: `hostid` و `status`.
- فقط Host با `status == "0"` و `hostid` غیرخالی پردازش می‌شود.

**TriggerRepository**

- `get_fleet_alert_triggers(host_ids)` باید نگاشتی با کلید `(host_id, alert_type)` تحویل دهد.
- مقدار هر Trigger باید دیکشنری دارای `triggerid` باشد.
- نوع‌های مورد استفاده در این سرویس `reboot` و `overnight` هستند.

**EventRepository**

- `get_active_problems(trigger_ids)` باید فهرست Problemها را برگرداند.
- فیلدهای مورد استفاده: `objectid` به‌عنوان Trigger ID، `eventid` و `clock`.
- فقط اولین Problem معتبر برای هر Trigger در نگاشت داخلی حفظ می‌شود.

**RouterUptimeService**

خروجی مورد انتظار، دیکشنری Uptime است. سرویس حاضر مستقیماً این فیلدها را مصرف می‌کند یا به Domain می‌دهد:

- `fresh`
- `last_update`
- `age_seconds`
- `uptime_seconds`
- `itemid`

اعتبارسنجی کامل ساختار Uptime در `RebootAlertService` انجام نمی‌شود؛ بخشی از اعتبارسنجی در سیاست Domain قرار دارد.

### 4.4. قرارداد State

رکورد State برای هر خودرو یک دیکشنری است. فیلدهای کلیدی که این سرویس با آن‌ها کار می‌کند:

| فیلد | کاربرد |
|---|---|
| `last_sample_clock` | زمان آخرین نمونه پردازش‌شده |
| `last_sample_uptime` | Uptime تعدیل‌شده نمونه |
| `last_sample_itemid` | شناسه Item منبع Uptime |
| `last_boot_timestamp` | زمان Boot محاسبه‌شده |
| `last_reboot_alert_boot` | Marker جلوگیری از تکرار Reboot |
| `last_overnight_alert_boot` | Marker جلوگیری از تکرار Overnight |
| `pending_alerts` | هشدارهای کشف‌شده که هنوز در چرخه ارسال/تکمیل هستند |

فیلدهای ناشناخته رکورد قبلی با کپی و به‌روزرسانی دیکشنری حفظ می‌شوند؛ این سرویس کلیدهای اضافی را حذف نمی‌کند.

## 5. اجزای داخلی ماژول

| جزء | نوع | مسئولیت |
|---|---|---|
| Importهای Application | وابستگی | سرویس Uptime و اجزای زیرساختی |
| `RebootAlertService` | کلاس | هماهنگی یک چرخه ارزیابی |
| `__init__` | سازنده | تزریق یا ساخت وابستگی‌های پیش‌فرض |
| `_active_problem_map` | متد ایستا | نگاشت اولین Problem معتبر برای هر Trigger |
| `_active_alert` | متد ایستا | تبدیل Problem به ساختار هشدار فعال |
| `_preserve_unsent_markers` | متد ایستا | حفظ Markerهای قبلی ارسال |
| `_merge_pending_alerts` | متد ایستا | افزودن هشدارهای تازه بدون بازنویسی Pending قبلی |
| `run_once` | متد عمومی | اجرای چرخه برای تمام خودروهای فعال |

این ماژول ثابت تنظیماتی یا تابع مستقل دیگری تعریف نمی‌کند.

## 6. شرح یکپارچه متدها

### 6.1. `RebootAlertService.__init__(...)`

**هدف و مسئولیت:** آماده‌سازی وابستگی‌های موردنیاز سرویس. این متد چرخه ارزیابی را اجرا نمی‌کند و در حالت تزریق وابستگی‌ها، عملیات خواندن Host یا State انجام نمی‌دهد.

**محل و شرایط فراخوانی:** هنگام ساخت نمونه توسط مصرف‌کننده سرویس یا تست واحد. در مسیرهای بررسی‌شده، ساخت این کلاس در `app/core/container.py` انجام نمی‌شود.

**ورودی‌ها و پارامترها:**

| پارامتر | نوع مورد انتظار | الزام/پیش‌فرض |
|---|---|---|
| `host_repository` | شیء دارای متدهای Host | اختیاری؛ پیش‌فرض `HostRepository()` |
| `trigger_repository` | شیء دارای متد Trigger | اختیاری؛ پیش‌فرض `TriggerRepository()` |
| `event_repository` | شیء دارای متد Problem | اختیاری؛ پیش‌فرض `EventRepository()` |
| `uptime_service` | شیء دارای `get_uptime` | اختیاری؛ پیش‌فرض `RouterUptimeService()` |
| `state_repository` | شیء دارای متدهای State | اختیاری؛ پیش‌فرض Repository با مسیر `run/router_reboot_alerts.json` |

**وابستگی‌ها و منابع:** پنج وابستگی جدول بالا. برای State پیش‌فرض، مسیر نسبی به Working Directory فرایند وابسته است؛ در تست یا اجرای سفارشی می‌توان Repository را تزریق کرد.

**جریان اجرای واقعی:**

1. هر وابستگی با عبارت `argument or DefaultClass()` تعیین می‌شود.
2. در نتیجه مقدارهای Falsy نیز مانند `None` باعث ساخت پیش‌فرض می‌شوند.
3. شیء نهایی در Attribute متناظر `self` ذخیره می‌شود.

**خروجی و نتیجه:** نمونه آماده `RebootAlertService`.

**آثار جانبی:** ساخت وابستگی‌های پیش‌فرض ممکن است ساخت Client یا Repositoryهای دیگر را در پی داشته باشد؛ اما این سازنده خودش چرخه API، خواندن State یا نوشتن فایل را اجرا نمی‌کند.

**خطاها و شرایط مرزی:** خطاهای سازنده وابستگی‌های پیش‌فرض به فراخواننده منتقل می‌شوند. سازنده وجود یا نوع متدهای اشیای تزریق‌شده را اعتبارسنجی نمی‌کند. تزریق شیء سفارشی Falsy باعث استفاده از پیش‌فرض می‌شود.

**نحوه استفاده:**
```python
service = RebootAlertService(
    host_repository=host_repository,
    trigger_repository=trigger_repository,
    event_repository=event_repository,
    uptime_service=uptime_service,
    state_repository=state_repository,
)
```

**آزمون‌ها:** تست‌های `tests/unit/test_reboot_alert_service.py` با Fakeهای مستقل، تمام وابستگی‌ها را تزریق می‌کنند. آزمون جداگانه‌ای برای رفتار مقدار Falsy یا ساخت پیش‌فرض‌ها در این فایل مشاهده نشد.

**نکات نگهداری و توسعه:** اگر پارامتر جدیدی اضافه شود، مصرف‌کنندگان و Fakeهای تست باید به‌روزرسانی شوند. برای قابل‌آزمایش ماندن سرویس، وابستگی شبکه و Persistence در تست‌ها تزریق شوند.

### 6.2. `_active_problem_map(problems)`

**هدف و مسئولیت:** تبدیل فهرست Problemهای فعال به نگاشت Trigger ID به Problem. این متد تصمیم‌گیری درباره نوع هشدار یا تشخیص فعال بودن از State محلی را انجام نمی‌دهد.

**محل و شرایط فراخوانی:** فقط در `run_once`، پس از دریافت Problemها از `EventRepository.get_active_problems`.

**ورودی‌ها و پارامترها:** فهرست Problemها؛ مقدار `None` یا مقدار Falsy به فهرست خالی تبدیل می‌شود. هر عضو معتبر باید دیکشنری باشد و `objectid` غیرخالی داشته باشد.

**وابستگی‌ها و منابع:** فقط ساختار داده Python؛ بدون Repository، شبکه یا فایل.

**جریان اجرای واقعی:**

1. دیکشنری خالی ساخته می‌شود.
2. اعضای غیر‌دیکشنری نادیده گرفته می‌شوند.
3. `objectid` به رشته تبدیل و Trim می‌شود.
4. اگر Trigger ID خالی نباشد و قبلاً در نتیجه وجود نداشته باشد، Problem ذخیره می‌شود.
5. Problemهای بعدی با همان Trigger ID جایگزین رکورد اول نمی‌شوند.

**خروجی و نتیجه:** دیکشنری به شکل `{trigger_id: problem}`.

**آثار جانبی:** ندارد؛ ورودی را تغییر نمی‌دهد و I/O انجام نمی‌دهد.

**خطاها و شرایط مرزی:** ورودی خالی نتیجه خالی می‌دهد. Problem نامعتبر یا فاقد `objectid` حذف می‌شود. مقدارهای تکراری `objectid` با سیاست «اولین رکورد برنده است» مدیریت می‌شوند.

**نحوه استفاده:**
```python
problem_by_trigger = RebootAlertService._active_problem_map(problems)
```

**آزمون‌ها:** تست `test_active_problem_is_reported_from_zabbix` اثر نگاشت Problem را به‌صورت غیرمستقیم بررسی می‌کند. تست مستقل برای اعضای نامعتبر و Trigger ID تکراری در فایل تست فعلی مشاهده نشد.

**نکات نگهداری و توسعه:** اگر ترتیب یا سیاست انتخاب Problem تغییر کند، خروجی هشدار فعال هر خودرو ممکن است تغییر کند؛ برای داده تکراری تست مستقل اضافه شود.

### 6.3. `_active_alert(problem, alert_type)`

**هدف و مسئولیت:** تبدیل Problem فعال به ساختار مختصر قابل درج در خروجی هر خودرو.

**محل و شرایط فراخوانی:** در `run_once` برای Triggerهای Reboot و Overnight.

**ورودی‌ها و پارامترها:**

- `problem`: دیکشنری Problem یا مقدار Falsy.
- `alert_type`: رشته نوع هشدار، معمولاً `reboot` یا `overnight`.

**وابستگی‌ها و منابع:** فقط دیکشنری Problem؛ بدون فراخوانی خارجی.

**جریان اجرای واقعی:**

- اگر `problem` مقدار Falsy داشته باشد، فقط `{"active": False}` برمی‌گردد.
- در غیر این صورت، `eventid` به رشته تبدیل می‌شود، `clock` در `detected_at` قرار می‌گیرد و نوع هشدار در `alert_type` ثبت می‌شود.

**خروجی و نتیجه:**

```json
{"active": false}
```

یا:

```json
{
  "active": true,
  "eventid": "9001",
  "detected_at": 1795517900,
  "alert_type": "reboot"
}
```

**آثار جانبی:** ندارد.

**خطاها و شرایط مرزی:** برای Problem فعال، نبود `eventid` به رشته خالی تبدیل می‌شود و نبود `clock` مقدار `None` می‌دهد. نوع هشدار در این متد اعتبارسنجی نمی‌شود.

**نحوه استفاده:** این متد داخلی است و نتیجه آن در فیلدهای `reboot_alert` و `overnight_alert` قرار می‌گیرد.

**آزمون‌ها:** `test_active_problem_is_reported_from_zabbix` حالت فعال را بررسی می‌کند؛ حالت غیرفعال در `test_inactive_problem_is_not_inferred_from_local_state` به‌صورت غیرمستقیم پوشش داده شده است.

**نکات نگهداری و توسعه:** تغییر نام یا نوع فیلدهای خروجی، قرارداد مصرف‌کننده خروجی `run_once` را تغییر می‌دهد.

### 6.4. `_preserve_unsent_markers(record, previous_record)`

**هدف و مسئولیت:** Markerهای مربوط به آخرین Boot که برای هشدار Reboot یا Overnight ثبت شده‌اند را از رکورد قبلی حفظ می‌کند. هدف جلوگیری از تغییر ناخواسته Markerهای ارسال/تکمیل توسط نتیجه ارزیابی Domain است.

**محل و شرایط فراخوانی:** در `run_once` و فقط برای نمونه Uptime تازه، پس از دریافت رکورد ارزیابی‌شده از Domain.

**ورودی‌ها و پارامترها:**

- `record`: رکورد حاصل از ارزیابی Domain؛ دیکشنری قابل تغییر.
- `previous_record`: رکورد قبلی State؛ دیکشنری.

**وابستگی‌ها و منابع:** فقط دو دیکشنری ورودی.

**جریان اجرای واقعی:** برای دو فیلد `last_reboot_alert_boot` و `last_overnight_alert_boot` مقدار رکورد قبلی روی رکورد جدید نوشته می‌شود؛ سپس همان `record` برگردانده می‌شود.

**خروجی و نتیجه:** همان شیء `record` با دو Marker بازنویسی‌شده.

**آثار جانبی:** دیکشنری `record` ورودی را درجا تغییر می‌دهد؛ Persistence انجام نمی‌دهد.

**خطاها و شرایط مرزی:** انتظار می‌رود هر دو ورودی دیکشنری باشند. اگر `previous_record` کلید Marker را نداشته باشد، مقدار `None` نوشته می‌شود. ورودی نامعتبر می‌تواند خطای دسترسی به متد `get` یا انتساب ایجاد کند.

**نحوه استفاده:** فقط پس از ارزیابی نمونه تازه و پیش از ذخیره State فراخوانی می‌شود.

**آزمون‌ها:** `test_detected_reboot_is_kept_pending_without_marking_sent` حفظ Marker مقدار `None` را بررسی می‌کند.

**نکات نگهداری و توسعه:** تغییر فهرست Markerها باید با چرخه ارسال‌کننده هشدار و State Repository هماهنگ شود. این متد Markerها را ارسال‌شده نمی‌کند؛ فقط مقدار قبلی را حفظ می‌کند.

### 6.5. `_merge_pending_alerts(record, alert_types)`

**هدف و مسئولیت:** هشدارهای تازه تشخیص‌داده‌شده را به دیکشنری `pending_alerts` اضافه می‌کند، بدون اینکه جزئیات Pending موجود برای همان نوع هشدار را بازنویسی کند.

**محل و شرایط فراخوانی:** در `run_once` و فقط در مسیر نمونه Uptime تازه، پس از حفظ Markerها.

**ورودی‌ها و پارامترها:**

- `record`: رکورد جدید ارزیابی‌شده؛ انتظار دیکشنری.
- `alert_types`: iterable نوع هشدارهای تازه، معمولاً فهرست خروجی `evaluation["alerts"]`.

**وابستگی‌ها و منابع:** فقط دیکشنری و iterable ورودی.

**جریان اجرای واقعی:**

1. مقدار `record["pending_alerts"]` خوانده می‌شود.
2. اگر مقدار آن دیکشنری نباشد، دیکشنری جدید ساخته می‌شود.
3. `last_boot_timestamp` و `last_sample_clock` از رکورد خوانده می‌شوند.
4. برای هر نوع هشدار، `setdefault` رکوردی با `boot_timestamp` و `detected_at` می‌سازد.
5. اگر آن نوع از قبل Pending داشته باشد، مقدار قبلی دست‌نخورده می‌ماند.
6. دیکشنری نهایی در `record["pending_alerts"]` قرار می‌گیرد.

**خروجی و نتیجه:** همان `record` با فیلد `pending_alerts` معتبر از نوع دیکشنری.

**آثار جانبی:** رکورد ورودی درجا تغییر می‌کند؛ هیچ پیام یا فایل مستقیمی ارسال/ذخیره نمی‌شود.

**خطاها و شرایط مرزی:** نوع هشدارها اعتبارسنجی نمی‌شوند. اگر `alert_types` قابل پیمایش نباشد خطا رخ می‌دهد. اگر نوعی قبلاً Pending باشد، Timestampهای قبلی حفظ می‌شوند؛ این رفتار مانع جابه‌جایی زمان کشف Pending قدیمی می‌شود.

**نحوه استفاده:**
```python
record = RebootAlertService._merge_pending_alerts(
    record,
    evaluation["alerts"],
)
```

**آزمون‌ها:** `test_detected_reboot_is_kept_pending_without_marking_sent` ایجاد Pending جدید و `test_pending_alert_survives_same_sample_next_cycle` حفظ Pending موجود را بررسی می‌کند.

**نکات نگهداری و توسعه:** ساختار هر Pending با مصرف‌کننده بعدی آن هماهنگ است؛ تغییر نام یا معنای `boot_timestamp` و `detected_at` باید در Dispatcher و تست‌های Persistence نیز بررسی شود.

### 6.6. `run_once()`

**هدف و مسئولیت:** اجرای یک نوبت کامل ارزیابی هشدارهای Reboot و Overnight برای تمام خودروهای فعال و برگرداندن خلاصه نتیجه. این متد خودکار تکرار نمی‌شود و زمان‌بندی داخلی ندارد.

**محل و شرایط فراخوانی:** متد عمومی سرویس است. مصرف‌کننده بیرونی باید آن را صریحاً فراخوانی کند. در مسیرهای بررسی‌شده Container یا Route مستقیمی که آن را اجرا کند تأیید نشده است.

**ورودی‌ها و پارامترها:** پارامتر ورودی ندارد. داده موردنیاز از Repositoryها و سرویس Uptime تزریق‌شده دریافت می‌شود.

**وابستگی‌ها و منابع:**

- HostRepository برای فهرست خودروها و Host.
- TriggerRepository برای Triggerهای هشدار.
- EventRepository برای Problemهای فعال.
- StateRepository برای خواندن و نوشتن State هر خودرو.
- RouterUptimeService برای نمونه Uptime.
- `evaluate_reboot_alerts` در Domain برای تصمیم تشخیص.

**جریان اجرای واقعی:**

1. شناسه خودروها با `get_active_vehicle_ids()` دریافت می‌شود.
2. برای هر شناسه، `get_by_name(vehicle_id)` فراخوانی می‌شود.
3. Host ناموجود یا Hostی که `str(status) != "0"` دارد کنار گذاشته می‌شود.
4. Host فاقد `hostid` غیرخالی نیز کنار گذاشته می‌شود.
5. برای Hostهای پذیرفته‌شده، زوج `vehicle_id` و `host_id` نگهداری می‌شود.
6. فهرست Host IDها به `get_fleet_alert_triggers` داده می‌شود.
7. Trigger IDهای معتبر از مقادیر Trigger map استخراج و با Set یکتا می‌شوند.
8. `get_active_problems(trigger_ids)` فراخوانی و خروجی با `_active_problem_map` به نگاشت Trigger ID تبدیل می‌شود.
9. برای هر Host، Triggerهای `reboot` و `overnight` از کلیدهای `(host_id, alert_type)` خوانده می‌شوند.
10. Trigger ID هرکدام، در صورت وجود، به رشته تبدیل می‌شود؛ Problem فعال از نگاشت مرحله قبل استخراج می‌شود.
11. State قبلی خودرو با `get_vehicle(vehicle_id)` خوانده می‌شود؛ نبود رکورد به دیکشنری خالی تبدیل می‌شود.
12. نمونه Uptime با `get_uptime(host_id)` دریافت می‌شود.
13. تابع `evaluate_reboot_alerts` با نمونه Uptime، State قبلی و چهار Boolean مربوط به وجود Trigger و فعال بودن Problem فراخوانی می‌شود.
14. اگر `uptime.get("fresh") is True` باشد، رکورد خروجی Domain گرفته می‌شود، Markerهای قبلی با `_preserve_unsent_markers` حفظ و هشدارهای تازه با `_merge_pending_alerts` ادغام می‌شوند.
15. اگر `evaluation["changed"]` درست باشد یا رکورد جدید با State قبلی متفاوت باشد، `save_vehicle(vehicle_id, record)` فراخوانی می‌شود.
16. اگر نمونه تازه نباشد، رکورد خروجی برای ادامه پردازش برابر کپی State قبلی است؛ نمونه منقضی نباید State پایدار را تغییر دهد.
17. مقدار Pending از رکورد نهایی خوانده می‌شود؛ اگر دیکشنری نباشد برای شمارش و خروجی به دیکشنری خالی تبدیل می‌شود.
18. `detected_count` با تعداد هشدارهای `evaluation["alerts"]` و `pending_count` با تعداد کلیدهای Pending هر خودرو افزایش می‌یابد.
19. برای هر خودرو یک ردیف شامل شناسه‌ها، Problemهای فعال، هشدارهای تازه، Pendingها و `sample_updated` ساخته می‌شود.
20. در پایان خلاصه شمارنده‌ها و فهرست خودروها برگردانده می‌شود.

**خروجی و نتیجه:**

ساختار سطح بالا:

```json
{
  "vehicle_count": 1,
  "detected_count": 1,
  "pending_count": 1,
  "active_problem_count": 1,
  "vehicles": [
    {
      "vehicle_id": "1050",
      "host_id": "10648",
      "reboot_alert": {
        "active": true,
        "eventid": "9001",
        "detected_at": 1795517900,
        "alert_type": "reboot"
      },
      "overnight_alert": {"active": false},
      "newly_detected": ["reboot"],
      "pending_alerts": {
        "reboot": {
          "boot_timestamp": 1795517900,
          "detected_at": 1795518000
        }
      },
      "sample_updated": true
    }
  ]
}
```

معنای شمارنده‌ها و فیلدها:

| فیلد | معنا |
|---|---|
| `vehicle_count` | تعداد Hostهای معتبر و فعال پردازش‌شده |
| `detected_count` | مجموع تعداد هشدارهای تازه خروجی Domain در این نوبت |
| `pending_count` | مجموع تعداد کلیدهای Pending در رکورد خودروهای پردازش‌شده |
| `active_problem_count` | تعداد Triggerهای یکتای دارای Problem در نگاشت فعال |
| `vehicles` | نتیجه هر Host پذیرفته‌شده |
| `reboot_alert` / `overnight_alert` | وضعیت Problem فعال فعلی Zabbix |
| `newly_detected` | نوع هشدارهایی که Domain در این نمونه تازه تشخیص داده است |
| `pending_alerts` | هشدارهای ذخیره‌شده برای پیگیری بعدی |
| `sample_updated` | مقدار `evaluation["changed"]`؛ نشان‌دهنده ثبت نمونه جدید توسط Domain |

**نکته درباره شمارنده‌ها:** `pending_count` تعداد کلیدهای Pending را جمع می‌زند، نه تعداد Eventهای Zabbix و نه تعداد پیام‌های ارسال‌شده. `active_problem_count` تعداد Triggerهای دارای Problem در نگاشت است؛ اگر چند Problem برای یک Trigger وجود داشته باشد، فقط اولین مورد شمرده می‌شود.

**آثار جانبی:**

- چندین فراخوانی خواندنی به Repositoryهای Zabbix و Health از طریق سرویس Uptime.
- خواندن State هر خودرو.
- ذخیره State خودرو در صورت تازه بودن نمونه و تغییر رکورد.
- تغییر مستقیم اشیای دیکشنری در متدهای کمکی.
- هیچ ارسال اعلان، ACK یا تغییر Trigger/Problem انجام نمی‌شود.

**خطاها و شرایط مرزی:**

- خطاهای دریافت فهرست خودرو، Host، Trigger، Problem، Uptime یا State در این متد گرفته نمی‌شوند و اجرای نوبت را متوقف کرده و به فراخواننده منتقل می‌شوند.
- خطای `save_vehicle` نیز مدیریت محلی ندارد و به فراخواننده منتقل می‌شود.
- اگر هیچ Host معتبری وجود نداشته باشد، Triggerها با فهرست خالی درخواست می‌شوند؛ رفتار بازگشت وابسته به Repository است.
- اگر Triggerی برای یک نوع هشدار وجود نداشته باشد، مقدار وجود Trigger برای Domain برابر False است و Problem متناظر نیز None خواهد بود.
- Problem فعال از Zabbix تعیین می‌شود؛ State محلی به‌تنهایی هشدار فعال تولید نمی‌کند.
- اگر نمونه Uptime تازه نباشد، State قبلی بدون ذخیره مجدد حفظ می‌شود.
- در مسیر نمونه غیرتازه، `evaluation["alerts"]` طبق قرارداد Domain خالی است؛ شمارنده تشخیص جدید افزایش نمی‌یابد.
- کد فرض می‌کند `uptime` دیکشنری است؛ مقدار None یا نوع نامعتبر ممکن است هنگام `uptime.get` خطا ایجاد کند.
- در صورت خطا در پردازش یک خودرو، مدیریت خطای per-vehicle وجود ندارد؛ کل فراخوانی `run_once` با Exception متوقف می‌شود.
- ترتیب Trigger IDهای استخراج‌شده از Set تضمین‌شده نیست؛ Repository باید با فهرست شناسه‌ها مستقل از ترتیب کار کند.

**نحوه استفاده:**
```python
service = RebootAlertService(
    host_repository=host_repository,
    trigger_repository=trigger_repository,
    event_repository=event_repository,
    uptime_service=uptime_service,
    state_repository=state_repository,
)
result = service.run_once()
```

**آزمون‌ها:** تست‌های `tests/unit/test_reboot_alert_service.py` سناریوهای زیر را بررسی می‌کنند:

- `test_first_sample_initializes_state`: مقداردهی اولیه State با اولین نمونه.
- `test_detected_reboot_is_kept_pending_without_marking_sent`: نگهداری هشدار تازه در Pending و عدم تغییر Marker ارسال.
- `test_pending_alert_survives_same_sample_next_cycle`: حفظ Pending در چرخه بعدی با همان نمونه.
- `test_active_problem_is_reported_from_zabbix`: گزارش Problem فعال از Zabbix.
- `test_inactive_problem_is_not_inferred_from_local_state`: عدم استنتاج Problem فعال از State محلی قدیمی.
- `test_stale_uptime_does_not_update_sample`: عدم تغییر State با نمونه منقضی.

این تست‌ها با Fake اجرا می‌شوند و اتصال واقعی Zabbix یا فایل واقعی را انجام نمی‌دهند.

**نکات نگهداری و توسعه:**

- تغییر شرط فعال بودن Host باید با سیاست گروه ناوگان در HostRepository هماهنگ شود.
- کلیدهای `(host_id, alert_type)` باید با خروجی `get_fleet_alert_triggers` سازگار بمانند.
- منطق تشخیص زمان Boot در Domain است؛ شرط‌های Reboot/Overnight را در این سرویس تکرار نکنید.
- تغییر ساختار State باید با StateRepository، Domain policy و اجزای مصرف‌کننده Pending هماهنگ شود.
- تغییر نام یا نوع خروجی `run_once` بر مصرف‌کننده بیرونی اثر می‌گذارد.
- در صورت نیاز به تحمل خطای یک خودرو، باید سیاست ادامه/توقف و شکل گزارش خطا به‌صورت صریح طراحی و تست شود؛ چنین جداسازی خطایی در پیاده‌سازی فعلی وجود ندارد.

## 7. تعامل با سیاست Domain و Persistence

### 7.1. تصمیم‌گیری در Domain

`evaluate_reboot_alerts` در `domain/alerts/reboot_policy.py` مسئول محاسبه Boot از `last_update - (uptime_seconds - age_seconds)`، مقایسه نمونه‌های متوالی، تشخیص Reboot و بررسی تعلق Boot به روز قبل بر اساس Offset ثابت UTC+03:30 است.

سرویس Application فقط ورودی‌ها و وضعیت بیرونی را به این تابع می‌دهد:

- وجود Trigger Reboot و Overnight.
- فعال بودن Problem هر نوع هشدار.
- نمونه Uptime.
- State قبلی خودرو.

این تابع Domain مستقل از شبکه و فایل است؛ جزئیات کامل آن در مستند مستقل `domain/alerts/reboot_policy.py.md` باید دنبال شود.

### 7.2. نگهداری State

Repository پیش‌فرض در مسیر نسبی `run/router_reboot_alerts.json` ساخته می‌شود. `RebootAlertService` فقط `get_vehicle` و `save_vehicle` را مصرف می‌کند؛ قالب فایل و تضمین‌های نوشتن اتمیک در مسئولیت `RebootAlertStateRepository` و `JSONStore` است.

### 7.3. Pending با ارسال‌شده یکسان نیست

در این سرویس، هشدارهای تازه به `pending_alerts` اضافه می‌شوند و Markerهای `last_reboot_alert_boot` و `last_overnight_alert_boot` از رکورد قبلی حفظ می‌شوند. این کلاس هیچ ارسال یا تأیید ارسال انجام نمی‌دهد؛ بنابراین وجود Pending به معنی ارسال موفق پیام نیست.

## 8. تنظیمات و ملاحظات عملیاتی

### 8.1. مسیر State

| مشخصه | مقدار |
|---|---|
| مسیر پیش‌فرض در سازنده | `run/router_reboot_alerts.json` |
| نوع داده | JSON |
| تعیین مسیر | آرگومان سازنده Repository پیش‌فرض |
| مسیر جایگزین | تزریق `state_repository` سفارشی |

مسیر به‌صورت نسبی داده شده است؛ محل واقعی فایل به Working Directory فرایند بستگی دارد. برای اجرای پایدار، Working Directory باید در Entry Point بیرونی روشن و مشخص باشد.

### 8.2. پیش‌نیاز اجرای یک چرخه

برای اجرای موفق `run_once`:

- دسترسی معتبر Repositoryهای Zabbix به Host، Trigger و Problem لازم است.
- HealthRepository باید بتواند Itemهای Uptime Host را دریافت کند.
- State Repository باید بتواند فایل State را بخواند و در صورت تغییر ذخیره کند.
- داده Uptime باید قرارداد مورد انتظار Domain را داشته باشد.

### 8.3. اجرا و زمان‌بندی

این فایل فرمان CLI یا حلقه تکرار ندارد. اجرای یک نوبت فقط با فراخوانی صریح `run_once()` انجام می‌شود. فاصله اجرا، Retry، قفل هم‌زمانی و مدیریت توقف در این کلاس تعریف نشده‌اند و نباید به‌عنوان قابلیت موجود فرض شوند.

هیچ دستور نصب، Restart سرویس یا زمان‌بندی مشخصی صرفاً از روی این فایل قابل استنتاج نیست.

## 9. خطاها و عیب‌یابی

| نشانه | رفتار فعلی | محل بررسی |
|---|---|---|
| `vehicle_count` کمتر از انتظار | Host ناموجود، غیرفعال یا فاقد Host ID کنار گذاشته می‌شود | `get_active_vehicle_ids` و `get_by_name` |
| هشدار تازه تشخیص داده نمی‌شود | نمونه نامعتبر/قدیمی، Trigger ناموجود یا Problem فعال می‌تواند مانع تشخیص شود | خروجی Uptime، Trigger map و ورودی‌های Domain |
| Problem فعال نمایش داده نمی‌شود | Problem متناظر در خروجی Zabbix وجود ندارد یا Trigger map با آن منطبق نیست | `get_active_problems` و `objectid` |
| Pending باقی می‌ماند | این سرویس ارسال‌کننده نیست و Pending را پاک نمی‌کند | State و مصرف‌کننده ارسال |
| State با نمونه قدیمی تغییر نمی‌کند | رفتار محافظتی مورد انتظار کد است | `fresh` در خروجی Uptime |
| State ذخیره نمی‌شود | رکورد تغییر نکرده یا نمونه تازه نبوده است | `evaluation.changed` و مقایسه رکورد |
| چرخه با Exception متوقف می‌شود | خطای Repository، Uptime یا Persistence بدون مدیریت per-vehicle منتشر می‌شود | Traceback و سرویس وابسته |
| هشدار قدیمی فعال گزارش نمی‌شود | فعال بودن از Problem فعلی Zabbix خوانده می‌شود، نه State محلی | Problem API |
| تعداد Pending با تعداد هشدارها متفاوت است | شمارنده Pending تعداد کلیدهای Pending را جمع می‌زند | `pending_alerts` در State |

## 10. امنیت و مرز اعتماد

- این سرویس احراز هویت کاربر یا کنترل دسترسی انجام نمی‌دهد.
- داده‌های Host، Trigger، Problem و Uptime از Repositoryهای زیرساختی دریافت می‌شوند.
- این سرویس Credential یا Token را در خروجی قرار نمی‌دهد.
- State محلی باید با مجوزهای فایل‌سیستم مناسب محافظت شود.
- هیچ ورودی HTTP مستقیماً در این کلاس پردازش نمی‌شود.
- صحت شناسه‌ها و ساختار خروجی Repositoryها باید در لایه‌های مربوطه تضمین شود؛ این کلاس اعتبارسنجی جامع برای تمام داده‌های دریافتی ندارد.

## 11. تست‌ها و پوشش رفتار

تست مستقیم در `tests/unit/test_reboot_alert_service.py` قرار دارد و از Fakeهای Host، Trigger، Event، Uptime و State استفاده می‌کند.

| تست | رفتار بررسی‌شده |
|---|---|
| `test_first_sample_initializes_state` | ایجاد State در اولین نمونه |
| `test_detected_reboot_is_kept_pending_without_marking_sent` | قرار گرفتن Reboot تازه در Pending و حفظ Marker |
| `test_pending_alert_survives_same_sample_next_cycle` | حفظ Pending موجود در چرخه بعدی |
| `test_active_problem_is_reported_from_zabbix` | بازتاب Problem فعال از Zabbix |
| `test_inactive_problem_is_not_inferred_from_local_state` | عدم اتکا به Active marker قدیمی محلی |
| `test_stale_uptime_does_not_update_sample` | عدم تغییر State با نمونه قدیمی |

تست‌ها عملیات واقعی شبکه یا فایل را انجام نمی‌دهند. موارد زیر در تست مستقیم فعلی پوشش صریح ندارند:

- Host غیرفعال یا فاقد `hostid`.
- ورودی Problem نامعتبر یا تکراری در `_active_problem_map`.
- Trigger ناموجود برای هر یک از دو نوع هشدار.
- خطای هر یک از Repositoryها یا `save_vehicle`.
- چند خودرو و تجمیع شمارنده‌ها.
- خطای ساخت وابستگی پیش‌فرض.
- نوع نامعتبر خروجی Uptime.

تست‌های Domain در `tests/unit/test_reboot_policy.py` و Persistence در `tests/unit/test_reboot_alert_state_repository.py` مسئول پوشش مستقل سیاست و Repository هستند.

## 12. راهنمای تغییر و نگهداری

پیش از تغییر این سرویس، اجزای زیر بررسی شوند:

1. `domain/alerts/reboot_policy.py` — الگوریتم تشخیص و قرارداد `evaluation`.
2. `application/equipment/uptime_service.py` — ساختار و تازگی نمونه Uptime.
3. `infrastructure/zabbix/repositories/host_repository.py` — تعریف خودروهای فعال و Host.
4. `infrastructure/zabbix/repositories/trigger_repository.py` — نگاشت Triggerهای Reboot و Overnight.
5. `infrastructure/zabbix/repositories/event_repository.py` — دریافت Problemهای فعال.
6. `infrastructure/persistence/reboot_alert_state_repository.py` — قرارداد خواندن و نوشتن State.
7. مصرف‌کننده بیرونی Pendingها — چرخه ارسال و تکمیل Markerها.
8. `tests/unit/test_reboot_alert_service.py`، `tests/unit/test_reboot_policy.py` و `tests/unit/test_reboot_alert_state_repository.py` — تست‌های هماهنگ.

قراردادهای حساس:

- فقط Host با Status برابر `"0"` پردازش می‌شود.
- Triggerها با کلید زوج Host ID و نوع هشدار پیدا می‌شوند.
- فعال بودن هشدار از Problem فعلی Zabbix تعیین می‌شود.
- فقط نمونه‌ای که `fresh is True` دارد اجازه به‌روزرسانی State را می‌دهد.
- Markerهای قبلی ارسال از رکورد قبلی حفظ می‌شوند.
- Pending موجود با `setdefault` حفظ می‌شود و Timestamp آن بازنویسی نمی‌شود.
- این سرویس ارسال‌کننده نیست و Pending را به وضعیت ارسال‌شده تبدیل نمی‌کند.
- خطای یک خودرو در حال حاضر کل اجرای `run_once` را متوقف می‌کند.

## 13. تفکیک رفتار پیاده‌سازی‌شده، انتظار و پیشنهاد

### 13.1. رفتار پیاده‌سازی‌شده

- دریافت خودروهای فعال و فیلتر Hostهای فعال.
- دریافت Triggerها و Problemهای فعال.
- ارزیابی نمونه Uptime با Domain policy.
- عدم تغییر State برای نمونه غیرتازه.
- حفظ Markerهای قبلی و ادغام Pendingهای تازه.
- ذخیره State در صورت تغییر.
- تولید شمارنده‌ها و نتیجه هر خودرو.

### 13.2. رفتار مورد انتظار عملیاتی

مصرف‌کننده بیرونی باید `run_once` را در زمان مناسب فراخوانی کند و مسئولیت ارسال Pendingها را به جزء ارسال‌کننده بسپارد. خود این فایل چنین مصرف‌کننده یا زمان‌بندی‌ای را تعریف نمی‌کند.

### 13.3. پیشنهادهای بهبود

- افزودن تست برای Host غیرفعال، Host ناقص و Triggerهای غایب.
- افزودن تست خطاهای Repository و سیاست توقف/ادامه در سطح هر خودرو.
- افزودن تست چندخودرویی برای صحت شمارنده‌ها.
- روشن‌کردن Entry Point واقعی و چرخه اجرای سرویس در مستند جریان عملیاتی جداگانه.
- بررسی نیاز به اعتبارسنجی ساختار Uptime در مرز Application.
- بررسی هم‌زمانی اجرای چند نوبت و محافظت از State در صورت امکان اجرای موازی.

این موارد پیشنهاد هستند و قابلیت موجود محسوب نمی‌شوند.

## 14. چک‌لیست کنترل کیفیت

- [x] سورس کامل `reboot_service.py` بررسی شده است.
- [x] استاندارد رسمی مستندسازی بررسی شده است.
- [x] وابستگی‌ها و قراردادهای ورودی/خروجی مشخص شده‌اند.
- [x] تمام متدهای کلاس به‌صورت مستقل و یکپارچه شرح داده شده‌اند.
- [x] جریان اجرای `run_once` مرحله‌به‌مرحله توضیح داده شده است.
- [x] آثار جانبی و رفتار خطاها مشخص شده‌اند.
- [x] ساختار State و Pending توضیح داده شده است.
- [x] تست‌های مستقیم و مرتبط معرفی شده‌اند.
- [x] رفتار پیاده‌سازی‌شده از انتظار و پیشنهاد تفکیک شده است.
- [x] نقطه اتصال اجرایی تأییدنشده به‌عنوان واقعیت معرفی نشده است.
- [x] هیچ سورس یا فایل تنظیماتی در این تغییر ویرایش نشده است.
