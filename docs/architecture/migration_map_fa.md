# نقشه مهاجرت پروژه Zabbix Fleet Monitoring 2

## ۱. هدف

ایجاد نسخه بازطراحی‌شده سامانه Zabbix Fleet Monitoring در مسیر:

`/opt/zabbix-monitoring-2`

پروژه مبدأ:

`/opt/zabbix-monitoring`

پروژه مبدأ تا پایان مهاجرت، آزمون و تأیید نهایی، مرجع عملیاتی باقی می‌ماند.

## ۲. قواعد مهاجرت

- هیچ فایل مبدأ حذف یا جابه‌جا نمی‌شود.
- هیچ فایل مقصد بدون بررسی قراردادها و وابستگی‌ها جایگزین نمی‌شود.
- فایل‌های Backup و نسخه‌های تاریخی حفظ می‌شوند.
- Secretها وارد سورس، مستندات یا گزارش‌ها نمی‌شوند.
- هر فایل Python باید در ابتدای خود مسئولیت، وظایف، وابستگی‌ها و محدودیت‌ها را توضیح دهد.
- هر قابلیت فقط یک پیاده‌سازی اصلی دارد.
- اجزای رابط کاربری مشترک هستند و دو محیط فقط Adapter مستقل دارند.
- Zabbix مرجع اصلی داده‌های Monitoring و دسترسی باقی می‌ماند.
- دستورات RouterOS فقط خواندنی هستند.
- مهاجرت مرحله‌ای، قابل آزمون و قابل بازگشت است.

## ۳. تصمیم معماری

سبک معماری: Modular Monolith

### لایه‌ها

- app: راه‌اندازی و هسته برنامه
- domain: مدل‌ها و قواعد کسب‌وکار
- application: سرویس‌ها و عملیات کاربردی
- infrastructure: ارتباط با Zabbix، اعلان‌ها، تنظیمات و ذخیره‌سازی
- interfaces: رابط HTTP و CLI
- workers: اجرای پردازش‌های پس‌زمینه
- frontend/shared: هسته مشترک رابط کاربری
- frontend/features: قابلیت‌های رابط کاربری
- frontend/adapters: اتصال به محیط مستقل و Zabbix
- deployment: نصب، سرویس‌ها و مهاجرت
- config: تنظیمات
- ابزارهای اجرایی و تشخیصی باید در جایگاه معماری مشخص و متناسب با مسئولیتشان پیاده‌سازی شوند؛ پوشه عمومی scripts در ساختار مقصد وجود ندارد.
- tests: آزمون‌ها
- docs: مستندات

## ۴. نقشه اولیه فایل‌های Python مبدأ

