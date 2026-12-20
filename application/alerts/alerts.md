# مستند پوشه alerts

## 1. شناسنامه

| مشخصه | مقدار |
|---|---|
| مسیر پوشه | `application/alerts/` |
| مسیر این مستند | `application/alerts/alerts.md` |
| لایه معماری | Application |
| مسئولیت محوری | هماهنگی عملیات تأیید هشدار، گزارش تاریخچه هشدار و ارزیابی هشدارهای Reboot و Overnight |
| ورودی‌های اصلی | درخواست تأیید، پارامترهای گزارش، داده‌های Host و Trigger و Problem، نمونه Uptime و State قبلی |
| خروجی‌های اصلی | نتیجه ACK، ردیف‌های تاریخچه هشدار، خلاصه ارزیابی خودروها و Pendingهای کشف‌شده |
| زیرپوشه مستقیم | ندارد |

## 2. هدف و دلیل وجود پوشه

پوشه `application/alerts` سرویس‌های کاربردی مرتبط با چرخه عمر هشدارهای ناوگان را در یک محل نگهداری می‌کند.

این پوشه سه مسئولیت کاربردی مرتبط اما مستقل دارد:

1. **تأیید هشدار (Acknowledgement):** هماهنگی تأیید Event در Zabbix، ثبت قابل‌بازیابی عملیات، ثبت Audit و ارسال مقدار متناظر به Trapper.
2. **تاریخچه هشدار (History):** گردآوری Eventهای هشدار و اطلاعات تأییدکننده برای نمایش تاریخچه.
3. **ارزیابی Reboot و Overnight:** بررسی نمونه‌های Uptime خودرو و هماهنگی تشخیص Domain، نگهداری State و ثبت هشدارهای Pending.

این اجزا در یک حوزه مفهومی مشترک قرار دارند، اما یک سرویس واحد یا یک زنجیره اجباری اجرا نیستند. هرکدام ورودی، خروجی، وابستگی و نقطه مصرف متفاوتی دارند.

## 3. جایگاه در معماری

این پوشه در لایه Application قرار دارد؛ یعنی جریان کاربردی را هماهنگ می‌کند و جزئیات ارتباط با Zabbix، Trapper و فایل‌های پایدار را به اجزای دیگر می‌سپارد.

### 3.1. ارتباط با لایه Domain

- `application/alerts/acknowledgement_service.py` از `domain/alerts/policies.py` برای نگاشت نوع هشدار به Trapper key استفاده می‌کند.
- `application/alerts/history_service.py` از همان ماژول برای نگاشت نوع هشدار و برچسب نمایشی استفاده می‌کند.
- `application/alerts/reboot_service.py` تابع `evaluate_reboot_alerts` را از `domain/alerts/reboot_policy.py` فراخوانی می‌کند؛ منطق تشخیص Boot و Reboot در Domain قرار دارد.

### 3.2. ارتباط با Infrastructure

سرویس‌های این پوشه از Repositoryها و Adapterهای زیرساختی برای دریافت داده یا اعمال تغییر استفاده می‌کنند:

- Host، Trigger و Event از طریق Repositoryهای Zabbix.
- ارسال مقدار به Zabbix Trapper.
- ثبت Outbox و Audit در فایل‌های پایدار.
- خواندن و نوشتن State ارزیابی Reboot.
- دریافت نمونه Uptime از سرویس Application تجهیزات.

### 3.3. ارتباط با Interfaces

در مسیر HTTP فعلی:

- Handler اعلان‌ها درخواست POST تأیید را به `AlertAcknowledgementService` می‌دهد.
- همان Handler درخواست GET تاریخچه را به `AlertsHistoryService` می‌دهد.
- `RebootAlertService` در `build_http_services` فعلی ساخته یا به Handler تزریق نشده است؛ اتصال آن به Worker یا Entry Point اجرایی باید در اجزای مربوط به اجرای Reboot بررسی شود و نباید از وجود کلاس، اجرای خودکار آن را نتیجه گرفت.

## 4. فایل‌های مستقیم پوشه

