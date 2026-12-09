const GET_PATHS = new Set([
  '/api/fleet',
  '/api/management/roles',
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
  '/api/vehicles',
  '/api/management/roles'
]);

const isAllowedRolePath = path =>
  typeof path === 'string' && /^\/api\/management\/roles\/[1-9]\d*$/.test(path);

const isAllowedDeletePath = path =>
  typeof path === 'string' &&
  (
    /^\/api\/vehicles\/\d{3,4}$/.test(path) ||
    isAllowedRolePath(path)
  );

export class ApiError extends Error {
  constructor(message, status = 0, payload = null) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.payload = payload;
  }
}

export function createApiClient(adapter) {
  if (!adapter || typeof adapter.buildApiUrl !== 'function') {
    throw new TypeError('Invalid runtime adapter');
  }

  async function request(path, method, params = {}, body = undefined) {
    const allowed =
      method === 'GET'
        ? GET_PATHS.has(path)
        : method === 'POST'
          ? POST_PATHS.has(path) || isAllowedRolePath(path)
          : method === 'DELETE'
            ? isAllowedDeletePath(path)
            : false;

    if (!allowed) {
      throw new ApiError(`API route is not allowed: ${path}`);
    }

    if (
      (method === 'POST' || method === 'DELETE') &&
      adapter.supportsAuthenticatedActions !== true
    ) {
      throw new ApiError(
        'Authenticated actions are available only through Zabbix.'
      );
    }

    const query = new URLSearchParams();

    for (const [key, value] of Object.entries(params || {})) {
      if (value !== undefined && value !== null && value !== '') {
        query.set(key, String(value));
      }
    }

    const url = adapter.buildApiUrl(path, query.toString());

    const options = {
      method,
      cache: 'no-store',
      credentials: 'same-origin',
      headers: {
        Accept: 'application/json'
      }
    };

    if (method === 'POST') {
      options.headers['Content-Type'] = 'application/json';
      options.body = JSON.stringify(body);
    }

    let response;

    try {
      response = await fetch(url, options);
    } catch (error) {
      throw new ApiError(
        error instanceof Error ? error.message : 'Network request failed'
      );
    }

    const responseText = await response.text();
    let payload = null;

    if (responseText) {
      try {
        payload = JSON.parse(responseText);
      } catch {
        throw new ApiError(
          'Backend returned an invalid JSON response.',
          response.status,
          responseText
        );
      }
    }

    if (!response.ok) {
      const message =
        payload?.message ||
        payload?.error ||
        `HTTP ${response.status}`;

      throw new ApiError(message, response.status, payload);
    }

    return payload;
  }

  return Object.freeze({
    get(path, params = {}) {
      return request(path, 'GET', params);
    },

    post(path, body) {
      if (!body || typeof body !== 'object' || Array.isArray(body)) {
        throw new ApiError('POST body must be a JSON object.');
      }

      return request(path, 'POST', {}, body);
    },

    delete(path) {
      return request(path, 'DELETE');
    }
  });
}
