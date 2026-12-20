# مستند فنی AlertsHistoryService

## 1. شناسنامه

| مشخصه | مقدار |
|---|---|
| مسیر سورس | `application/alerts/history_service.py` |
| مسیر مستند | `application/alerts/history_service.py.md` |
| نوع | Python Module |
| لایه | Application |
| کلاس اصلی | `AlertsHistoryService` |
| مسئولیت | تهیه تاریخچه هشدارهای ناوگان، تشخیص ACK و تکمیل هویت تأییدکننده |
| وضعیت | فعال؛ متصل به API تاریخچه هشدارها |
| تست مستقیم | `tests/unit/test_alerts_history_service.py` |

## 2. هدف و محدوده مسئولیت

این ماژول رخدادهای مرتبط با هشدارهای ناوگان را از Zabbix دریافت می‌کند و آن‌ها را به ساختار قابل مصرف گزارش تاریخچه تبدیل می‌کند. علاوه بر مشخصات رخداد، وضعیت ACK و اطلاعات تأییدکننده نیز از ترکیب داده Event، Audit جدید، فایل Audit قدیمی و اطلاعات کاربران Zabbix استخراج می‌شود.

مسئولیت‌ها:
- دریافت Hostهای گروه ناوگان و ساخت گزینه‌های فیلتر خودرو.
- دریافت Triggerهای هشدار و نگاشت Trigger به خودرو و نوع هشدار.
- دریافت Eventهای فعال مرتبط با Triggerها.
- اعمال فیلتر خودرو، نوع هشدار و بازه زمانی.
- تشخیص ACK از بیت Action در رکوردهای `acknowledges`.
- انتخاب جدیدترین ACK معتبر هر Event.
- اولویت‌دادن به هویت Audit جدید بر Legacy و تکمیل اطلاعات Legacy از Zabbix.
- بازگرداندن ردیف‌های تاریخچه، گزینه‌های خودرو و زمان تولید پاسخ.

خارج از محدوده:
- ارسال ACK یا تغییر Event/Trigger در Zabbix.
- نوشتن Audit جدید یا مهاجرت فایل Legacy.
- احراز هویت و کنترل دسترسی درخواست‌کننده.
- صفحه‌بندی، زمان‌بندی، Worker یا سرویس پس‌زمینه.
- مدیریت مستقیم اتصال HTTP یا رابط کاربری.

## 3. جایگاه معماری و جریان فراخوانی

### 3.1. ساخت سرویس

در `app/core/container.py` و تابع `build_http_services` نمونه سرویس ساخته می‌شود و این وابستگی‌ها به آن تزریق می‌شوند:

- `HostRepository`
- `TriggerRepository`
- `EventRepository`
- `AuditRepository` با مسیر `run/acknowledgement_audit.jsonl`

مسیر Legacy از ثابت `LEGACY_AUDIT_PATH` در همین ماژول می‌آید، مگر اینکه هنگام ساخت مقدار دیگری به سازنده داده شود.

### 3.2. مسیر HTTP

در `interfaces/http/routes/notifications.py` مسیر GET زیر تعریف شده است:

```text
/api/alerts/history
```

پارامترهای مجاز Route عبارت‌اند از `vehicle_id`، `alert_type`، `from` و `to`. اندازه Query حداکثر 4096 نویسه است؛ پارامتر ناشناخته یا تکراری رد می‌شود. Route متد `get_history(params)` را فراخوانی می‌کند؛ خطای اعتبارسنجی به HTTP 400 و خطای پیش‌بینی‌نشده به پاسخ عمومی HTTP 500 تبدیل می‌شود.

### 3.3. نمودار جریان

```mermaid
flowchart TD
    A[GET /api/alerts/history] --> B[Notification Handler]
    B --> C[AlertsHistoryService.get_history]
    C --> D[HostRepository]
    C --> E[TriggerRepository]
    C --> F[EventRepository]
    C --> G[Legacy Audit JSON]
    C --> H[AuditRepository]
    F --> I[Zabbix Event History]
    F --> J[Zabbix User Lookup]
    C --> K[History Rows + Vehicle Options]
    K --> B
```

## 4. وابستگی‌ها و قراردادها