| فایل | نوع | مسئولیت | مستند مستقل |
|---|---|---|---|
| `__init__.py` | Python package marker | مشخص کردن پوشه به‌عنوان Package؛ منطق اجرایی ندارد | به دلیل خالی و ساده بودن، مستند مستقل جداگانه ضروری نیست |
| `acknowledgement_service.py` | Application service | تأیید Eventهای هشدار، بازیابی عملیات مبهم، Outbox، Audit و Trapper | [مستند سرویس تأیید هشدار](acknowledgement_service.py.md) |
| `history_service.py` | Application service | گردآوری تاریخچه Eventها و هویت تأییدکننده با پشتیبانی از داده Audit جدید و Legacy | [مستند سرویس تاریخچه هشدار](history_service.py.md) |
| `reboot_service.py` | Application service | ارزیابی Reboot و Overnight بر مبنای Uptime، Problemهای فعال و State خودرو | [مستند سرویس ارزیابی Reboot](reboot_service.py.md) |

### 4.1. فایل‌های مستند موجود

سه فایل Markdown هم‌نام با سرویس‌ها در همین پوشه نگهداری می‌شوند. آن‌ها جزو فایل‌های اجرایی Python نیستند و برای شرح جزئیات امضاها، متدها، قراردادها و خطاهای هر سرویس به‌کار می‌روند.

این مستند پوشه، نمای معماری و ارتباط اجزا را ارائه می‌کند و جایگزین مستند مستقل هیچ‌یک از سرویس‌ها نیست.

### 4.2. زیرپوشه‌ها

در وضعیت فعلی، این پوشه زیرپوشه مستقیمی ندارد.

## 5. مسئولیت و مرز هر سرویس

### 5.1. `AlertAcknowledgementService`

این سرویس عملیات تأیید را برای یک خودرو و یک نوع هشدار هماهنگ می‌کند. ابتدا ورودی و Actor را اعتبارسنجی می‌کند، Host و Trigger متناظر را پیدا می‌کند، Problemهای فعال و سوابق Outbox را بررسی می‌کند و سپس فقط Eventهای جدید را برای ACK می‌فرستد.

Outbox پیش از درخواست تغییردهنده ثبت می‌شود تا در صورت قطع ارتباط یا پاسخ مبهم امکان Reconciliation وجود داشته باشد. پس از تأیید ACK، Audit ثبت و مقدار متناظر از طریق Trapper ارسال می‌شود. Pendingهای Trapper می‌توانند در فراخوانی بعدی پیگیری شوند، بدون اینکه ACK دوباره انجام شود.

این سرویس گزارش تاریخچه را تولید نمی‌کند و مسئول تشخیص Reboot از Uptime نیست.

### 5.2. `AlertsHistoryService`

این سرویس Hostهای گروه ناوگان، Triggerهای هشدار و Eventهای مرتبط را دریافت می‌کند و آن‌ها را به ردیف‌های تاریخچه تبدیل می‌کند. فیلترهای خودرو، نوع هشدار و بازه زمانی در همین سرویس اعمال می‌شوند.

برای تعیین هویت تأییدکننده، رکوردهای Audit جدید بر اطلاعات Legacy متناظر با همان Event اولویت دارند. در صورت نیاز، اطلاعات کاربران Zabbix برای تکمیل نام کاربری یا نام نمایشی دریافت می‌شود.

این سرویس Event را ACK نمی‌کند، Outbox را تغییر نمی‌دهد و اعلان ارسال نمی‌کند.

### 5.3. `RebootAlertService`

این سرویس برای خودروهای فعال، Host و Triggerهای Reboot و Overnight را پیدا می‌کند، Problemهای فعال را از Zabbix می‌خواند، نمونه Uptime را دریافت می‌کند و ارزیابی را به `evaluate_reboot_alerts` در Domain واگذار می‌کند.

برای نمونه تازه، Markerهای قبلی را حفظ و هشدارهای تازه را با Pendingهای قبلی ادغام می‌کند و در صورت تغییر State آن را ذخیره می‌کند. نمونه غیرتازه نباید State پایدار را به‌روزرسانی کند.

این سرویس ACK انجام نمی‌دهد و پیام Bale یا Trapper نمی‌فرستد. Pending در اینجا به معنی هشدار کشف‌شده برای پیگیری بعدی است، نه ارسال موفق پیام.

## 6. جریان‌های اصلی عملیات

### 6.1. تأیید هشدار از HTTP

نقطه ورود HTTP در `interfaces/http/routes/notifications.py` قرار دارد. مسیر فعلی تأیید `POST /api/reboot-alert/ack` است.

```mermaid
flowchart TD
    A[HTTP POST /api/reboot-alert/ack] --> B[NotificationHandler]
    B --> C[Validate body and user identity]
    C --> D[AlertAcknowledgementService]
    D --> E[Host and Trigger repositories]
    D --> F[EventRepository: active Problems]
    D --> G[Outbox: persist intent]
    G --> H[Zabbix Event ACK]
    H --> I[Audit]
    I --> J[Trapper dispatch]
    J --> K[JSON response]
```

