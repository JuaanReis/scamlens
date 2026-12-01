from urllib.parse import urlparse
from plugins.scurl.models.scan_context import ScanContext
from plugins.scurl import config, __version__
from plugins.scurl.parsers.url_structure_extract import extract_structure
from providers.phishtank.client import check_phishtank_url
from providers.http.security import (
    BLOCKED_RANGES, _is_blocked_ip, resolve_and_validate_addresses, resolve_and_validate_host,
)

def _error_response(url: str | None, error_type: str, message: str) -> dict:
    return {
        "status": "error",
        "meta": {"url": url, "scan_time_s": 0, "version": __version__},
        "error": {"type": error_type, "message": message},
    }

def _url_validator(url: str):
    if not url:
        return _error_response(None, "missing_url", "URL não informada"), None
    if len(url) > config["security"]["max_url_length"]:
        return _error_response(url, "url_too_long", "URL muito longa"), None
    try:
        parsed = urlparse(url)
        port = parsed.port
    except ValueError:
        return _error_response(url, "invalid_host", "Host ou porta inválidos"), None
    if parsed.scheme not in ("http", "https"):
        return _error_response(url, "missing_protocol", "URL inválida"), None
    if not parsed.hostname:
        return _error_response(url, "invalid_host", "Host ausente na URL"), None
    return None, parsed.hostname

def validate_target(ctx: ScanContext) -> dict | None:
    error, hostname = _url_validator(ctx.target.url)
    if error:
        return error

    phishtank_record = check_phishtank_url(ctx.target.url)
    if phishtank_record:
        ctx.target.structure = extract_structure(ctx.target.url) or {}
        ctx.target.structure["phishtank"] = phishtank_record
        return None

    reason, addresses = resolve_and_validate_addresses(hostname)
    errors = {
        "localhost": ("localhost_blocked", "Acesso a localhost não permitido"),
        "private_ip": ("private_ip_blocked", "Acesso a IPs privados não permitido"),
        "error": ("dns_resolution_error", "Não foi possível resolver o host"),
    }
    if reason:
        error_type, message = errors[reason]
        return _error_response(ctx.target.url, error_type, message)
    ctx.meta.resolved_addresses = addresses
    ctx.meta.resolved_ip = addresses[0]
    return None
