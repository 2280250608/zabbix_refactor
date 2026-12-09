<?php declare(strict_types = 0);

namespace Modules\FleetDashboard\Actions;

use CController;
use CControllerResponseData;
use Modules\FleetDashboard\Access;

class Asset extends CController {

    protected function init() {
        $this->disableSIDValidation();
    }

    protected function checkInput(): bool {
        return $this->validateInput([
            'file' => 'required|string'
        ]);
    }

    protected function checkPermissions() {
        return Access::hasAccess();
    }

    private function respondNotFound(): void {
        http_response_code(404);
        header('Content-Type: text/plain; charset=utf-8');
        header('Cache-Control: no-store');
        echo 'Not found';

        $this->setResponse(new CControllerResponseData([]));
    }

    protected function doAction() {
        if (!isset($_SERVER['REQUEST_METHOD']) || $_SERVER['REQUEST_METHOD'] !== 'GET') {
            http_response_code(405);
            header('Allow: GET');
            header('Content-Type: text/plain; charset=utf-8');
            header('Cache-Control: no-store');
            echo 'Method not allowed';

            $this->setResponse(new CControllerResponseData([]));
            return;
        }

        $file = $this->getInput('file', '');

        if (!is_string($file) || $file === '' || strlen($file) > 512) {
            $this->respondNotFound();
            return;
        }

        if (strpos($file, '\\') !== false || strpos($file, "\0") !== false) {
            $this->respondNotFound();
            return;
        }

        if (preg_match('/\A(?:index\.html|assets\/[A-Za-z0-9._\/-]+)\z/', $file) !== 1) {
            $this->respondNotFound();
            return;
        }

        $segments = explode('/', $file);

        foreach ($segments as $segment) {
            if ($segment === '' || $segment === '.' || $segment === '..') {
                $this->respondNotFound();
                return;
            }
        }

        $mime_types = [
            'html' => 'text/html; charset=utf-8',
            'css' => 'text/css; charset=utf-8',
            'js' => 'application/javascript; charset=utf-8',
            'mjs' => 'application/javascript; charset=utf-8',
            'json' => 'application/json; charset=utf-8',
            'svg' => 'image/svg+xml',
            'png' => 'image/png',
            'jpg' => 'image/jpeg',
            'jpeg' => 'image/jpeg',
            'webp' => 'image/webp',
            'gif' => 'image/gif',
            'ico' => 'image/x-icon',
            'woff' => 'font/woff',
            'woff2' => 'font/woff2',
            'ttf' => 'font/ttf',
            'otf' => 'font/otf',
            'eot' => 'application/vnd.ms-fontobject'
        ];

        $extension = strtolower(pathinfo($file, PATHINFO_EXTENSION));

        if (!isset($mime_types[$extension])) {
            $this->respondNotFound();
            return;
        }

        $dist_root = realpath(dirname(__DIR__, 4).'/frontend/dist');

        if ($dist_root === false || !is_dir($dist_root)) {
            $this->respondNotFound();
            return;
        }

        $requested_file = realpath($dist_root.'/'.$file);

        if (
            $requested_file === false
            || strpos($requested_file, $dist_root.DIRECTORY_SEPARATOR) !== 0
            || !is_file($requested_file)
            || !is_readable($requested_file)
        ) {
            $this->respondNotFound();
            return;
        }

        header('Content-Type: '.$mime_types[$extension]);
        header('X-Content-Type-Options: nosniff');
        header('Cache-Control: no-store');

        readfile($requested_file);

        $this->setResponse(new CControllerResponseData([]));
    }
}
