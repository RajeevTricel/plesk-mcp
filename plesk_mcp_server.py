import os
import json
import httpx
from fastmcp import FastMCP

mcp = FastMCP("plesk-fleet")

def _client() -> httpx.Client:
    host = os.environ.get("PLESK_HOST", "")
    token = os.environ.get("PLESK_TOKEN", "")
    if not host or not token:
        raise EnvironmentError("PLESK_HOST and PLESK_TOKEN must be set")
    return httpx.Client(
        base_url=f"https://{host}:8443/api/v2",
        headers={"X-API-Key": token, "Accept": "application/json"},
        verify=True,
        timeout=30,
    )

def _get(endpoint: str) -> dict:
    with _client() as c:
        r = c.get(endpoint)
        r.raise_for_status()
        return r.json()

@mcp.tool()
def list_domains() -> str:
    """List all domains on Plesk server. READ ONLY."""
    return json.dumps(_get("domains"), indent=2)

def _parse_memory_mb(value: str) -> int:
    """Convert '256M' or '1G' to MB int."""
    value = value.strip().upper()
    if value.endswith("G"):
        return int(value[:-1]) * 1024
    if value.endswith("M"):
        return int(value[:-1])
    return int(value) // (1024 * 1024)

@mcp.tool()
def get_php_settings(domain_id: str) -> str:
    """Get PHP settings for a domain. Flags if below Elementor minimums.
    READ ONLY. Requires PHP 8.2+, memory_limit >= 256M."""
    data = _get(f"domains/{domain_id}/php-settings")

    warnings = {}
    php = data.get("php_version", "")
    mem = data.get("memory_limit", "0M")

    major, minor = (int(x) for x in php.split(".")[:2]) if php else (0, 0)
    if (major, minor) < (8, 2):
        warnings["php_version"] = f"PHP {php} is below required 8.2"

    if _parse_memory_mb(mem) < 256:
        warnings["memory_limit"] = f"{mem} is below required 256M"

    if warnings:
        data["warnings"] = warnings

    return json.dumps(data, indent=2)

@mcp.tool()
def get_domain_logs(domain_id: str) -> str:
    """Get error/warning logs for a domain. READ ONLY."""
    return json.dumps(_get(f"domains/{domain_id}/logs"), indent=2)

@mcp.tool()
def get_server_health() -> str:
    """Get server health: CPU, memory, disk. Flags if thresholds exceeded. READ ONLY."""
    data = _get("server/health")

    warnings = {}

    cpu = data.get("cpu_usage", 0)
    if cpu > 90:
        warnings["cpu_usage"] = f"CPU at {cpu}% exceeds 90% threshold"

    disk_used = data.get("disk_used_gb", 0)
    disk_total = data.get("disk_total_gb", 1)
    if disk_total > 0 and (disk_used / disk_total) > 0.90:
        warnings["disk"] = f"Disk {disk_used}/{disk_total}GB used — above 90%"

    if warnings:
        data["warnings"] = warnings

    return json.dumps(data, indent=2)

if __name__ == "__main__":
    mcp.run()