Handler ورودی HTTP و هویت دریافت‌شده از Headerها را کنترل می‌کند. خود سرویس نیز قرارداد خودرو، نوع هشدار و Actor را اعتبارسنجی می‌کند. خطاهای اعتبارسنجی و خطاهای داخلی در مرز HTTP به پاسخ JSON مناسب تبدیل می‌شوند.

### 6.2. دریافت تاریخچه هشدار از HTTP

مسیر فعلی تاریخچه `GET /api/alerts/history` است. Handler پارامترهای مجاز و تکراری نبودن آن‌ها را کنترل می‌کند و سپس `get_history(params)` را فراخوانی می‌کند.

```mermaid
flowchart TD
    A[HTTP GET /api/alerts/history] --> B[Parse and validate query]
    B --> C[AlertsHistoryService.get_history]
    C --> D[HostRepository]
    C --> E[TriggerRepository]
    C --> F[EventRepository: Events and Users]
    C --> G[New Audit records + Legacy JSON]
    D --> H[Build history rows]
    E --> H
    F --> H
    G --> H
    H --> I[JSON response]
```

خروجی شامل `rows`، `vehicle_options` و `generated_at` است. جزئیات فیلدهای هر ردیف و قواعد انتخاب ACK در مستند `history_service.py.md` آمده است.

### 6.3. ارزیابی Reboot و Overnight

`RebootAlertService.run_once()` یک چرخه ارزیابی را اجرا می‌کند. این چرخه از فهرست خودروهای فعال آغاز می‌شود، Hostهای معتبر را نگه می‌دارد، Triggerها و Problemهای فعال را می‌گیرد و سپس برای هر خودرو State و Uptime را به Domain policy می‌دهد.

```mermaid
flowchart TD
    A[External caller] --> B[RebootAlertService.run_once]
    B --> C[Active vehicle Hosts]
    C --> D[Reboot and Overnight Triggers]
    D --> E[Active Zabbix Problems]
    E --> F[Previous vehicle State]
    F --> G[Router Uptime]
    G --> H[evaluate_reboot_alerts]
    H --> I[Preserve markers and merge Pending]
    I --> J[Save changed fresh State]
    J --> K[Return per-vehicle results]
```

در کد این سرویس، نقطه شروع بیرونی باید صریحاً آن را فراخوانی کند. زمان‌بندی یا اجرای خودکار از خود این پوشه قابل استنتاج نیست.

## 7. وابستگی‌های بین‌پوشه‌ای

| مسیر | نقش در این پوشه | نوع ارتباط |
|---|---|---|
| `domain/alerts/policies.py` | نگاشت نوع هشدار به کلید Trapper و برچسب نمایشی | مستقیم |
| `domain/alerts/reboot_policy.py` | تصمیم دامنه‌ای درباره Reboot و Overnight | مستقیم |
| `application/equipment/uptime_service.py` | دریافت نمونه Uptime روتر | مستقیم از `reboot_service.py` |
| `infrastructure/zabbix/repositories/host_repository.py` | یافتن Hostها و خودروهای ناوگان | مستقیم یا از طریق Container |
| `infrastructure/zabbix/repositories/trigger_repository.py` | دریافت Triggerهای هشدار | مستقیم یا از طریق Container |
| `infrastructure/zabbix/repositories/event_repository.py` | خواندن Problem/Event و انجام ACK | مستقیم یا از طریق Container |
| `infrastructure/zabbix/trapper_sender.py` | ارسال مقدار ACK به Trapper | تزریق‌شده به سرویس تأیید |
| `infrastructure/persistence/acknowledgement_outbox_repository.py` | ثبت و بازیابی عملیات ACK | تزریق‌شده به سرویس تأیید |
| `infrastructure/persistence/acknowledgement_audit.py` | ثبت Audit عملیات ACK | از طریق Adapter و Container |
| `infrastructure/persistence/audit_repository.py` | ذخیره Audit جدید و خواندن رکوردها | تزریق‌شده به سرویس‌های تأیید و تاریخچه |
| `infrastructure/persistence/reboot_alert_state_repository.py` | ذخیره State ارزیابی Reboot | پیش‌فرض یا تزریق‌شده به سرویس Reboot |

## 8. ساخت سرویس‌ها و نقاط اتصال

### 8.1. Container

در `app/core/container.py`:

