<?php
/**
 * Independent WHMCS Server Provisioning Module
 * Connects WHMCS to the Control Plane `/api/v1/whmcs/provision` endpoint.
 */

if (!defined('WHMCS')) {
    die('This file cannot be accessed directly');
}

function hostingpanel_MetaData(): array
{
    return [
        'DisplayName' => 'Hosting Control Panel',
        'APIVersion' => '1.1',
        'RequiresServer' => true,
        'DefaultNonSSLPort' => '8000',
        'DefaultSSLPort' => '443',
    ];
}

function hostingpanel_ConfigOptions(): array
{
    return [
        'Package Name' => [
            'Type' => 'text',
            'Size' => '32',
            'Default' => 'Starter',
            'Description' => 'Hosting package name configured in the control panel.',
        ],
    ];
}

function hostingpanel_request(array $params, array $payload): array
{
    $scheme = !empty($params['serversecure']) ? 'https' : 'http';
    $host = $params['serverhostname'] ?: $params['serverip'];
    $port = !empty($params['serverport']) ? ':' . intval($params['serverport']) : '';
    $url = "{$scheme}://{$host}{$port}/api/v1/whmcs/provision";
    $token = trim((string) ($params['serveraccesshash'] ?? $params['serverpassword'] ?? ''));

    $ch = curl_init($url);
    curl_setopt_array($ch, [
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_POST => true,
        CURLOPT_TIMEOUT => 20,
        CURLOPT_HTTPHEADER => [
            'Content-Type: application/json',
            'X-WHMCS-Token: ' . $token,
        ],
        CURLOPT_POSTFIELDS => json_encode($payload),
    ]);

    $body = curl_exec($ch);
    $status = curl_getinfo($ch, CURLINFO_HTTP_CODE);
    $err = curl_error($ch);
    curl_close($ch);

    if ($body === false) {
        return ['ok' => false, 'error' => $err ?: 'Connection error'];
    }
    $decoded = json_decode($body, true);
    if ($status >= 200 && $status < 300 && is_array($decoded)) {
        return ['ok' => true, 'data' => $decoded];
    }
    $msg = $decoded['error']['message'] ?? $decoded['detail'] ?? "HTTP {$status}";
    return ['ok' => false, 'error' => (string) $msg];
}

function hostingpanel_TestConnection(array $params): array
{
    $res = hostingpanel_request($params, ['action' => 'test_connection']);
    return $res['ok']
        ? ['success' => true, 'error' => '']
        : ['success' => false, 'error' => $res['error']];
}

function hostingpanel_CreateAccount(array $params): string
{
    $res = hostingpanel_request($params, [
        'action' => 'create_account',
        'system_username' => $params['username'],
        'domain' => $params['domain'],
        'package_name' => $params['configoption1'] ?: 'Starter',
        'customer_email' => $params['clientsdetails']['email'] ?? '',
    ]);
    return $res['ok'] ? 'success' : $res['error'];
}

function hostingpanel_SuspendAccount(array $params): string
{
    $res = hostingpanel_request($params, [
        'action' => 'suspend_account',
        'system_username' => $params['username'],
    ]);
    return $res['ok'] ? 'success' : $res['error'];
}

function hostingpanel_UnsuspendAccount(array $params): string
{
    $res = hostingpanel_request($params, [
        'action' => 'unsuspend_account',
        'system_username' => $params['username'],
    ]);
    return $res['ok'] ? 'success' : $res['error'];
}

function hostingpanel_TerminateAccount(array $params): string
{
    $res = hostingpanel_request($params, [
        'action' => 'terminate_account',
        'system_username' => $params['username'],
    ]);
    return $res['ok'] ? 'success' : $res['error'];
}