| وابستگی | مسیر واقعی | قرارداد مورد استفاده |
|---|---|---|
| `host_repository` | `infrastructure/zabbix/repositories/host_repository.py` | `get_hosts_by_group()` |
| `trigger_repository` | `infrastructure/zabbix/repositories/trigger_repository.py` | `get_fleet_alert_triggers(host_ids)` |
| `event_repository` | `infrastructure/zabbix/repositories/event_repository.py` | `get_events(...)` و `get_users(user_ids)` |
| `audit_repository` | `infrastructure/persistence/audit_repository.py` | `list_records()` |
| سیاست هشدار | `domain/alerts/policies.py` | `ALERT_KEYS` و `ALERT_LABELS` |
| کتابخانه استاندارد | `json`، `time`، `datetime`، `pathlib` | خواندن Legacy، ساعت و تبدیل زمان |

### 4.1. قرارداد خروجی وابستگی‌ها

- Hostها: فهرست دیکشنری با فیلدهای `hostid`، `host` و `name`.
- Triggerها: نگاشت با کلید `(host_id, alert_type)` و مقدار دارای `triggerid`.
- Eventها: فیلدهای مورد استفاده شامل `eventid`، `objectid`، `clock` و `acknowledges`.
- ACK: اعضای `acknowledges` باید فیلدهای `action`، `clock` و `userid` را در صورت موجود بودن داشته باشند.
- کاربران Zabbix: فیلدهای `userid`، `username`، `name` و `surname`.
- Audit: فهرست دیکشنری‌ها از `list_records()`.

سازنده قرارداد Repositoryها را اعتبارسنجی نمی‌کند. داده ناقص در بعضی نقاط نادیده گرفته یا با مقدار پیش‌فرض مدیریت می‌شود؛ خطاهای برخی Repositoryها به Route منتقل می‌شوند.

### 4.2. ثابت‌های ماژول

| ثابت | مقدار/معنا |
|---|---|
| `TEHRAN_TZ` | `timezone(timedelta(hours=3, minutes=30))`؛ Offset ثابت UTC+03:30 |
| `LEGACY_AUDIT_PATH` | `/opt/zabbix-monitoring/dashboard/alert_acknowledgements.json` |
| `ALERT_KEYS` | کلیدهای مجاز نوع هشدار |
| `ALERT_LABELS` | برچسب نمایشی هشدار |

Offset ثابت تهران قواعد DST را اعمال نمی‌کند.

## 5. اجزای داخلی ماژول

| جزء | نوع | مسئولیت |
|---|---|---|
| `TEHRAN_TZ` | ثابت | تفسیر تاریخ بدون Timezone |
| `LEGACY_AUDIT_PATH` | ثابت | مسیر پیش‌فرض Audit قدیمی |
| `AlertsHistoryService` | کلاس | هماهنگی تهیه تاریخچه |
| `__init__` | متد | ذخیره وابستگی‌ها و ساعت |
| `_parse_time` | متد ایستا | تبدیل زمان ورودی به Unix timestamp |
| `_load_legacy_audit` | متد ایستا | خواندن فایل Audit قدیمی |
| `_acknowledgement_user_info` | متد ایستا | ساخت نگاشت اطلاعات کاربران Zabbix |
| `get_history` | متد عمومی | اجرای گزارش تاریخچه |

## 6. شرح یکپارچه متدها

### 6.1. `AlertsHistoryService.__init__`

**هدف و مسئولیت:** ساخت نمونه و نگهداری Repositoryها، مسیر Legacy و تابع ساعت. هیچ داده‌ای در این مرحله خوانده نمی‌شود.

**محل فراخوانی:** در `app/core/container.py` هنگام ساخت سرویس تاریخچه؛ تست واحد نیز نمونه را مستقیماً می‌سازد.

**ورودی‌ها:**

| پارامتر | الزام/پیش‌فرض | کاربرد |
|---|---|---|
| `host_repository` | اجباری | دریافت Host |
| `trigger_repository` | اجباری | دریافت Trigger |
| `event_repository` | اجباری | دریافت Event و کاربران |
| `audit_repository` | اجباری | خواندن Audit جدید |
| `legacy_audit_path` | `LEGACY_AUDIT_PATH` | مسیر Legacy |
| `clock` | `None` | تابع ساعت؛ در نبود مقدار `time.time` |

**وابستگی‌ها و منابع:** اشیای تزریق‌شده، `Path` و تابع ساعت.