- `build_acknowledgement_service` وابستگی‌های Zabbix، Outbox، Audit و Trapper را می‌سازد و به `AlertAcknowledgementService` تزریق می‌کند.
- `build_http_services` سرویس تأیید و `AlertsHistoryService` را می‌سازد و در Tuple خروجی قرار می‌دهد.
- `AlertsHistoryService` با HostRepository، TriggerRepository، EventRepository و AuditRepository ساخته می‌شود.
- `RebootAlertService` در این Container ساخته نمی‌شود.

### 8.2. HTTP Handler

در `interfaces/http/app.py`، سرویس‌های ساخته‌شده از Container به Handler داده می‌شوند. Handler مربوط به اعلان‌ها، سرویس تأیید و تاریخچه را به مسیرهای مربوطه متصل می‌کند.

نام‌گذاری و ترتیب اعضای Tuple خروجی `build_http_services` با محل بازکردن آن در HTTP App یک قرارداد داخلی است؛ تغییر آن باید در هر دو محل هماهنگ انجام شود.

### 8.3. مرز اتصال Reboot

وجود `RebootAlertService` و تست واحد آن به‌تنهایی نشان نمی‌دهد که چرخه آن در محیط عملیاتی اجرا می‌شود. برای تعیین مصرف‌کننده واقعی باید Worker، Dispatcher یا Entry Pointهای بیرون از این پوشه بررسی شوند. این مستند درباره زمان‌بندی، اجرای سرویس یا ارسال Pendingها ادعای تأییدنشده نمی‌کند.

## 9. تست‌ها و اعتبارسنجی

تست‌های مستقیم و مرتبط در `tests/unit` قرار دارند:

| فایل تست | حوزه پوشش |
|---|---|
| `test_acknowledgement_service.py` | اعتبارسنجی ورودی و Actor، ACK موفق، ACK ناقص یا مبهم، بازیابی از Event history، جلوگیری از ACK تکراری، Retry مستقل Trapper و خطای Audit |
| `test_alerts_history_service.py` | تاریخچه خالی، شکل ردیف، انتخاب آخرین Close ACK، اولویت Audit جدید، سازگاری Legacy، فیلترها و تاریخ نامعتبر |
| `test_reboot_alert_service.py` | مقداردهی اولیه State، Pending، حفظ Pending در چرخه بعد، Problem فعال، عدم استنتاج Active از State محلی و Uptime قدیمی |
| `test_http_notifications.py` | اعتبارسنجی و پاسخ HTTP برای عملیات تأیید و مسیرهای مرتبط Handler |

تست‌های مکمل خارج از سرویس‌های مستقیم نیز وجود دارند:

- `test_acknowledgement_outbox_repository.py` برای Persistence و وضعیت‌های Outbox.
- `test_reboot_alert_state_repository.py` برای ذخیره State خودرو.
- `test_reboot_policy.py` برای قواعد Domain تشخیص Reboot.
- `test_reboot_alert_dispatcher.py` و `test_reboot_alert_dispatcher_persistence.py` برای Dispatcher و تعامل آن با Pending/State.
- `test_reboot_alert_worker.py` برای Worker مرتبط با چرخه Reboot.

این مستند وجود این تست‌ها را ثبت می‌کند؛ نتیجه اجرای آن‌ها در زمان تهیه مستند ادعا نمی‌شود.

## 10. تنظیمات و ملاحظات عملیاتی

### 10.1. مسیرهای پایدار شناخته‌شده

| منبع | مسیر پیش‌فرض/ساخته‌شده | مسئول |
|---|---|---|
| Outbox تأیید هشدار | `run/acknowledgement_outbox.json` زیر ریشه پروژه | Container و Outbox Repository |
| Audit تأیید | `run/acknowledgement_audit.jsonl` زیر ریشه پروژه | Container و Audit Repository |
| Legacy Audit تاریخچه | `/opt/zabbix-monitoring/dashboard/alert_acknowledgements.json` | پیش‌فرض `AlertsHistoryService` |
| State Reboot در سازنده پیش‌فرض سرویس | `run/router_reboot_alerts.json` | `RebootAlertStateRepository` |

در مسیر HTTP، Container مسیرهای Outbox و Audit را با `PROJECT_ROOT` مطلق می‌سازد. مسیر Legacy از مقدار پیش‌فرض سازنده تاریخچه می‌آید، مگر اینکه مسیر دیگری تزریق شود. مسیر State در سازنده پیش‌فرض `RebootAlertService` نسبی است؛ مسیر واقعی آن به Working Directory بستگی دارد.

