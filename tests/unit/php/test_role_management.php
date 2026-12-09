<?php

require_once __DIR__.'/../../../deployment/zabbix_modules/fleet_dashboard/RoleManagement.php';

use Modules\FleetDashboard\RoleManagement;

function check($condition, string $message): void {
    if (!$condition) {
        fwrite(STDERR, "FAIL: ".$message.PHP_EOL);
        exit(1);
    }

    echo "PASS: ".$message.PHP_EOL;
}

class FakeRoleService {
    public $roles = [];
    public $calls = [];
    public $next_result = [];

    public function get(array $params) {
        $this->calls[] = ['get', $params];

        if (isset($params['roleids'])) {
            foreach ($this->roles as $role) {
                if ((string) $role['roleid'] === (string) $params['roleids'][0]) {
                    return [[
                        'roleid' => $role['roleid'],
                        'readonly' => $role['readonly'] ?? false
                    ]];
                }
            }

            return [];
        }

        return $this->roles;
    }

    public function create(array $roles) {
        $this->calls[] = ['create', $roles];
        return $this->next_result;
    }

    public function update(array $roles) {
        $this->calls[] = ['update', $roles];
        return $this->next_result;
    }

    public function delete(array $roleids) {
        $this->calls[] = ['delete', $roleids];
        return $this->next_result;
    }
}

// دریافت فهرست نقش‌ها
$service = new FakeRoleService();
$service->roles = [
    ['roleid' => '10', 'name' => 'Test role'],
    ['roleid' => '11', 'name' => 'Another role']
];

$manager = new RoleManagement($service);
$roles = $manager->getAll();

check(count($roles) === 2, 'getAll returns roles');
check(
    $service->calls[0][1]['sortorder'] === 'ASC',
    'getAll requests ascending role order'
);
check(
    $service->calls[0][1]['selectRules'] === 'extend',
    'getAll requests complete native role rules'
);

// ایجاد نقش
$service = new FakeRoleService();
$service->next_result = ['roleids' => ['20']];
$manager = new RoleManagement($service);

$result = $manager->create(['name' => 'Test role', 'type' => 1]);

check($result['roleids'][0] === '20', 'create returns Zabbix result');
check(
    $service->calls[0][1][0] === ['name' => 'Test role', 'type' => 1],
    'create sends role data unchanged'
);

// ویرایش نقش و حفظ قوانین قبلی
$service = new FakeRoleService();
$service->roles = [
    ['roleid' => '30', 'readonly' => false]
];
$manager = new RoleManagement($service);

$manager->update('30', ['name' => 'Renamed role']);

$update_call = $service->calls[1];
check($update_call[0] === 'update', 'update calls native update');
check(
    $update_call[1][0] === ['name' => 'Renamed role', 'roleid' => '30'],
    'update sends only changed fields and role ID'
);
check(
    !array_key_exists('rules', $update_call[1][0]),
    'update does not overwrite existing access rules'
);

// ارسال قواعد تغییرکرده بدون بازنویسی سایر بخش‌ها
$changed_rules = [
    'actions' => [
        ['name' => 'execute_scripts', 'status' => '0']
    ]
];

$manager->update('30', ['rules' => $changed_rules]);
$rules_call = $service->calls[3];

check(
    $rules_call[0] === 'update'
        && $rules_call[1][0] === [
            'rules' => $changed_rules,
            'roleid' => '30'
        ],
    'update forwards only explicitly changed native rules'
);

// جلوگیری از ویرایش نقش سیستمی
$service = new FakeRoleService();
$service->roles = [
    ['roleid' => '1', 'readonly' => true]
];
$manager = new RoleManagement($service);

try {
    $manager->update('1', ['name' => 'Forbidden']);
    check(false, 'system role update is rejected');
}
catch (RuntimeException $e) {
    check($e->getCode() === 403, 'system role update is rejected');
}

// جلوگیری از حذف نقش سیستمی
try {
    $manager->delete('1');
    check(false, 'system role deletion is rejected');
}
catch (RuntimeException $e) {
    check($e->getCode() === 403, 'system role deletion is rejected');
}

// نقش ناموجود
$service = new FakeRoleService();
$manager = new RoleManagement($service);

try {
    $manager->delete('999');
    check(false, 'missing role is rejected');
}
catch (RuntimeException $e) {
    check($e->getCode() === 404, 'missing role is rejected');
}

// حذف نقش عادی
$service = new FakeRoleService();
$service->roles = [
    ['roleid' => '40', 'readonly' => false]
];
$service->next_result = ['roleids' => ['40']];
$manager = new RoleManagement($service);

$result = $manager->delete('40');

check($result['roleids'][0] === '40', 'delete returns Zabbix result');

echo PHP_EOL."ALL ROLE MANAGEMENT TESTS PASSED".PHP_EOL;
