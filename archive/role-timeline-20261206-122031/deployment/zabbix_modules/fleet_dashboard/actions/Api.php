<?php declare(strict_types = 0);

/**
 * مسئولیت: واسط ارتباطی احراز‌شده بین Zabbix و سرویس HTTP ناوگان.
 *
 * وظایف:
 * - پذیرش فقط مسیر مجاز تأیید هشدار
 * - محدودکردن عملیات به درخواست POST
 * - دریافت هویت کاربر از نشست معتبر Zabbix
 * - ارسال درخواست به سرویس محلی روی loopback
 * - انتقال پاسخ و کد وضعیت سرویس به Zabbix
 *
 * وابستگی‌ها:
 * - CController و CControllerResponseData
 * - CWebUser
 * - Modules\FleetDashboard\Access
 * - سرویس HTTP محلی روی 127.0.0.1:8765
 *
 * محدودیت‌ها:
 * - فقط مسیر /api/reboot-alert/ack پشتیبانی می‌شود.
 * - این کنترلر خودش عملیات ACK را اجرا نمی‌کند.
 * - اجرای ACK و ارسال Trapper بر عهده سرویس Python است.
 */

namespace Modules\FleetDashboard\Actions;

use CController;
use CControllerResponseData;
use CWebUser;
use Modules\FleetDashboard\Access;

require_once dirname(__DIR__).'/RoleManagement.php';

class Api extends CController {

    protected function init() {
        $this->disableSIDValidation();
    }

    protected function checkInput() {
        return $this->validateInput([
            'path' => 'required|string',
            'query' => 'string'
        ]);
    }

    protected function checkPermissions() {
        return Access::hasAccess();
    }

    private function respond(int $status, array $payload): void {
        http_response_code($status);
        header('Content-Type: application/json; charset=utf-8');
        header('Cache-Control: no-store');
        header('X-Content-Type-Options: nosniff');

        echo json_encode($payload, JSON_UNESCAPED_UNICODE);

        $this->setResponse(new CControllerResponseData([]));
    }


    private function emitBackendResponse($body, int $status): void {
        if ($body === false) {
            $this->respond(502, ['error' => 'Fleet backend unavailable']);
            return;
        }

        http_response_code($status);
        header('Content-Type: application/json; charset=utf-8');
        header('Cache-Control: no-store');
        header('X-Content-Type-Options: nosniff');

        echo $body;
        $this->setResponse(new CControllerResponseData([]));
    }

    private function proxyBackend(
        string $path,
        string $method,
        string $request_body = '',
        string $identity_headers = '',
        int $timeout = 20
    ): void {
        $headers = "Accept: application/json\r\n";

        if ($method === 'POST') {
            $headers .= "Content-Type: application/json\r\n";
        }

        $headers .= $identity_headers;

        $options = [
            'method' => $method,
            'timeout' => $timeout,
            'ignore_errors' => true,
            'header' => $headers
        ];

        if ($method === 'POST') {
            $options['content'] = $request_body;
        }

        $context = stream_context_create(['http' => $options]);
        $body = @file_get_contents(
            'http://127.0.0.1:8765'.$path,
            false,
            $context
        );

        $status = 502;

        if (isset($http_response_header) && is_array($http_response_header)) {
            foreach ($http_response_header as $header_line) {
                if (preg_match(
                    '/^HTTP\/\S+\s+(\d{3})/',
                    $header_line,
                    $matches
                )) {
                    $status = (int) $matches[1];
                    break;
                }
            }
        }

        if ($body === false) {
            $this->respond(502, ['error' => 'Fleet backend unavailable']);
            return;
        }

        /*
         * این قابلیت از سمت نشست معتبر Zabbix محاسبه می‌شود؛
         * Backend اجازه تعیین مجوز رابط کاربری را ندارد.
         */
        if ($method === 'GET' && $path === '/api/vehicles' && $status >= 200
                && $status < 300) {
            $payload = json_decode($body, true);

            if (!is_array($payload)) {
                $this->respond(502, ['error' => 'Invalid backend response']);
                return;
            }

            $payload['can_manage'] = Access::canManageFleet();
            $body = json_encode($payload, JSON_UNESCAPED_UNICODE);

            if ($body === false) {
                $this->respond(502, ['error' => 'Invalid backend response']);
                return;
            }
        }

        $this->emitBackendResponse($body, $status);
    }