**جریان اجرا:** Repositoryها بدون اعتبارسنجی روی نمونه ذخیره می‌شوند؛ مسیر به `Path` تبدیل و ساعت از ورودی یا `time.time` تعیین می‌شود.

**خروجی:** نمونه `AlertsHistoryService`.

**آثار جانبی:** ندارد؛ I/O شبکه یا فایل انجام نمی‌شود.

**خطاها و شرایط مرزی:** قرارداد متدهای Repository بررسی نمی‌شود. مقدار نامعتبر مسیر ممکن است هنگام تبدیل یا خواندن مشکل ایجاد کند.

**نحوه استفاده:**
```python
service = AlertsHistoryService(
    host_repository=host_repository,
    trigger_repository=trigger_repository,
    event_repository=event_repository,
    audit_repository=audit_repository,
)
```

**آزمون‌ها:** ساخت نمونه در `tests/unit/test_alerts_history_service.py` با Mockها و ساعت ثابت انجام می‌شود.

**نکات نگهداری:** افزودن وابستگی باید در Container و تست ساخت نمونه منعکس شود. تزریق ساعت برای تست قطعی حفظ شود.

### 6.2. `_parse_time(value)`

**هدف و مسئولیت:** تبدیل فیلتر تاریخ/زمان به Unix timestamp؛ ورودی خالی را به معنی نبود فیلتر می‌گیرد.

**محل فراخوانی:** ابتدای `get_history` برای `from` و `to`.

**ورودی:** هر مقدار قابل تبدیل به رشته؛ مقدار خالی پس از Trim مجاز است.

**وابستگی‌ها و منابع:** `datetime.fromisoformat`، `TEHRAN_TZ` و `timestamp()`؛ بدون Repository یا فایل.

**جریان اجرا:** مقدار رشته و Trim می‌شود؛ رشته خالی `None` می‌دهد؛ رشته تماماً رقمی مستقیماً به عدد صحیح تبدیل می‌شود؛ در غیر این صورت ISO 8601 parse می‌شود. اگر Timezone نداشته باشد UTC+03:30 به آن الصاق می‌شود و سپس Unix timestamp صحیح برگردانده می‌شود.

**خروجی:** `None` یا عدد صحیح Unix timestamp بر حسب ثانیه.

**آثار جانبی:** ندارد.

**خطاها و شرایط مرزی:** خطاهای `TypeError`، `ValueError` و `OverflowError` به `ValueError("Invalid report date/time: ...")` تبدیل می‌شوند. رشته عددی منفی در مسیر timestamp عددی قرار نمی‌گیرد و به‌عنوان ISO parse می‌شود؛ بنابراین timestamp منفی با قالب عددی پشتیبانی نمی‌شود. تاریخ بدون Offset با UTC+03:30 تفسیر می‌شود.

**نحوه استفاده:**
```python
start = AlertsHistoryService._parse_time("1795500000")
end = AlertsHistoryService._parse_time("2026-11-25T12:00:00+03:30")
```

**آزمون‌ها:** `test_invalid_date_is_rejected` و `test_naive_datetime_uses_tehran_timezone`؛ timestamp عددی نیز در تست فیلتر زمان استفاده شده است.

**نکات نگهداری:** تغییر Offset یا فرمت‌های مجاز بر نتایج گزارش اثر می‌گذارد. پشتیبانی از Timezone پویا/DST قابلیت فعلی نیست و به طراحی و تست جداگانه نیاز دارد.

### 6.3. `_load_legacy_audit(path)`

**هدف و مسئولیت:** خواندن فایل JSON قدیمی برای حفظ سازگاری سوابق پیش از Audit جدید.

**محل فراخوانی:** در `get_history` پس از دریافت Eventها و فقط وقتی Trigger وجود داشته باشد.

**ورودی:** `path`؛ معمولاً `self.legacy_audit_path`.

**وابستگی‌ها و منابع:** `Path.open` و `json.load` با UTF-8.

**جریان اجرا:** فایل باز و JSON parse می‌شود؛ اگر نتیجه دیکشنری باشد برگردانده می‌شود، در غیر این صورت دیکشنری خالی.

**خروجی:** نگاشت Event ID به اطلاعات Audit یا دیکشنری خالی.

**آثار جانبی:** فقط خواندن؛ هیچ نوشتن، حذف یا مهاجرتی ندارد.

