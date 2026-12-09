#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from pathlib import Path
from datetime import datetime
import shutil

ROOT = Path(__file__).resolve().parents[1]

php_path = ROOT / "deployment/zabbix_modules/fleet_dashboard/actions/Api.php"
js_path = ROOT / "frontend/shared/core/api-client.js"

php = php_path.read_text(encoding="utf-8")
js = js_path.read_text(encoding="utf-8")

marker = "    protected function doAction() {"
if php.count(marker) != 1:
    raise SystemExit("ERROR: PHP doAction marker is not unique.")

new_php_methods = r'''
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

            $payload['can_manage'] = Access::isOperator();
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
            if ($path === '/api/vehicles' || $path === '/api/vehicles/report') {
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
            if ($path !== '/api/reboot-alert/ack' && $path !== '/api/vehicles') {
                $this->respond(404, ['error' => 'Unknown API endpoint']);
                return;
            }

            if ($path === '/api/vehicles' && !Access::isOperator()) {
                $this->respond(403, ['error' => 'Fleet operator permission required']);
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
            if (!preg_match('/^\/api\/vehicles\/([0-9]{3,4})$/', $path, $matches)) {
                $this->respond(404, ['error' => 'Unknown API endpoint']);
                return;
            }

            if (!Access::isOperator()) {
                $this->respond(403, ['error' => 'Fleet operator permission required']);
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
'''

start = php.index(marker)
new_php = php[:start] + new_php_methods + "\n}\n"

old_get = """const GET_PATHS = new Set([
  '/api/fleet',
  '/api/vehicle',
  '/api/history',
  '/api/failure-trend',
  '/api/report',
  '/api/alerts/history',
  '/api/startup-report'
]);

const POST_PATHS = new Set([
  '/api/reboot-alert/ack',
  '/api/notifications/send-vehicle-problems'
]);"""

new_get = """const GET_PATHS = new Set([
  '/api/fleet',
  '/api/vehicle',
  '/api/history',
  '/api/failure-trend',
  '/api/report',
  '/api/alerts/history',
  '/api/startup-report',
  '/api/vehicles',
  '/api/vehicles/report'
]);

const POST_PATHS = new Set([
  '/api/reboot-alert/ack',
  '/api/notifications/send-vehicle-problems',
  '/api/vehicles'
]);

const isAllowedDeletePath = path =>
  typeof path === 'string' && /^\\\\/api\\\\/vehicles\\\\/\\\\d{3,4}$/.test(path);"""

if js.count(old_get) != 1:
    raise SystemExit("ERROR: API route declarations were not found exactly once.")

js = js.replace(old_get, new_get)

old_allowed = """    const allowedPaths = method === 'GET' ? GET_PATHS : POST_PATHS;

    if (!allowedPaths.has(path)) {
      throw new ApiError(`API route is not allowed: ${path}`);
    }

    if (
      method === 'POST' &&
      adapter.supportsAuthenticatedActions !== true
    ) {"""

new_allowed = """    const allowed =
      method === 'GET'
        ? GET_PATHS.has(path)
        : method === 'POST'
          ? POST_PATHS.has(path)
          : method === 'DELETE'
            ? isAllowedDeletePath(path)
            : false;

    if (!allowed) {
      throw new ApiError(`API route is not allowed: ${path}`);
    }

    if (
      (method === 'POST' || method === 'DELETE') &&
      adapter.supportsAuthenticatedActions !== true
    ) {"""

if js.count(old_allowed) != 1:
    raise SystemExit("ERROR: API request allowlist block was not found exactly once.")

js = js.replace(old_allowed, new_allowed)

old_body = """    if (method === 'POST') {
      options.headers['Content-Type'] = 'application/json';
      options.body = JSON.stringify(body);
    }"""

new_body = """    if (method === 'POST') {
      options.headers['Content-Type'] = 'application/json';
      options.body = JSON.stringify(body);
    }"""

if js.count(old_body) != 1:
    raise SystemExit("ERROR: POST body block was not found exactly once.")

old_return = """    post(path, body) {
      if (!body || typeof body !== 'object' || Array.isArray(body)) {
        throw new ApiError('POST body must be a JSON object.');
      }

      return request(path, 'POST', {}, body);
    }
  });"""

new_return = """    post(path, body) {
      if (!body || typeof body !== 'object' || Array.isArray(body)) {
        throw new ApiError('POST body must be a JSON object.');
      }

      return request(path, 'POST', {}, body);
    },

    delete(path) {
      return request(path, 'DELETE');
    }
  });"""

if js.count(old_return) != 1:
    raise SystemExit("ERROR: API client public methods block was not found exactly once.")

js = js.replace(old_return, new_return)

stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
for path in (php_path, js_path):
    backup = path.with_name(path.name + ".bak-vehicle-proxy-" + stamp)
    shutil.copy2(path, backup)
    print("BACKUP:", backup)

php_path.write_text(new_php, encoding="utf-8")
js_path.write_text(js, encoding="utf-8")

print("PASS: Vehicle management PHP proxy and API client updated.")
