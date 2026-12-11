"""JSON HTTP for the game API and the appchain.

Python on Windows does not use the OS certificate store, and the game API
certificate is issued by a Let's Encrypt chain those default roots can miss.
truststore hands verification to the OS store.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from hashlib import sha256
from pathlib import Path
from tempfile import gettempdir

USER_AGENT = "upland-earnings-optimizer/0.1"
CACHE_DIR = Path(gettempdir()) / "upland-earnings-cache"
CACHE_SECONDS = 60 * 60

_TRUSTSTORE_READY = False


def _trust_os_certificates() -> None:
    global _TRUSTSTORE_READY
    if _TRUSTSTORE_READY:
        return
    try:
        import truststore

        truststore.inject_into_ssl()
    except Exception:
        pass
    _TRUSTSTORE_READY = True


def get_json(url: str, *, cache: bool = True, timeout: float = 40) -> object:
    _trust_os_certificates()
    path = _cache_path(url)
    if cache:
        cached = _read_cache(path)
        if cached is not None:
            return cached
    request = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read()
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:300]
        raise RuntimeError(f"{exc.code} from {url}: {detail}") from exc
    data = json.loads(body)
    if cache:
        _write_cache(path, body)
    return data


def post_json(url: str, payload: dict, *, timeout: float = 40) -> object:
    _trust_os_certificates()
    body = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=body,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read()
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:300]
        raise RuntimeError(f"{exc.code} from {url}: {detail}") from exc
    return json.loads(raw)


def _cache_path(url: str) -> Path:
    digest = sha256(url.encode("utf-8")).hexdigest()
    return CACHE_DIR / f"{digest}.json"


def _read_cache(path: Path) -> object | None:
    if not path.exists():
        return None
    age = time.time() - path.stat().st_mtime
    if age > CACHE_SECONDS:
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _write_cache(path: Path, body: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(body)
