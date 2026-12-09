<?php declare(strict_types = 0);

/**
 * مسئولیت: نمایش پوسته رابط کاربری داشبورد ناوگان.
 * وظایف: بارگذاری رابط کاربری و تنظیم فضای نمایش داشبورد.
 * وابستگی‌ها: Actionهای fleet.dashboard و fleet.asset.
 * محدودیت: منطق تعاملی در فایل‌های assets قرار دارد.
 */

?>
<style>
html:has(#fleet-dashboard-frame),
body:has(#fleet-dashboard-frame) {
    height: 100% !important;
    min-height: 0 !important;
    overflow: hidden !important;
}

body:has(#fleet-dashboard-frame) {
    height: 100dvh !important;
}

body:has(#fleet-dashboard-frame) .wrapper > footer {
    display: none !important;
}

body:has(#fleet-dashboard-frame) > .wrapper {
    display: flex !important;
    flex: 1 1 auto !important;
    width: 100% !important;
    min-width: 0 !important;
    max-width: 100% !important;
    height: 100dvh !important;
    min-height: 0 !important;
    max-height: 100dvh !important;
    overflow: hidden !important;
    box-sizing: border-box !important;
}

#fleet-dashboard-frame {
    display: block;
    flex: 1 1 auto;
    width: 100%;
    min-width: 0;
    max-width: 100%;
    height: 100dvh;
    min-height: 0;
    max-height: 100dvh;
    margin: 0;
    border: 0;
}

@media (max-width: 800px) {
    html:has(#fleet-dashboard-frame),
    body:has(#fleet-dashboard-frame) {
        overflow: hidden !important;
    }
}
</style>

<iframe
    id="fleet-dashboard-frame"
    title="Fleet Dashboard"
    src="zabbix.php?action=fleet.asset&amp;file=index.html"
    loading="eager"
    scrolling="no">
</iframe>
