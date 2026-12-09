<?php declare(strict_types = 0);

/**
 * مسئولیت: ارائه صفحه اصلی داشبورد ناوگان در Zabbix.
 * وظایف: کنترل دسترسی و آماده‌سازی پاسخ View داشبورد.
 * وابستگی‌ها: CController، CControllerResponseData و Access.
 * محدودیت: داده‌های داشبورد از طریق رابط API دریافت می‌شوند.
 */


namespace Modules\FleetDashboard\Actions;

use CController;
use CControllerResponseData;
use Modules\FleetDashboard\Access;

class Dashboard extends CController {

    protected function init() {
        $this->disableSIDValidation();
    }

    protected function checkInput() {
        return true;
    }

    protected function checkPermissions() {
        return Access::hasAccess();
    }

    protected function doAction() {
        $response = new CControllerResponseData([]);
        $response->setTitle(_('Fleet Dashboard'));
        $this->setResponse($response);
    }
}