| فایل مبدأ | مقصد پیشنهادی | تصمیم |
|---|---|---|
| modules/zabbix_api.py | infrastructure/zabbix/client.py | بازطراحی و انتقال |
| modules/create_host.py | infrastructure/zabbix/repositories/host_repository.py | بازطراحی |
| create_vehicle.py | application/provisioning/ | بررسی و ادغام مسئولیت |
| vehicle_setup.py | application/provisioning/ | تبدیل به سرویس Provisioning |
| modules/camera_monitoring.py | application/provisioning/equipment/ | بررسی و انتقال |
| modules/nvr_monitoring.py | application/provisioning/equipment/ | بررسی و انتقال |
| modules/mikrotik_monitoring.py | application/provisioning/equipment/ | بررسی و انتقال |
| modules/vehicle_health_items.py | application/provisioning/health_items.py | بررسی و انتقال |
| modules/trigger_monitoring.py | application/provisioning/triggers.py | بررسی و انتقال |
| modules/health/health_config.py | infrastructure/configuration/health.py | یکپارچه‌سازی تنظیمات |
| modules/health/health_utils.py | application/health/ | تفکیک و بازطراحی |
| modules/health/health_evaluator.py | application/health/evaluator.py | بازطراحی |
| modules/health/router_health.py | application/health/evaluators/router.py | انتقال |
| modules/health/nvr_health.py | application/health/evaluators/nvr.py | انتقال |
| modules/health/camera_health.py | application/health/evaluators/camera.py | انتقال |
| modules/health/wifi_health.py | application/health/evaluators/wifi.py | انتقال |
| modules/health_monitoring.py | application/health/ | بررسی؛ احتمالاً حذف نقش واسط پس از مهاجرت |
| modules/health_runner.py | application/health/runner.py | بازطراحی |
| modules/health_sender.py | infrastructure/zabbix/health_sender.py | بازطراحی |
| vehicle_health_monitor.py | workers/health/periodic_worker.py | تبدیل به Worker |
| vehicle_health_event.py | workers/events/health_event_worker.py | تبدیل به Worker |
| modules/health_event_setup.py | deployment/ | انتقال ابزار راه‌اندازی رویداد |
| setup_health_events.py | deployment/ | بررسی و ادغام |
| modules/notifications/service.py | application/notifications/service.py | بازطراحی |
| modules/notifications/templates.py | application/notifications/templates.py | انتقال |
| modules/notifications/providers/bale.py | infrastructure/notifications/providers/bale.py | انتقال |
| dashboard/backend.py | interfaces/http/ و application/ | تفکیک چندمسئولیتی |
| dashboard/report.py | application/reports/ و interfaces/http/ | تفکیک چندمسئولیتی |
| create_crm_dashboard.py | application/provisioning/ | بررسی و انتقال |
| deployment/apply_access_policy.py | application/access/ و interfaces/cli/ | تفکیک |
| deployment/manage_module_access.py | application/access/ و interfaces/cli/ | تفکیک |
| deployment/validate_access_policy.py | application/access/validation/ | انتقال |
| deployment/validate_access_policy_v2.py | application/access/validation/ | تاریخی؛ عدم انتقال اجرایی |
| deployment/validate_access_policy_v3.py | application/access/validation/ | تاریخی؛ عدم انتقال اجرایی |
| deployment/validate_access_policy_multi.py | application/access/validation/ | نسخه اصلی نامزد؛ نیازمند تأیید |
| deployment/migrate_access_policy_to_multi_role.py | deployment/migrations/ | انتقال |
| deployment/discover_zabbix.py | — | هنوز منتقل نشده؛ در صورت نیاز، پیاده‌سازی آینده به‌صورت CLI مستقل بررسی شود |
| deployment/check_snmp_1050.py | — | انتقال اجرایی انجام نشده؛ نیازمند بررسی و تصمیم‌گیری مستقل در صورت نیاز |
| deployment/inspect_zabbix_access_paths.py | — | انتقال اجرایی انجام نشده؛ نیازمند بررسی و تصمیم‌گیری مستقل در صورت نیاز |
| deployment/setup_router_alerts.py | deployment/ | انتقال |
| deployment/install_fleet_dashboard_module.py | deployment/installers/ | بازطراحی |
| deployment/register_fleet_dashboard_module.py | deployment/installers/ | بررسی |
| docs/send_document_parts.py | — | انتقال اجرایی به مقصد انجام نشده؛ نیازمند بررسی مستقل |
| scripts/camera_snapshot_check.py | workers/camera_snapshot/ و interfaces/cli/camera_snapshot.py | اسکلت قدیمی؛ جایگزین‌شده با Worker مستقل و سرویس systemd |

## ۵. فایل‌های خاص

- modules/board_monitoring.py: فایل صفر بایت؛ حفظ و بررسی.
- modules/pos_monitoring.py: فایل صفر بایت؛ حفظ و بررسی.
- modules/health/__init__.py و modules/__init__.py: فایل‌های پکیج؛ فقط در صورت نیاز معماری جدید بازطراحی شوند.
- Backupها: در مبدأ حفظ شوند و وارد مسیر اجرایی مقصد نشوند.
- Logها: داده عملیاتی هستند و نباید به‌عنوان کد منتقل شوند.
- Lockها: در زمان اجرا ایجاد می‌شوند و جزو سورس نیستند.

## ۶. نقشه Frontend

### محیط مستقل

مبدأ:
`dashboard/frontend/`

فایل‌های اصلی:
- app.js
- index.html
- navigation.js
- styles.css

### ماژول Zabbix

مبدأ:
`deployment/zabbix_modules/fleet_dashboard/assets/`

