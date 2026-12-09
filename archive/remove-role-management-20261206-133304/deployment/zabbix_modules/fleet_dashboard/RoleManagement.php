<?php declare(strict_types = 0);

namespace Modules\FleetDashboard;

use RuntimeException;

/**
 * فقط خواندن نقش‌های Native در Zabbix.
 * تمام تغییرات نقش از رابط اصلی Zabbix انجام می‌شود.
 */
class RoleManagement {

    private $role_service;

    public function __construct($role_service) {
        $this->role_service = $role_service;
    }

    public function getAll(): array {
        $roles = $this->role_service->get([
            'output' => ['roleid', 'name', 'type', 'readonly'],
            'selectRules' => 'extend',
            'sortfield' => 'name',
            'sortorder' => 'ASC'
        ]);

        if (!is_array($roles)) {
            throw new RuntimeException('Invalid Zabbix role response');
        }

        return array_values($roles);
    }
}
