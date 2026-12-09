from pathlib import Path
from datetime import datetime
import shutil

path = Path("deployment/zabbix_modules/fleet_dashboard/actions/Api.php")
source = path.read_text()

old = """        if ($method === 'GET') {
            if ($path === '/api/vehicles' || $path === '/api/vehicles/report') {
                $query = $this->getInput('query', '');

                if (!is_string($query) || ($query !== '' && $query !== '?')) {
                    $this->respond(400, ['error' => 'Query parameters are not allowed']);
                    return;
                }

                $this->proxyBackend($path, 'GET', '', '', 30);
                return;
            }
"""

new = """        if ($method === 'GET') {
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

            if ($path === '/api/vehicles' || $path === '/api/vehicles/report') {
                $query = $this->getInput('query', '');

                if (!is_string($query) || ($query !== '' && $query !== '?')) {
                    $this->respond(400, ['error' => 'Query parameters are not allowed']);
                    return;
                }

                $this->proxyBackend($path, 'GET', '', '', 30);
                return;
            }
"""

if old not in source:
    raise SystemExit("ABORT: expected GET route block not found; no files changed.")

stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
backup = path.with_name(path.name + ".bak-vehicle-detail-get-" + stamp)
shutil.copy2(path, backup)
path.write_text(source.replace(old, new, 1))

print("BACKUP:", backup)
print("PASS: GET /api/vehicle proxy route added.")
print("PASS: vehicle ID and query parameters are validated.")