### 10.2. تنظیمات HTTP

- تأیید هشدار از مسیر `POST /api/reboot-alert/ack` انجام می‌شود.
- تاریخچه هشدار از مسیر `GET /api/alerts/history` دریافت می‌شود.
- Handler برای Query تاریخچه فیلدهای `vehicle_id`، `alert_type`، `from` و `to` را می‌پذیرد.
- حداکثر طول Query تاریخچه در Handler برابر 4096 کاراکتر است.
- جزئیات احراز هویت و اعتبارسنجی Headerها در مستند Route مربوطه است؛ این پوشه مسئول احراز هویت نشست نیست.

### 10.3. اجرای عملیاتی

این پوشه فرمان CLI، فایل سرویس systemd یا زمان‌بندی مستقل تعریف نمی‌کند. برای عملیات HTTP، نقطه اجرا در `interfaces/http/app.py` و Container است. برای چرخه Reboot، Entry Point بیرونی باید جداگانه بررسی شود.

هیچ دستور Restart، نصب یا زمان‌بندی از روی فایل‌های این پوشه به‌تنهایی قابل استنتاج نیست.

## 11. خطاها و عیب‌یابی در سطح پوشه

| نشانه | مسیر بررسی |
|---|---|
| درخواست ACK با خطای اعتبارسنجی رد می‌شود | Handler در `interfaces/http/routes/notifications.py` و سپس اعتبارسنجی سرویس تأیید |
| ACK انجام شده اما Trapper ارسال نشده | وضعیت Event در Outbox و نتیجه Retry سرویس تأیید |
| Event در تاریخچه دیده نمی‌شود | نگاشت Host/Trigger، فیلترهای تاریخچه و محدوده Eventهای دریافتی |
| هویت تأییدکننده ناقص است | Audit جدید، داده Legacy و lookup کاربران در EventRepository |
| Reboot تازه تشخیص داده نمی‌شود | تازگی و ساختار Uptime، وجود Trigger/Problem و Domain policy |
| Pending باقی مانده است | این وضعیت به‌تنهایی ارسال موفق را اثبات نمی‌کند؛ مصرف‌کننده Dispatcher و State باید بررسی شوند |
| State Reboot تغییر نمی‌کند | مقدار `fresh`، خروجی `evaluation.changed` و مقایسه رکورد قبلی/جدید |
| خطای اجرای تاریخچه یا ACK در HTTP | پاسخ JSON، نوع خطا و Log/Trace مربوط به سرور؛ جزئیات داخلی نباید به کاربر افشا شود |

## 12. امنیت و مرز اعتماد

- سرویس‌های این پوشه جایگزین احراز هویت HTTP یا کنترل دسترسی نیستند.
- هویت کاربر در مسیر ACK از مرز HTTP دریافت و اعتبارسنجی می‌شود؛ سازوکار اعتماد به Headerها باید در کنترلر/لایه HTTP بررسی شود.
- عملیات ACK یک اثر تغییردهنده روی Zabbix دارد؛ Outbox برای ثبت قصد عملیات و جلوگیری از تکرار ناخواسته استفاده می‌شود.
- Audit و Outbox حاوی شناسه Event و اطلاعات Actor هستند و باید با مجوز فایل‌سیستم مناسب محافظت شوند.
- تاریخچه Legacy فقط خوانده می‌شود؛ این سرویس فایل Legacy را به‌روزرسانی نمی‌کند.
- State Reboot باید در برابر دسترسی یا تغییر غیرمجاز فایل‌سیستم محافظت شود.
- Token، Password یا اطلاعات محرمانه نباید در مستندات یا خروجی‌های تشخیصی ثبت شوند.

## 13. راهنمای توسعه و نگهداری

پیش از تغییر هر سرویس، مستند مستقل همان فایل و تست‌های متناظر را مطالعه کنید:

1. [تأیید هشدار](acknowledgement_service.py.md)
2. [تاریخچه هشدار](history_service.py.md)
3. [ارزیابی Reboot و Overnight](reboot_service.py.md)

برای تغییرات بین‌لایه‌ای، این اجزا نیز باید بررسی شوند:

- `app/core/container.py` برای ساخت و تزریق وابستگی‌ها.
- `interfaces/http/routes/notifications.py` و `interfaces/http/app.py` برای قرارداد HTTP و اتصال سرویس‌ها.
- `domain/alerts/policies.py` و `domain/alerts/reboot_policy.py` برای قواعد دامنه‌ای.
- Repositoryهای Zabbix و Persistence برای قرارداد داده و آثار جانبی.
- تست‌های مستقیم و مکمل جدول بخش 9.