**خطاها و شرایط مرزی:** خطاهای `OSError`، `ValueError` و `TypeError` گرفته می‌شوند و دیکشنری خالی برمی‌گردد. JSON معتبر با نوع غیر‌دیکشنری نیز نادیده گرفته می‌شود.

**نحوه استفاده:** فقط برای تطبیق Event ID و تکمیل اطلاعات تاریخی.

**آزمون‌ها:** `test_legacy_audit_is_used_and_user_name_is_resolved` استفاده از فایل موقت Legacy را بررسی می‌کند؛ فایل خراب/غایب تست مستقل صریح ندارد.

**نکات نگهداری:** این مسیر فقط سازگاری خواندن است. مهاجرت یا حذف فایل در مسئولیت این متد نیست.

### 6.4. `_acknowledgement_user_info(users)`

**هدف و مسئولیت:** تبدیل فهرست کاربران Zabbix به نگاشت User ID به Username و نام کامل.

**محل فراخوانی:** در `get_history` برای تکمیل اطلاعات ACKهای Legacy که Username در Audit ندارند.

**ورودی:** فهرست دیکشنری کاربران یا مقدار خالی/None.

**وابستگی‌ها و منابع:** ساختار داده پاسخ `EventRepository.get_users`؛ این متد خودش شبکه را فراخوانی نمی‌کند.

**جریان اجرا:** User ID به رشته تبدیل می‌شود؛ رکورد فاقد ID نادیده گرفته می‌شود؛ Username به رشته تبدیل می‌شود؛ Name و Surname Trim و با فاصله ترکیب می‌شوند.

**خروجی:** `{userid: {"username": ..., "name": ...}}`؛ برای ورودی خالی دیکشنری خالی.

**آثار جانبی:** ندارد.

**خطاها و شرایط مرزی:** عضو غیر‌دیکشنری یا ساختار نامعتبر ممکن است Exception ایجاد کند؛ Exception کل lookup در `get_history` گرفته می‌شود.

**نحوه استفاده:** فقط برای تکمیل هویت ACKهای موجود؛ منبع تشخیص اصل ACK نیست.

**آزمون‌ها:** `test_legacy_audit_is_used_and_user_name_is_resolved` تکمیل Username و نام کامل را بررسی می‌کند.

**نکات نگهداری:** تغییر ساختار فیلدهای کاربر Zabbix باید با این متد و تست Legacy هماهنگ شود.

### 6.5. `get_history(params=None)`

**هدف و مسئولیت:** نقطه ورود عمومی برای تولید تاریخچه هشدار، شامل داده Event، فیلترها، وضعیت ACK و هویت تأییدکننده.

**محل فراخوانی:** GET `/api/alerts/history` در `interfaces/http/routes/notifications.py`؛ تست واحد نیز مستقیم فراخوانی می‌کند.

**ورودی‌ها:**

| پارامتر | پیش‌فرض | قرارداد |
|---|---|---|
| `params` | `None` | دیکشنری فیلترها؛ مقدار None/False به دیکشنری خالی تبدیل می‌شود |
| `vehicle_id` | خالی | در صورت مقداردهی باید تماماً رقمی باشد |
| `alert_type` | خالی | در صورت مقداردهی باید کلید دقیق `ALERT_KEYS` باشد |
| `from` | خالی | زمان شروع؛ با `_parse_time` تبدیل می‌شود |
| `to` | خالی | زمان پایان؛ با `_parse_time` تبدیل می‌شود |

خود سرویس پارامترهای اضافی را صریحاً رد نمی‌کند؛ محدودسازی پارامترهای HTTP در Route انجام می‌شود.

**وابستگی‌ها و منابع:** HostRepository، TriggerRepository، EventRepository، AuditRepository، فایل Legacy، متدهای کمکی کلاس و ثابت‌های سیاست هشدار.

**جریان اجرای واقعی:**