فایل‌های اصلی:
- app.js
- index.html
- navigation.js
- styles.css
- components.js
- content.html

### تصمیم مقصد

- منطق مشترک فقط در frontend/shared پیاده‌سازی می‌شود.
- قابلیت‌های صفحات در frontend/features قرار می‌گیرند.
- تفاوت محیط مستقل و Zabbix فقط در frontend/adapters پیاده‌سازی می‌شود.
- تفاوت‌های دو نسخه فعلی باید پیش از ادغام مقایسه شوند.
- components.js و مسیر بارگذاری آن باید در طراحی نهایی حفظ و بررسی شود.
- فایل content.html تا تعیین کاربرد واقعی حذف یا نادیده گرفته نمی‌شود.

## ۷. نقشه PHP Module

مبدأ:
`deployment/zabbix_modules/fleet_dashboard/`

- Module.php: آداپتور ثبت و منوی ماژول
- Access.php: کنترل دسترسی
- actions/Api.php: Proxy API
- actions/Asset.php: ارائه فایل‌های Frontend
- actions/Dashboard.php: صفحه داشبورد
- views/fleet.dashboard.php: View ماژول
- manifest.json: مشخصات و تنظیمات ماژول

مقصد:
`deployment/zabbix_modules/fleet_dashboard/`

این بخش باید تا حد ممکن Thin Adapter باقی بماند.

## ۸. تنظیمات

- config/health_config.yaml: تنظیمات سلامت؛ انتقال با اعتبارسنجی Schema
- config/monitoring_config.json: انتقال امن؛ بدون افشای Secret
- config/triggers.json: بررسی و انتقال
- config/vehicles.txt: بررسی و انتقال داده
- config/bale_config.json: انتقال امن اطلاعات اتصال؛ عدم ثبت مقادیر محرمانه در مستندات
- deployment/access_policy.yaml: انتقال و اعتبارسنجی
- deployment/roles.yaml: انتقال و اعتبارسنجی
- deployment/users.yaml: انتقال امن؛ بررسی سیاست رمز عبور

## ۹. موارد مشکوک مبدأ

سه فایل با نام غیرعادی شناسایی شده‌اند:

- grep -nE ^[[:space:]]*(StartSNMPPollers|Include|LogType|LogFile)[[:space:]]*= \
- o grep -nEi zabbix_server|config|SNMP \
- tr \0

این فایل‌ها فعلاً حفظ می‌شوند، اما وارد پروژه مقصد نمی‌شوند.

## ۱۰. موارد نیازمند بررسی پیش از انتقال

- تفکیک دقیق dashboard/backend.py
- تفکیک دقیق dashboard/report.py
- مقایسه رفتار دو Frontend
- قراردادهای اجرایی External Checks
- زنجیره اجرای Health دوره‌ای و Event
- وضعیت واقعی Notification Automation
- سیاست نگهداری Notification Audit
- تنظیمات و Secret Provider
- سازگاری PHP Module و Zabbix 6.0
- تست دسترسی و امنیت Proxy API
- تست Idempotency و Drift در Provisioning
- وابستگی‌های Python و JavaScript

## ۱۱. ترتیب اجرای مهاجرت

1. تکمیل اسکلت و فهرست فایل‌های مقصد
2. ایجاد هسته Config و Logging
3. ایجاد Zabbix Client و Repositoryها
4. مهاجرت Health Domain و Application
5. مهاجرت Workerهای دوره‌ای و Event
6. مهاجرت Provisioning
7. مهاجرت Notification
8. طراحی و پیاده‌سازی Frontend مشترک
9. تفکیک Backend و Report
10. مهاجرت Access Policy
11. مهاجرت PHP Module و Deployment
12. آزمون یکپارچگی و پذیرش
13. انتقال عملیاتی پس از تأیید کامل

## ۱۲. وضعیت فعلی

- پروژه جدید ایجاد شده است.
- اسکلت اولیه پوشه‌ها ایجاد شده است.
- نقشه مهاجرت اولیه ثبت شده است.
- هنوز هیچ منطق اجرایی از پروژه مبدأ منتقل نشده است.
- پروژه مبدأ مرجع عملیاتی باقی می‌ماند.