    private function getIdentityHeaders(): ?string {
        $user_data = CWebUser::$data;
        $user_id = (string) ($user_data['userid'] ?? '');
        $username = (string) ($user_data['username'] ?? '');

        $full_name = trim(
            (string) ($user_data['name'] ?? '').' '.
            (string) ($user_data['surname'] ?? '')
        );

        if ($user_id === '' || !ctype_digit($user_id) || $username === ''
                || preg_match('/[\r\n]/', $username)) {
            return null;
        }

        return
            "X-Zabbix-User-ID: ".$user_id."\r\n".
            "X-Zabbix-Username: ".$username."\r\n".
            "X-Zabbix-User-Name: ".rawurlencode($full_name)."\r\n";
    }

    protected function doAction() {
        $path = $this->getInput('path', '');
        $method = $_SERVER['REQUEST_METHOD'] ?? '';

        /*
         * GET: گزارش‌ها و اطلاعات مدیریت خودرو.
         */
        if ($method === 'GET') {
            /*
             * فهرست نقش‌های بومی Zabbix.
             * تغییر نقش‌ها در مرحله بعد و فقط با مجوز Super Admin اضافه می‌شود.
             */
            if ($path === '/api/management/roles') {
                $query = $this->getInput('query', '');

                if (!is_string($query) || ($query !== '' && $query !== '?')) {
                    $this->respond(400, ['error' => 'Query parameters are not allowed']);
                    return;
                }

                try {
                    $role_manager = new \Modules\FleetDashboard\RoleManagement(
                        \API::getApiService('role')
                    );

                    $roles = $role_manager->getAll();

                    $this->respond(200, [
                        'roles' => $roles,
                        'can_manage_roles' => Access::isSuperAdmin()
                    ]);
                }
                catch (\Throwable $e) {
                    $this->respond(502, ['error' => 'Unable to retrieve Zabbix roles']);
                }

                return;
            }

            /*
             * دریافت جزئیات یک خودرو برای مودال مشترک.
             * فقط شناسه خودرو مجاز است؛ پارامتر اضافی یا تکراری رد می‌شود.
             */
            if ($path === '/api/vehicle') {
                $raw_query = $this->getInput('query', '');

                if (!is_string($raw_query) || strlen($raw_query) > 256) {
                    $this->respond(400, ['error' => 'Invalid vehicle query']);
                    return;
                }

                $raw_query = ltrim($raw_query, '?');
                $seen_keys = [];

                foreach (explode('&', $raw_query) as $part) {
                    if ($part === '') {
                        continue;
                    }

                    $separator = strpos($part, '=');
                    $raw_key = ($separator === false)
                        ? $part
                        : substr($part, 0, $separator);
                    $key = urldecode($raw_key);

                    if (isset($seen_keys[$key])) {
                        $this->respond(400, ['error' => 'Duplicate vehicle parameter']);
                        return;
                    }

                    $seen_keys[$key] = true;
                }

                parse_str($raw_query, $query_params);

                if (array_keys($query_params) !== ['id']
                        || !is_string($query_params['id'])
                        || !preg_match('/^[0-9]{3,4}$/', $query_params['id'])) {
                    $this->respond(400, ['error' => 'Invalid vehicle ID']);
                    return;
                }

                $vehicle_id = (int) $query_params['id'];

                if ($vehicle_id < 901 || $vehicle_id > 1154) {
                    $this->respond(400, ['error' => 'Vehicle ID out of range']);
                    return;
                }

                $backend_path = '/api/vehicle?'.http_build_query(
                    ['id' => (string) $vehicle_id],
                    '',
                    '&',
                    PHP_QUERY_RFC3986
                );

                $this->proxyBackend($backend_path, 'GET', '', '', 30);
                return;
            }

            if ($path === '/api/fleet' || $path === '/api/vehicles'
                    || $path === '/api/vehicles/report') {
                $query = $this->getInput('query', '');

                if (!is_string($query) || ($query !== '' && $query !== '?')) {
                    $this->respond(400, ['error' => 'Query parameters are not allowed']);
                    return;
                }

                $this->proxyBackend($path, 'GET', '', '', 30);
                return;
            }

            if ($path === '/api/report') {
                $raw_query = $this->getInput('query', '');

                if (!is_string($raw_query) || strlen($raw_query) > 4096) {
                    $this->respond(400, ['error' => 'Invalid report query']);
                    return;
                }

                $raw_query = ltrim($raw_query, '?');

                $seen_keys = [];
                foreach (explode('&', $raw_query) as $part) {
                    if ($part === '') {
                        continue;
                    }

                    $separator = strpos($part, '=');
                    $raw_key = ($separator === false)
                        ? $part
                        : substr($part, 0, $separator);

                    $key = urldecode($raw_key);

                    if (isset($seen_keys[$key])) {
                        $this->respond(400, [
                            'error' => 'Duplicate report parameter'
                        ]);
                        return;
                    }

                    $seen_keys[$key] = true;
                }

                parse_str($raw_query, $query_params);

                $allowed_params = [
                    'vehicle_id',
                    'from',
                    'to',
                    'equipment',
                    'status'
                ];

                if (array_diff(array_keys($query_params), $allowed_params)) {
                    $this->respond(400, ['error' => 'Unknown report parameter']);
                    return;
                }

                foreach ($query_params as $key => $value) {
                    if (!is_string($value) || strlen($value) > 128) {
                        $this->respond(400, ['error' => 'Invalid report parameter']);
                        return;
                    }
                }

                if (isset($query_params['vehicle_id'])
                        && $query_params['vehicle_id'] !== ''
                        && !ctype_digit($query_params['vehicle_id'])) {
                    $this->respond(400, ['error' => 'Invalid vehicle ID']);
                    return;
                }

                $encoded_query = http_build_query(
                    $query_params,
                    '',
                    '&',
                    PHP_QUERY_RFC3986
                );

                $url = 'http://127.0.0.1:8765/api/report';

                if ($encoded_query !== '') {
                    $url .= '?'.$encoded_query;
                }

                $context = stream_context_create([
                    'http' => [
                        'method' => 'GET',
                        'timeout' => 180,
                        'ignore_errors' => true,
                        'header' => "Accept: application/json\r\n"
                    ]
                ]);

                $body = @file_get_contents($url, false, $context);
                $status = 502;

                if (isset($http_response_header)
                        && is_array($http_response_header)) {
                    foreach ($http_response_header as $header_line) {
                        if (preg_match(
                            '/^HTTP\/\S+\s+(\d{3})/',
                            $header_line,
                            $matches
                        )) {
                            $status = (int) $matches[1];
                            break;
                        }
                    }
                }

                $this->emitBackendResponse($body, $status);
                return;
            }

            $this->respond(404, ['error' => 'Unknown API endpoint']);
            return;
        }

        /*
         * POST: تأیید هشدار یا افزودن خودرو.
         */
        if ($method === 'POST') {
            $is_role_create = ($path === '/api/management/roles');
            $is_role_update = preg_match(
                '~^/api/management/roles/([1-9][0-9]*)$~',
                $path,
                $role_matches
            ) === 1;

            if ($is_role_create || $is_role_update) {
                if (!Access::isSuperAdmin()) {
                    $this->respond(403, ['error' => 'Super administrator permission required']);
                    return;
                }

                $request_body = file_get_contents('php://input');
                if ($request_body === false || strlen($request_body) < 1
                        || strlen($request_body) > 16384) {
                    $this->respond(400, ['error' => 'Invalid request body']);
                    return;
                }

                $payload = json_decode($request_body, true);
                if (!is_array($payload) || json_last_error() !== JSON_ERROR_NONE) {
                    $this->respond(400, ['error' => 'Invalid JSON body']);
                    return;
                }

                if (!$payload || array_diff(array_keys($payload), ['name', 'type', 'rules'])) {
                    $this->respond(400, ['error' => 'Invalid role fields']);
                    return;
                }

                $role_data = [];

                if (array_key_exists('name', $payload)) {
                    if (!is_string($payload['name'])) {
                        $this->respond(400, ['error' => 'Invalid role name']);
                        return;
                    }

                    $name = trim($payload['name']);
                    if ($name === '' || strlen($name) > 255) {
                        $this->respond(400, ['error' => 'Role name must contain 1 to 255 bytes']);
                        return;
                    }

                    $role_data['name'] = $name;
                }

                if (array_key_exists('type', $payload)) {
                    if (!is_scalar($payload['type'])
                            || !in_array((string) $payload['type'], ['1', '2', '3'], true)) {
                        $this->respond(400, ['error' => 'Invalid role type']);
                        return;
                    }

                    $role_data['type'] = (int) $payload['type'];
                }

                if (array_key_exists('rules', $payload)) {
                    if (!is_array($payload['rules']) || !$payload['rules']) {
                        $this->respond(400, ['error' => 'Invalid role rules']);
                        return;
                    }

                    $allowed_rule_keys = [
                        'ui',
                        'ui.default_access',
                        'services.read.mode',
                        'services.read.list',
                        'services.read.tag',
                        'services.write.mode',
                        'services.write.list',
                        'services.write.tag',
                        'modules',
                        'modules.default_access',
                        'api.access',
                        'api.mode',
                        'api',
                        'actions',
                        'actions.default_access'
                    ];

                    foreach (array_keys($payload['rules']) as $rule_key) {
                        if (!is_string($rule_key)
                                || !in_array($rule_key, $allowed_rule_keys, true)) {
                            $this->respond(400, ['error' => 'Invalid role rule fields']);
                            return;
                        }
                    }

                    // اعتبارسنجی نهایی ساختار و مقادیر با Native Zabbix API است.
                    $role_data['rules'] = $payload['rules'];
                }

                if ($is_role_create && (!isset($role_data['name']) || !isset($role_data['type']))) {
                    $this->respond(400, ['error' => 'Role name and type are required']);
                    return;
                }

                try {
                    $role_manager = new \Modules\FleetDashboard\RoleManagement(
                        \API::getApiService('role')
                    );

                    if ($is_role_update) {
                        $role_id = $role_matches[1];
                        $result = $role_manager->update($role_id, $role_data);

                        $this->respond(200, [
                            'success' => true,
                            'roleids' => $result['roleids'] ?? [$role_id]
                        ]);
                    }
                    else {
                        $result = $role_manager->create($role_data);

                        $this->respond(201, [
                            'success' => true,
                            'roleids' => $result['roleids'] ?? []
                        ]);
                    }
                }
                catch (\Throwable $e) {
                    $status = in_array((int) $e->getCode(), [403, 404], true)
                        ? (int) $e->getCode()
                        : 400;

                    if ($status === 403) {
                        $message = 'System roles cannot be modified';
                    }
                    elseif ($status === 404) {
                        $message = 'Role not found';
                    }
                    else {
                        $message = 'Zabbix rejected the role operation';
                    }

                    $this->respond($status, ['error' => $message]);
                }

                return;
            }

            if ($path !== '/api/reboot-alert/ack' && $path !== '/api/vehicles') {
                $this->respond(404, ['error' => 'Unknown API endpoint']);
                return;
            }

            if ($path === '/api/vehicles' && !Access::canManageFleet()) {
                $this->respond(403, ['error' => 'Fleet manager permission required']);
                return;
            }

            $request_body = file_get_contents('php://input');

            if ($request_body === false || strlen($request_body) < 1
                    || strlen($request_body) > 4096) {
                $this->respond(400, ['error' => 'Invalid request body']);
                return;
            }

            $identity_headers = $this->getIdentityHeaders();

            if ($identity_headers === null) {
                $this->respond(401, [
                    'error' => 'Authenticated Zabbix user required'
                ]);
                return;
            }

            $this->proxyBackend(
                $path,
                'POST',
                $request_body,
                $identity_headers,
                30
            );
            return;
        }

        /*
         * DELETE: خروج خودرو از گروه ناوگان؛ فقط اپراتور.
         */
        if ($method === 'DELETE') {
            if (preg_match(
                '~^/api/management/roles/([1-9][0-9]*)$~',
                $path,
                $role_matches
            ) === 1) {
                if (!Access::isSuperAdmin()) {
                    $this->respond(403, ['error' => 'Super administrator permission required']);
                    return;
                }

                $role_id = $role_matches[1];

                try {
                    $role_manager = new \Modules\FleetDashboard\RoleManagement(
                        \API::getApiService('role')
                    );

                    $result = $role_manager->delete($role_id);

                    $this->respond(200, [
                        'success' => true,
                        'roleids' => $result['roleids'] ?? [$role_id]
                    ]);
                }
                catch (\Throwable $e) {
                    $status = in_array((int) $e->getCode(), [403, 404], true)
                        ? (int) $e->getCode()
                        : 400;

                    if ($status === 403) {
                        $message = 'System roles cannot be deleted';
                    }
                    elseif ($status === 404) {
                        $message = 'Role not found';
                    }
                    else {
                        $message = 'Zabbix rejected the role deletion';
                    }

                    $this->respond($status, ['error' => $message]);
                }

                return;
            }

            if (!preg_match('/^\\/api\\/vehicles\\/([0-9]{3,4})$/', $path, $matches)) {
                $this->respond(404, ['error' => 'Unknown API endpoint']);
                return;
            }

            if (!Access::canManageFleet()) {
                $this->respond(403, ['error' => 'Fleet manager permission required']);
                return;
            }

            $identity_headers = $this->getIdentityHeaders();

            if ($identity_headers === null) {
                $this->respond(401, [
                    'error' => 'Authenticated Zabbix user required'
                ]);
                return;
            }

            $this->proxyBackend(
                $path,
                'DELETE',
                '',
                $identity_headers,
                30
            );
            return;
        }

        $this->respond(405, ['error' => 'Method not allowed']);
    }

}