قراردادهای حساس:

- کلیدهای نوع هشدار باید با `ALERT_KEYS` و Trigger map سازگار بمانند.
- Event ID و Trigger ID در مسیر ACK باید به‌صورت یکنواخت و قابل مقایسه استفاده شوند.
- تغییر Outbox statusها باید با منطق بازیابی و تست‌های Outbox هماهنگ باشد.
- تغییر ساختار Audit باید هم تولیدکننده و هم مصرف‌کننده تاریخچه را پوشش دهد.
- تغییر شکل State یا Pending باید با Domain policy، State Repository و Dispatcher هماهنگ باشد.
- تغییر Tuple خروجی Container باید در تمام مصرف‌کنندگان آن اعمال شود.
- اتصال یا زمان‌بندی Reboot نباید صرفاً از نام سرویس حدس زده شود؛ Entry Point واقعی باید پیدا و تست شود.

## 14. تفکیک رفتار موجود، انتظار و پیشنهاد بهبود

### 14.1. رفتار پیاده‌سازی‌شده

- سرویس تأیید هشدار با Outbox، Audit و Trapper هماهنگ است و در مسیر HTTP ساخته می‌شود.
- سرویس تاریخچه هشدار در مسیر HTTP ساخته و برای GET تاریخچه استفاده می‌شود.
- تاریخچه، Eventهای هشدار را با اطلاعات Audit جدید و Legacy ترکیب می‌کند.
- سرویس Reboot ارزیابی Uptime و مدیریت State/Pending را انجام می‌دهد.
- سرویس Reboot در Container فعلی HTTP ساخته نمی‌شود.
- تست‌های واحد برای سه سرویس و اجزای مکمل وجود دارند.

### 14.2. رفتار مورد انتظار عملیاتی

- تأیید هشدار باید از مسیر کنترل‌شده HTTP انجام شود تا هویت Actor و ورودی درخواست اعتبارسنجی شوند.
- تاریخچه باید بر اساس Eventهای Zabbix و Auditهای در دسترس ساخته شود.
- چرخه Reboot باید توسط Entry Point مشخصی اجرا شود و Pendingها توسط جزء مسئول ارسال پیگیری شوند.

این موارد قرارداد و انتظار معماری هستند؛ وجود آن‌ها در این پوشه به‌تنهایی اجرای زمان‌بندی‌شده یا ارسال خودکار را تضمین نمی‌کند.

### 14.3. پیشنهادهای بهبود

- مستند کردن Entry Point عملیاتی Reboot و زنجیره Worker/Dispatcher در سطح جریان عملیاتی مستقل.
- افزودن تست یکپارچه برای ساخت سرویس‌ها در Container و اتصال Routeها.
- افزودن تست‌های خطای Repository و خطاهای هم‌زمانی State/Outbox در صورت پشتیبانی از اجرای موازی.
- تعیین سیاست نگهداری و پاک‌سازی داده‌های Outbox، Audit و Legacy در مستندات Persistence مربوطه.
- ثبت نسخه و زمان آخرین بازبینی مستندات پوشه در صورت تصویب چنین قاعده‌ای در استاندارد.

این موارد پیشنهاد هستند و نباید به‌عنوان قابلیت موجود تلقی شوند.

## 15. چک‌لیست کنترل کیفیت

- [x] فهرست مستقیم پوشه از GitHub بررسی شده است.
- [x] هر سه سرویس Python و فایل Package marker بررسی شده‌اند.
- [x] مستندهای مستقل سه سرویس شناسایی شده‌اند.
- [x] استاندارد رسمی مستندسازی پوشه‌ها بررسی شده است.
- [x] جایگاه پوشه در معماری و وابستگی‌های بین‌لایه‌ای توضیح داده شده است.
- [x] جریان‌های HTTP تأیید و تاریخچه با Route و Container تطبیق داده شده‌اند.
- [x] مرز اتصال سرویس Reboot با مسیر HTTP صریح شده است.
- [x] تست‌های مستقیم و مکمل از فهرست واقعی مخزن استخراج شده‌اند.
- [x] مسیرهای پایدار و محدودیت‌های عملیاتی ثبت شده‌اند.
- [x] رفتار پیاده‌سازی‌شده از انتظار و پیشنهاد تفکیک شده است.
- [x] هیچ سورس، تنظیمات یا فایل دیگری در این تغییر ویرایش نشده است.
