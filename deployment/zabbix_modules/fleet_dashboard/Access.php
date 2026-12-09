<?php declare(strict_types = 0);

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

    private static function getCurrentRoleType(): ?string {
        $role_id = \CWebUser::$data['roleid'] ?? null;

        if (!is_scalar($role_id) || (string) $role_id === '') {
            return null;
        }

        try {
            $roles = \API::getApiService('role')->get([
                'output' => ['roleid', 'type'],
                'roleids' => [(string) $role_id]
            ], false);
        }
        catch (\Throwable $e) {
            return null;
        }

        if (!is_array($roles) || count($roles) !== 1
                || !isset($roles[0]['type'])) {
            return null;
        }

        return (string) $roles[0]['type'];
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

        if (!is_scalar($operator_role_id)
                || !is_scalar($current_role_id)
                || (string) $operator_role_id === '') {
            return false;
        }

        return (string) $operator_role_id === (string) $current_role_id;
    }

    public static function isSuperAdmin(): bool {
        return self::getCurrentRoleType() === '3';
    }

    public static function canManageFleet(): bool {
        // اپراتور تحت هیچ شرایطی مجوز نوشتن ندارد.
        if (self::isOperator()) {
            return false;
        }

        // Super Admin مجوز کامل مدیریت ناوگان دارد.
        if (self::isSuperAdmin()) {
            return true;
        }

        $module = self::getModule();

        if ($module === null || empty(\CWebUser::$data['roleid'])) {
            return false;
        }

        $manager_role_id = $module->getOption('manager_roleid', null);
        $current_role_id = \CWebUser::$data['roleid'];

        if (!is_scalar($manager_role_id)
                || !is_scalar($current_role_id)
                || (string) $manager_role_id === '') {
            return false;
        }

        return (string) $manager_role_id === (string) $current_role_id;
    }
}
