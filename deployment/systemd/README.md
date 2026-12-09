# مسئولیت: تعریف سرویس‌ها و پردازشگرهای systemd.
# وضعیت: اسکلت اولیه؛ محتوای نهایی در مراحل بعد تکمیل می‌شود.


## Fleet Camera Snapshot Worker

سرویس مستقل بررسی Snapshot دوربین‌ها:

- Unit: `fleet-camera-snapshot.service`
- Command: `python3 -m interfaces.cli.camera_snapshot`
- تنظیمات: `config/monitoring_config.json`
- اعتبارنامه: `config/camera_credentials.json`
- چرخه پیش‌فرض: مقدار `camera.snapshot_interval`
- فهرست خودروها: دریافت مجدد از Host Group در هر چرخه
- Itemها: Zabbix Trapper با کلید `camera_snapshot_available[IP]`

این سرویس مستقل از `fleet-health.service` است. افزودن یا حذف خودرو از
Host Group نیازی به Restart سرویس ندارد.

پس از بررسی مجوز فایل اعتبارنامه و اعتبارسنجی Unit، فعال‌سازی سرویس باید
به‌صورت جداگانه و با درخواست مدیر سامانه انجام شود.
