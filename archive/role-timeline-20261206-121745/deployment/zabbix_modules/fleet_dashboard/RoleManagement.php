<?php declare(strict_types = 0);

namespace Modules\FleetDashboard;

use RuntimeException;

/**
 * مدیریت نقش‌های Native در Zabbix.
 *
 * وابستگی به سرویس نقش از بیرون تزریق می‌شود تا تست مستقل ممکن باشد.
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

    public function create(array $data): array {
        return $this->role_service->create([$data]);
    }

    public function update(string $role_id, array $data): array {
        $this->assertEditable($role_id);

        // عمداً فقط فیلدهای تغییرکرده ارسال می‌شوند؛
        // قوانین دسترسی قبلی نقش حفظ می‌شوند.
        $data['roleid'] = $role_id;

        return $this->role_service->update([$data]);
    }

    public function delete(string $role_id): array {
        $this->assertEditable($role_id);

        return $this->role_service->delete([$role_id]);
    }

    private function assertEditable(string $role_id): void {
        $existing = $this->role_service->get([
            'output' => ['roleid', 'readonly'],
            'roleids' => [$role_id]
        ]);

        if (!is_array($existing) || count($existing) !== 1) {
            throw new RuntimeException('Role not found', 404);
        }

        if (!empty($existing[0]['readonly'])) {
            throw new RuntimeException('System roles cannot be modified', 403);
        }
    }
}