1. پارامترها دریافت و فیلترهای خودرو و نوع هشدار Trim می‌شوند؛ `from` و `to` به timestamp تبدیل می‌شوند.
2. شناسه خودرو غیرخالی باید رقمی و نوع هشدار غیرخالی باید دقیقاً در `ALERT_KEYS` باشد؛ در غیر این صورت `ValueError`.
3. Hostها با `get_hosts_by_group()` دریافت می‌شوند. نگاشت `hostid -> host` و گزینه‌های خودرو با `value=host` و `label=name` ساخته می‌شود.
4. Triggerها با `get_fleet_alert_triggers(list(host_by_id.keys()))` دریافت و نگاشت `triggerid -> (host_id, alert_type)` ساخته می‌شود.
5. اگر Triggerی وجود نداشته باشد، پاسخ شامل `rows=[]`، گزینه‌های خودرو و `generated_at` بازمی‌گردد؛ Event و Audit در این مسیر خوانده نمی‌شوند.
6. Eventها با `get_events(trigger_ids, limit=10000, include_resolved=False)` دریافت می‌شوند.
7. فایل Legacy خوانده می‌شود. سپس تمام رکوردهای Audit جدید با `list_records()` خوانده می‌شوند؛ فقط رکوردهای `action == "alert_acknowledgement"` و دارای Event ID وارد نگاشت می‌شوند. مقدار Audit جدید برای Event ID یکسان، Legacy را جایگزین می‌کند.
8. برای هر Event، `objectid` به Trigger map وصل می‌شود؛ Event فاقد Trigger یا Host متناظر کنار گذاشته می‌شود.
9. شناسه خودرو از `host` و زمان رخداد از `clock` استخراج می‌شود. فیلتر خودرو، نوع هشدار و بازه زمانی روی زمان وقوع Event اعمال می‌شوند؛ مرزهای بازه شامل هستند.
10. از `acknowledges` فقط رکوردهایی که `int(action) & 1` غیرصفر است انتخاب می‌شوند؛ Action غیرقابل تبدیل نادیده گرفته می‌شود. از میان آن‌ها بیشترین `clock` انتخاب می‌شود.
11. اطلاعات Audit با Event ID تطبیق داده می‌شود. `acknowledged_by` ابتدا از `userid` در Audit و در نبود آن از User ID ACK انتخاب‌شده Zabbix گرفته می‌شود. Username و Name از Audit استخراج می‌شوند.
12. اگر ACK وجود داشته باشد و User ID مشخص باشد اما Username در Audit خالی باشد، User ID برای lookup جمع‌آوری می‌شود.
13. ردیف Event ساخته می‌شود. فیلد `acknowledged` فقط از وجود ACK دارای بیت Action موردنظر تعیین می‌شود، نه صرفاً وجود Audit.
14. اگر User IDهای نیازمند lookup وجود داشته باشند، `get_users(sorted(user_ids))` فراخوانی و خروجی با `_acknowledgement_user_info` تبدیل می‌شود. هر Exception در lookup گرفته می‌شود و گزارش با اطلاعات هویتی ناقص ادامه می‌یابد.
15. برای ردیف ACKنشده، `acknowledged_by_name="—"` قرار می‌گیرد. برای ACKشده، Username و Name خالی از lookup تکمیل می‌شوند. نام نمایشی به‌ترتیب از نام کامل، Username، `شناسه <userid>` یا `نامشخص` ساخته می‌شود.
16. پاسخ نهایی با `rows`، `vehicle_options` و `generated_at=int(clock())` برگردانده می‌شود.

**خروجی و نتیجه:**

ساختار سطح بالا:

```json
{
  "rows": [
    {
      "eventid": "100",
      "vehicle_id": "1050",
      "vehicle_name": "Vehicle 1050",
      "alert_type": "reboot",
      "alert_label": "هشدار ON/OFF",
      "occurrence_time": 1795500000,
      "acknowledged": true,
      "acknowledgement_time": 1795500030,
      "acknowledged_by": "4",
      "acknowledged_by_username": "admin",
      "acknowledged_by_name": "Zabbix Administrator",
      "status": "acknowledged"
    }
  ],
  "vehicle_options": [{"value": "1050", "label": "Vehicle 1050"}],
  "generated_at": 1795600000
}
```

معنای فیلدهای ردیف:

| فیلد | معنا |
|---|---|
| `eventid` | شناسه Event در Zabbix |
| `vehicle_id` | نام فنی Host به‌عنوان شناسه خودرو |
| `vehicle_name` | نام نمایشی Host |
| `alert_type` | کلید نوع هشدار |
| `alert_label` | برچسب فارسی |
| `occurrence_time` | Unix timestamp رخداد |
| `acknowledged` | وجود ACK با بیت Action مربوط به ACK |
| `acknowledgement_time` | زمان جدیدترین ACK معتبر یا None |
| `acknowledged_by` | User ID؛ Audit در صورت وجود اولویت دارد |
| `acknowledged_by_username` | Username از Audit یا User lookup |
| `acknowledged_by_name` | نام نمایشی؛ برای رخداد ACKنشده `—` |
| `status` | `acknowledged` یا `unacknowledged` |

