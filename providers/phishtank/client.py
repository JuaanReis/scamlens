import csv
import gzip
import io
import os
import threading
import zlib
from pathlib import Path
from time import monotonic
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen

from dotenv import load_dotenv
from scamLens import BASE_DIR, config

load_dotenv(BASE_DIR / ".env", override=False)

_PHISHTANK_CONFIG = config["scurl"].get("phishtank", {})
_ENABLED = _PHISHTANK_CONFIG.get("enabled", True)
_APP_KEY = os.getenv("PHISHTANK_APP_KEY", "").strip()
_USER_AGENT = "scurl/2.0.1 (PhishTank verified feed client)"
_MAX_DOWNLOAD_BYTES = int(_PHISHTANK_CONFIG.get("max_download_bytes", 50 * 1024 * 1024))
_MAX_DECOMPRESSED_BYTES = int(_PHISHTANK_CONFIG.get("max_decompressed_bytes", 200 * 1024 * 1024))
_TIMEOUT_SECONDS = float(_PHISHTANK_CONFIG.get("timeout_seconds", 10))
_CACHE_PATH = Path(os.getenv(
    "PHISHTANK_CACHE_PATH",
    str(Path(config["paths"]["storage"]) / "cache" / "phishtank-online-valid.csv.gz"),
)).expanduser()

_lock = threading.RLock()
_records: dict[str, dict] | None = None
_last_refresh_attempt: float | None = None

def _normalize_url(url: str) -> str | None:
    value = (url or "").strip()
    if not value:
        return None
    if not value.lower().startswith(("http://", "https://")):
        value = "http://" + value

    try:
        parsed = urlsplit(value)
        hostname = parsed.hostname
        port = parsed.port
    except ValueError:
        return None
    if parsed.scheme.lower() not in ("http", "https") or not hostname:
        return None

    try:
        hostname = hostname.rstrip(".").encode("idna").decode("ascii").lower()
    except UnicodeError:
        return None

    if ":" in hostname:
        hostname = f"[{hostname}]"
    if port is not None and not (parsed.scheme.lower() == "http" and port == 80) and not (
        parsed.scheme.lower() == "https" and port == 443
    ):
        hostname = f"{hostname}:{port}"

    path = parsed.path or "/"
    if path != "/":
        path = path.rstrip("/") or "/"

    return f"{hostname}{path}?{parsed.query}" if parsed.query else f"{hostname}{path}"

def _parse_feed(payload: bytes) -> dict[str, dict] | None:
    if payload.startswith(b"\x1f\x8b"):
        try:
            with gzip.GzipFile(fileobj=io.BytesIO(payload)) as compressed:
                payload = compressed.read(_MAX_DECOMPRESSED_BYTES + 1)
            if len(payload) > _MAX_DECOMPRESSED_BYTES:
                return None
        except (OSError, EOFError, zlib.error):
            return None

    try:
        text = payload.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text))
        required = {"url", "phish_id", "phish_detail_url", "verified", "online"}
        if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
            return None

        records: dict[str, dict] = {}
        for row in reader:
            if (row.get("verified") or "").strip().lower() != "yes":
                continue
            if (row.get("online") or "").strip().lower() != "yes":
                continue
            url = (row.get("url") or "").strip()
            key = _normalize_url(url)
            if not key:
                continue
            records.setdefault(key, {
                "phish_id": (row.get("phish_id") or "").strip(),
                "url": url,
                "detail_url": (row.get("phish_detail_url") or "").strip(),
                "verification_time": (row.get("verification_time") or "").strip(),
                "target": (row.get("target") or "").strip() or None,
            })
        return records or None
    except (csv.Error, UnicodeError, OSError):
        return None

def _feed_url() -> str:
    if _APP_KEY:
        key = quote(_APP_KEY, safe="")
        return f"https://data.phishtank.com/data/{key}/online-valid.csv.gz"
    return "https://data.phishtank.com/data/online-valid.csv.gz"

def _download_feed() -> bytes | None:
    request = Request(
        _feed_url(),
        headers={"User-Agent": _USER_AGENT, "Accept": "text/csv,application/gzip"},
    )
    try:
        with urlopen(request, timeout=_TIMEOUT_SECONDS) as response:
            payload = response.read(_MAX_DOWNLOAD_BYTES + 1)
        if len(payload) > _MAX_DOWNLOAD_BYTES:
            return None
        if _parse_feed(payload) is None:
            return None
        return payload
    except (HTTPError, URLError, TimeoutError, OSError):
        return None

def _load_cache() -> dict[str, dict] | None:
    try:
        if _CACHE_PATH.stat().st_size > _MAX_DOWNLOAD_BYTES:
            return None
        return _parse_feed(_CACHE_PATH.read_bytes())
    except OSError:
        return None

def _refresh_interval() -> int:
    if _APP_KEY:
        return int(_PHISHTANK_CONFIG.get("refresh_seconds_with_key", 3600))
    return int(_PHISHTANK_CONFIG.get("refresh_seconds_without_key", 21600))

def _get_records() -> dict[str, dict] | None:
    global _records, _last_refresh_attempt

    if not _ENABLED:
        return None

    with _lock:
        now = monotonic()
        if _records is None:
            _records = _load_cache()
        if _last_refresh_attempt is None or now - _last_refresh_attempt >= _refresh_interval():
            _last_refresh_attempt = now
            payload = _download_feed()
            if payload is not None:
                records = _parse_feed(payload)
                if records:
                    _records = records
                    try:
                        _CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
                        temporary = _CACHE_PATH.with_suffix(_CACHE_PATH.suffix + ".tmp")
                        temporary.write_bytes(payload)
                        os.replace(temporary, _CACHE_PATH)
                    except OSError:
                        pass
        return _records

def check_phishtank_url(url: str) -> dict | None:
    key = _normalize_url(url)
    if not key:
        return None
    records = _get_records()
    return records.get(key) if records else None
