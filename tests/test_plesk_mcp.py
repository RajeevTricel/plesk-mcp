import pytest
import respx
import httpx
import json
from unittest.mock import patch
import os

# Set env vars before importing server
os.environ["PLESK_HOST"] = "plesk.example.com"
os.environ["PLESK_TOKEN"] = "test-token-123"

# ── Test 1: list_domains ──────────────────────────────────────────────────────

MOCK_DOMAINS = [
    {"id": "1", "name": "client-a.com", "status": "active"},
    {"id": "2", "name": "client-b.com", "status": "active"},
]

@respx.mock
def test_list_domains_returns_domain_list():
    respx.get("https://plesk.example.com:8443/api/v2/domains").mock(
        return_value=httpx.Response(200, json=MOCK_DOMAINS)
    )

    from plesk_mcp_server import list_domains
    result = list_domains()
    data = json.loads(result)

    assert isinstance(data, list)
    assert len(data) == 2
    assert data[0]["name"] == "client-a.com"
    assert data[1]["id"] == "2"


@respx.mock
def test_list_domains_raises_on_auth_failure():
    respx.get("https://plesk.example.com:8443/api/v2/domains").mock(
        return_value=httpx.Response(401, json={"error": "Unauthorized"})
    )

    from plesk_mcp_server import list_domains
    with pytest.raises(Exception):
        list_domains()

# ── Test 2: get_php_settings ──────────────────────────────────────────────────

MOCK_PHP_SETTINGS = {
    "php_version": "8.2",
    "memory_limit": "256M",
    "max_execution_time": "300"
}

@respx.mock
def test_get_php_settings_returns_settings():
    respx.get("https://plesk.example.com:8443/api/v2/domains/1/php-settings").mock(
        return_value=httpx.Response(200, json=MOCK_PHP_SETTINGS)
    )

    from plesk_mcp_server import get_php_settings
    result = get_php_settings("1")
    data = json.loads(result)

    assert data["php_version"] == "8.2"
    assert data["memory_limit"] == "256M"
    assert data["max_execution_time"] == "300"


@respx.mock
def test_get_php_settings_flags_old_php():
    respx.get("https://plesk.example.com:8443/api/v2/domains/2/php-settings").mock(
        return_value=httpx.Response(200, json={
            "php_version": "7.4",
            "memory_limit": "128M",
            "max_execution_time": "30"
        })
    )

    from plesk_mcp_server import get_php_settings
    result = get_php_settings("2")
    data = json.loads(result)

    assert data["warnings"]["php_version"] == "PHP 7.4 is below required 8.2"
    assert data["warnings"]["memory_limit"] == "128M is below required 256M"

# ── Test 3: get_domain_logs ───────────────────────────────────────────────────

MOCK_LOGS = {
    "logs": [
        {"time": "2026-04-23T10:00:00Z", "type": "error", "message": "PHP Fatal error: Allowed memory size exhausted"},
        {"time": "2026-04-23T10:01:00Z", "type": "warning", "message": "PHP Warning: Division by zero"},
    ]
}

@respx.mock
def test_get_domain_logs_returns_logs():
    respx.get("https://plesk.example.com:8443/api/v2/domains/1/logs").mock(
        return_value=httpx.Response(200, json=MOCK_LOGS)
    )

    from plesk_mcp_server import get_domain_logs
    result = get_domain_logs("1")
    data = json.loads(result)

    assert "logs" in data
    assert len(data["logs"]) == 2
    assert data["logs"][0]["type"] == "error"


@respx.mock
def test_get_domain_logs_404_raises():
    respx.get("https://plesk.example.com:8443/api/v2/domains/99/logs").mock(
        return_value=httpx.Response(404, json={"error": "Domain not found"})
    )

    from plesk_mcp_server import get_domain_logs
    with pytest.raises(Exception):
        get_domain_logs("99")

# ── Test 4: get_server_health ─────────────────────────────────────────────────

MOCK_HEALTH = {
    "cpu_usage": 23.5,
    "memory_used_mb": 4096,
    "memory_total_mb": 8192,
    "disk_used_gb": 120,
    "disk_total_gb": 500,
    "uptime_seconds": 864000
}

@respx.mock
def test_get_server_health_returns_health():
    respx.get("https://plesk.example.com:8443/api/v2/server/health").mock(
        return_value=httpx.Response(200, json=MOCK_HEALTH)
    )

    from plesk_mcp_server import get_server_health
    result = get_server_health()
    data = json.loads(result)

    assert data["cpu_usage"] == 23.5
    assert data["memory_total_mb"] == 8192
    assert data["disk_total_gb"] == 500


@respx.mock
def test_get_server_health_flags_high_cpu():
    respx.get("https://plesk.example.com:8443/api/v2/server/health").mock(
        return_value=httpx.Response(200, json={**MOCK_HEALTH, "cpu_usage": 92.0})
    )

    from plesk_mcp_server import get_server_health
    result = get_server_health()
    data = json.loads(result)

    assert "warnings" in data
    assert "cpu_usage" in data["warnings"]


@respx.mock
def test_get_server_health_flags_low_disk():
    respx.get("https://plesk.example.com:8443/api/v2/server/health").mock(
        return_value=httpx.Response(200, json={**MOCK_HEALTH, "disk_used_gb": 475, "disk_total_gb": 500})
    )

    from plesk_mcp_server import get_server_health
    result = get_server_health()
    data = json.loads(result)

    assert "warnings" in data
    assert "disk" in data["warnings"]