`vehicle_options` مستقل از فیلتر خودرو ساخته می‌شود. `generated_at` زمان ساعت تزریق‌شده بر حسب Unix timestamp است.

**آثار جانبی:** خواندن Zabbix، Audit جدید و فایل Legacy؛ هیچ داده‌ای تغییر نمی‌کند. در صورت نیاز یک درخواست User lookup نیز انجام می‌شود.

**خطاها و شرایط مرزی:**
- شناسه خودرو غیررقمی، نوع هشدار ناشناخته یا تاریخ نامعتبر با `ValueError` رد می‌شود.
- خطاهای Host، Trigger، Event و `audit_repository.list_records` گرفته نمی‌شوند و به Route می‌رسند.
- خطای خواندن Legacy به دیکشنری خالی تبدیل می‌شود.
- خطای User lookup گرفته می‌شود و گزارش بدون تکمیل اطلاعات نام ادامه می‌یابد.
- Event بدون Trigger یا Host متناظر نادیده گرفته می‌شود.
- Eventهای حل‌شده درخواست نمی‌شوند؛ این سرویس تاریخچه کامل رخدادهای حل‌شده را ارائه نمی‌کند.
- سقف Event دریافتی 10000 است و صفحه‌بندی در این سرویس وجود ندارد.
- ردیف‌ها در این سرویس مرتب‌سازی نهایی نمی‌شوند؛ ترتیب تابع Repository است.
- فیلتر بازه روی زمان وقوع Event است، نه زمان ACK.
- Audit به‌تنهایی Event را ACKشده نمی‌کند.
- اگر Audit برای Event شناسه کاربر داشته باشد، همان مقدار بر User ID آخرین ACK زبیکس اولویت دارد.

**نحوه استفاده:**
```python
result = service.get_history({
    "vehicle_id": "1050",
    "alert_type": "reboot",
    "from": "1795500000",
    "to": "1795600000",
})
```

**آزمون‌ها:** `tests/unit/test_alerts_history_service.py` سناریوهای نبود Trigger، ردیف ACKنشده، انتخاب جدیدترین ACK، اولویت Audit جدید، Legacy و User lookup، فیلتر خودرو/نوع/زمان، ورودی نامعتبر و Timezone تهران را پوشش می‌دهد. تست HTTP مرتبط در `tests/unit/test_http_notifications.py` قرار دارد.

**نکات نگهداری:** شکل ردیف خروجی قرارداد API است. تغییر Action، اولویت منابع هویت، سقف Event، وضعیت resolved یا Timezone باید با Repository، Route، مصرف‌کننده و تست‌ها هماهنگ شود.

## 7. قواعد ترکیب هویت و تشخیص ACK

### 7.1. تشخیص ACK

شرط واقعی تشخیص ACK:

```python
int(acknowledgement.get("action") or 0) & 1
```

فقط رکوردهایی که بیت اول Action آن‌ها فعال باشد در نظر گرفته می‌شوند. در صورت وجود چند ACK معتبر، رکورد دارای بیشترین `clock` انتخاب می‌شود.

### 7.2. اولویت منابع هویت

| داده | اولویت |
|---|---|
| User ID | Audit جدید/Legacy؛ در نبود آن ACK انتخاب‌شده Zabbix |
| Username | Audit؛ در نبود آن Zabbix User lookup |
| نام نمایشی | Audit؛ سپس نام و نام خانوادگی Zabbix، Username یا شناسه |

Audit جدید فقط رکوردهای `action == "alert_acknowledgement"` با Event ID غیرخالی را وارد نگاشت می‌کند و برای Event ID یکسان بر Legacy اولویت دارد.

**نکته مهم:** وجود اطلاعات Audit به‌تنهایی به معنای ACK شدن Event نیست؛ `acknowledged` از داده ACK خود Event تعیین می‌شود.

## 8. تنظیمات و ملاحظات عملیاتی

### 8.1. فایل‌های داده

