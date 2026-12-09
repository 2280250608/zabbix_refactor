<?php declare(strict_types = 0);

/**
 * مسئولیت: اتصال ماژول Fleet Dashboard به چرخه رابط کاربری Zabbix.
 *
 * وظایف:
 * - بررسی دسترسی کاربر به ماژول
 * - افزودن گزینه ناوگان به منوی اصلی
 * - هدایت اپراتور به داشبورد ناوگان
 * - محدودسازی منوهای غیرضروری برای اپراتور
 *
 * وابستگی‌ها:
 * - Core\CModule
 * - CController
 * - Modules\FleetDashboard\Access
 *
 * محدودیت‌ها:
 * - این کلاس فقط رفتار رابط کاربری را مدیریت می‌کند.
 * - مجوزهای واقعی همچنان توسط Zabbix و Access کنترل می‌شوند.
 */

namespace Modules\FleetDashboard;

use Core\CModule as BaseModule;
use CController as CAction;

class Module extends BaseModule {

    public function onBeforeAction(CAction $action): void {
        if (!Access::hasAccess()) {
            return;
        }

        if (Access::isOperator()) {
            if (in_array(
                $action->getAction(),
                ['dashboard.view', 'dashboard.list'],
                true
            )) {
                redirect('zabbix.php?action=fleet.dashboard');
            }

            $menu = \ZBase::Component()->get('menu.main');

            if ($menu) {
                foreach (['Monitoring', 'Services', 'Inventory', 'Reports'] as $label) {
                    $menu->remove(_($label));
                }
            }
        }

        $menu = \ZBase::Component()->get('menu.main');

        if ($menu) {
            $menu->findOrAdd(_('ناوگان پیدو'))->setAction('fleet.dashboard');
        }
    }
}
