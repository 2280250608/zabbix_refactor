# قابلیت گزارش‌ها

این Feature مالک منطق گزارش‌های سامانه است و به لایه App یا Adapter خاصی وابسته نیست.

## Failure Trend

- `types/failure-trend.ts`: قرارداد TypeScript پاسخ گزارش روند
- `services/failure-trend-service.ts`: دریافت و اعتبارسنجی پاسخ API
- `hooks/useFailureTrend.ts`: مدیریت وضعیت دریافت، خطا و داده
- `components/FailureTrendPanel.tsx`: نمایش نمودار روند خرابی

API Client از بیرون به Feature تزریق می‌شود؛ بنابراین در محیط Standalone و Zabbix از یک پیاده‌سازی مشترک استفاده می‌شود.