| مسیر | کاربرد | عملیات این سرویس |
|---|---|---|
| `/opt/zabbix-monitoring/dashboard/alert_acknowledgements.json` | Audit قدیمی | فقط خواندن |
| `run/acknowledgement_audit.jsonl` | Audit جدید تأیید هشدار | فقط `list_records` از طریق Repository |

مسیر Audit جدید در Container از `PROJECT_ROOT` ساخته می‌شود. مسیر Legacy ثابت پیش‌فرض ماژول است و از طریق سازنده قابل جایگزینی است.

### 8.2. عملیات

- سرویس از طریق API تاریخچه فراخوانی می‌شود و نقطه اجرای مستقلی ندارد.
- سرویس فقط داده را می‌خواند و برای نمایش آماده می‌کند.
- نبود فایل Legacy مانع ادامه گزارش نیست.
- خطای User lookup مانع ارائه کل گزارش نمی‌شود، اما ممکن است نام کاربر ناقص بماند.
- برای عیب‌یابی، پاسخ API، Event متناظر در Zabbix و سپس Audit جدید/Legacy بررسی شوند.
- پاک‌سازی یا اصلاح دستی Audit خارج از مسئولیت این سرویس است.

هیچ دستور نصب، Restart، اجرای Worker یا زمان‌بندی برای این کلاس تعریف نشده است.

## 9. خطاها و عیب‌یابی

| نشانه | رفتار واقعی | محل بررسی |
|---|---|---|
| HTTP 400 | پارامتر ناشناخته/تکراری یا تاریخ، خودرو و نوع هشدار نامعتبر | Query و `_parse_time` |
| HTTP 413 | Query بزرگ‌تر از 4096 نویسه | فراخواننده API |
| HTTP 500 | خطای Repository، Audit جدید یا پردازش پیش‌بینی‌نشده | لاگ سرور و نوع Exception |
| `rows` خالی | Trigger وجود ندارد یا Event منطبق برنگشته است | Host/Trigger و Eventهای فعال |
| نام کاربر ناقص | Audit نام ندارد و User lookup ناموفق/خالی بوده است | Audit و `EventRepository.get_users` |
| رخداد حل‌شده نمایش داده نمی‌شود | `include_resolved=False` | رفتار فعلی گزارش |
| بخشی از رخدادها غایب است | سقف 10000 یا فیلترها | EventRepository و پارامترها |
| زمان جابه‌جا است | تاریخ بدون Timezone با UTC+03:30 تفسیر شده | مقدار ورودی و Offset |
| Audit و وضعیت ACK متفاوت‌اند | Audit فقط هویت را تکمیل می‌کند؛ ACK از Event تشخیص داده می‌شود | `acknowledges` در Event |

## 10. امنیت و مرز اعتماد

- این سرویس احراز هویت انجام نمی‌دهد؛ کنترل هویت و اعتبار درخواست در لایه‌های بالاتر است.
- اطلاعات هویت از Audit و Zabbix خوانده می‌شود.
- سرویس Credential یا Token را در خروجی قرار نمی‌دهد.
- مجوز فایل‌های Legacy و Audit باید در سطح سیستم‌عامل و Repository محدود باشد.
- خطای Legacy به نبود داده آن منبع تنزل می‌یابد؛ خطای Audit جدید می‌تواند کل گزارش را متوقف کند.

## 11. تست‌ها و پوشش رفتار

تست مستقیم در `tests/unit/test_alerts_history_service.py` با `unittest`، `Mock`، دایرکتوری موقت و `AuditRepository` اجرا می‌شود.

| تست | رفتار |
|---|---|
| `test_empty_trigger_map_returns_vehicle_options` | پاسخ خالی و عدم فراخوانی Event Repository |
| `test_unacknowledged_event_has_legacy_row_shape` | ساختار ردیف ACKنشده |
| `test_latest_close_acknowledgement_is_selected` | انتخاب جدیدترین ACK معتبر و رد Action غیرمرتبط |
| `test_new_audit_record_provides_acknowledgement_identity` | اولویت Audit جدید |
| `test_legacy_audit_is_used_and_user_name_is_resolved` | استفاده از Legacy و تکمیل هویت از Zabbix |
| `test_vehicle_type_and_time_filters_are_applied` | فیلتر خودرو، نوع و زمان |
| `test_invalid_vehicle_and_alert_type_are_rejected` | رد فیلترهای نامعتبر |
| `test_invalid_date_is_rejected` | رد تاریخ نامعتبر |
| `test_naive_datetime_uses_tehran_timezone` | تفسیر تاریخ بدون Timezone با UTC+03:30 |

