<?php declare(strict_types = 0);

/**
 * مسئولیت: کنترل دسترسی کاربران به ماژول Fleet Dashboard در Zabbix.
 *
 * وظایف:
 * - شناسایی ماژول fleet_dashboard
 * - بررسی فعال‌بودن دسترسی ماژول
 * - بررسی مجوز کاربر از طریق CWebUser
 * - تشخیص نقش اپراتور ناوگان
 *
 * وابستگی‌ها:
 * - ZBase
 * - API ماژول‌های Zabbix
 * - CWebUser
 *
 * محدودیت‌ها:
 * - این کلاس فقط کنترل دسترسی رابط Zabbix را انجام می‌دهد.
 * - احراز هویت نشست بر عهده خود Zabbix است.
 */

namespace Modules\FleetDashboard;

class Access {

    private static function getModule(): ?object {
        foreach (\ZBase::ModuleManager()->getModules() as $module) {
            if ($module->getId() === 'fleet_dashboard') {
                return $module;
            }
        }

        return null;
    }

    private static function getModuleId(): ?string {
        $modules = \API::getApiService('module')->get([
            'output' => ['moduleid'],
            'filter' => ['id' => 'fleet_dashboard']
        ], false);

        if (!is_array($modules) || count($modules) !== 1
                || empty($modules[0]['moduleid'])) {
            return null;
        }

        return (string) $modules[0]['moduleid'];
    }

    public static function hasAccess(): bool {
        $module = self::getModule();

        if ($module === null
                || $module->getOption('access_enabled', false) !== true) {
            return false;
        }

        $module_id = self::getModuleId();

        if ($module_id === null) {
            return false;
        }

        return \CWebUser::checkAccess('modules.module.'.$module_id);
    }

    public static function isOperator(): bool {
        $module = self::getModule();

        if ($module === null || empty(\CWebUser::$data['roleid'])) {
            return false;
        }

        $operator_role_id = $module->getOption('operator_roleid', null);
        $current_role_id = \CWebUser::$data['roleid'];

        if (!is_scalar($operator_role_id) || !is_scalar($current_role_id)) {
            return false;
        }

        return (string) $operator_role_id === (string) $current_role_id;
    }
}