تست HTTP در `tests/unit/test_http_notifications.py` مسیر `/api/alerts/history` و قرارداد Route را پوشش می‌دهد. پوشش مستقل تمام شاخه‌های داخلی در فایل تست سرویس مشاهده نشده است.

## 12. راهنمای تغییر و نگهداری

پیش از تغییر این سرویس، این فایل‌ها بررسی شوند:

1. `app/core/container.py` — ساخت سرویس و مسیر Audit جدید.
2. `interfaces/http/routes/notifications.py` — مسیر API، پارامترها و مدیریت خطا.
3. `infrastructure/zabbix/repositories/host_repository.py` — فهرست Hostها.
4. `infrastructure/zabbix/repositories/trigger_repository.py` — نگاشت Trigger.
5. `infrastructure/zabbix/repositories/event_repository.py` — Event، ACK و User lookup.
6. `infrastructure/persistence/audit_repository.py` — خواندن JSONL.
7. `domain/alerts/policies.py` — کلیدها و برچسب‌های هشدار.
8. `tests/unit/test_alerts_history_service.py` و `tests/unit/test_http_notifications.py` — سازگاری رفتار.

قراردادهای حساس:
- تشخیص ACK بر اساس بیت Action است؛ وجود Audit کافی نیست.
- جدیدترین ACK معتبر بر اساس `clock` انتخاب می‌شود.
- Audit جدید برای Event ID یکسان بر Legacy اولویت دارد.
- Audit و Legacy در این سرویس فقط خوانده می‌شوند.
- بازه زمانی بر زمان رخداد Event اعمال می‌شود.
- Event حل‌شده در درخواست فعلی دریافت نمی‌شود.
- سقف 10000 و ترتیب دریافتی Repository بر خروجی اثر دارند.
- تغییر ساختار خروجی باید با مصرف‌کننده API هماهنگ شود.

## 13. تفکیک رفتار پیاده‌سازی‌شده، انتظار و پیشنهاد

### 13.1. رفتار پیاده‌سازی‌شده

دریافت Eventهای غیرحل‌شده تا سقف 10000، فیلتر خودرو/نوع/زمان، تشخیص ACK با Action، اولویت Audit جدید بر Legacy، User lookup برای تکمیل هویت و تولید ساختار خروجی در سورس فعلی وجود دارد.

### 13.2. رفتار مورد انتظار عملیاتی

Repositoryها باید به Zabbix دسترسی داشته باشند و فایل‌های Audit در مسیرهای تعیین‌شده قابل‌خواندن باشند. نبود Legacy به‌تنهایی نباید گزارش را متوقف کند؛ این رفتار در کد پیاده‌سازی شده است.

### 13.3. پیشنهادهای بهبود

- افزودن تست برای فایل Legacy خراب/غایب و JSON غیر‌دیکشنری.
- افزودن تست خطای `audit_repository.list_records` و خطای User lookup.
- افزودن تست برای چند رکورد Audit جدید با Event ID یکسان.
- بررسی نیاز به Eventهای حل‌شده و صفحه‌بندی به‌جای سقف ثابت 10000.
- بررسی نیاز به مرتب‌سازی صریح ردیف‌ها.
- ارزیابی سیاست Timezone در صورت نیاز به DST یا منطقه زمانی پویا.

این موارد پیشنهاد هستند و قابلیت موجود محسوب نمی‌شوند.

## 14. چک‌لیست کنترل کیفیت

- [x] مسیر سورس و مستند مشخص است.
- [x] جایگاه معماری و مسیر HTTP بررسی شده است.
- [x] وابستگی‌ها و قرارداد Repositoryها مستند شده‌اند.
- [x] ثابت‌ها و تمام متدهای کلاس پوشش داده شده‌اند.
- [x] ورودی، خروجی، آثار جانبی و خطاهای هر متد توضیح داده شده‌اند.
- [x] جریان ترکیب Event و منابع هویت ACK تشریح شده است.
- [x] تست‌های مستقیم و مسیر HTTP معرفی شده‌اند.
- [x] رفتار واقعی از نیاز عملیاتی و پیشنهادها تفکیک شده است.
- [x] اطلاعات محرمانه در مستند درج نشده است.
