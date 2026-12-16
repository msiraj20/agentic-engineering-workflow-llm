from __future__ import annotations

import json
import os
import re
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit


MAX_BODY_BYTES = 16_384
MAX_URL_LENGTH = 2_048
CODE_PATTERN = re.compile(r"^[A-Za-z0-9_-]{4,32}$")


def database_path() -> Path:
    return Path(os.environ.get("URL_SHORTENER_DB", Path(__file__).with_name("data.sqlite3")))


def connect() -> sqlite3.Connection:
    path = database_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=5)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


@contextmanager
def db_connection():
    connection = connect()
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def initialize_database() -> None:
    with db_connection() as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS short_urls (
                code TEXT PRIMARY KEY,
                target_url TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS click_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL REFERENCES short_urls(code) ON DELETE CASCADE,
                clicked_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS ix_click_events_code
                ON click_events(code);
            """
        )


def validate_target_url(value: object) -> str:
    if not isinstance(value, str) or not value or len(value) > MAX_URL_LENGTH:
        raise ValueError(f"url must be a non-empty string of at most {MAX_URL_LENGTH} characters.")
    parsed = urlsplit(value)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("url must be an absolute HTTP or HTTPS URL.")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("URLs containing embedded credentials are not accepted.")
    return value


def create_link(target_url: object, custom_code: object = None) -> dict[str, str]:
    destination = validate_target_url(target_url)
    if custom_code is not None:
        if not isinstance(custom_code, str) or not CODE_PATTERN.fullmatch(custom_code):
            raise ValueError("code must be 4-32 letters, numbers, hyphens, or underscores.")
        candidates = [custom_code]
    else:
        candidates = [secrets.token_urlsafe(6) for _ in range(5)]

    for code in candidates:
        try:
            with db_connection() as connection:
                connection.execute(
                    "INSERT INTO short_urls(code, target_url, created_at) VALUES (?, ?, ?)",
                    (code, destination, datetime.now(timezone.utc).isoformat()),
                )
            return {"code": code, "url": destination}
        except sqlite3.IntegrityError:
            if custom_code is not None:
                raise FileExistsError("The requested short code is already in use.") from None
    raise RuntimeError("Could not allocate a unique short code after five attempts.")


def get_link(code: str) -> str | None:
    with db_connection() as connection:
        row = connection.execute(
            "SELECT target_url FROM short_urls WHERE code = ?", (code,)
        ).fetchone()
    return None if row is None else str(row["target_url"])


def record_click(code: str) -> bool:
    with db_connection() as connection:
        exists = connection.execute(
            "SELECT 1 FROM short_urls WHERE code = ?", (code,)
        ).fetchone()
        if exists is None:
            return False
        connection.execute(
            "INSERT INTO click_events(code, clicked_at) VALUES (?, ?)",
            (code, datetime.now(timezone.utc).isoformat()),
        )
    return True


def get_analytics(code: str) -> dict[str, object] | None:
    with db_connection() as connection:
        link = connection.execute(
            "SELECT created_at FROM short_urls WHERE code = ?", (code,)
        ).fetchone()
        if link is None:
            return None
        events = connection.execute(
            "SELECT COUNT(*) AS click_count, MAX(clicked_at) AS last_clicked_at "
            "FROM click_events WHERE code = ?",
            (code,),
        ).fetchone()
    return {
        "code": code,
        "created_at": link["created_at"],
        "click_count": int(events["click_count"]),
        "last_clicked_at": events["last_clicked_at"],
    }


class Handler(BaseHTTPRequestHandler):
    server_version = "ShortenerDemo/1.0"

    def log_message(self, format: str, *args: object) -> None:
        return

    def _send_json(self, status: int, payload: dict[str, object]) -> None:
        body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict[str, object]:
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError as error:
            raise ValueError("A valid Content-Length header is required.") from error
        if length < 0 or length > MAX_BODY_BYTES:
            raise ValueError(f"Request body must not exceed {MAX_BODY_BYTES} bytes.")
        body = self.rfile.read(length)
        if self.headers.get_content_type() != "application/json":
            raise ValueError("Content-Type must be application/json.")
        try:
            payload = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise ValueError("Request body must contain valid JSON.") from error
        if not isinstance(payload, dict):
            raise ValueError("Request body must be a JSON object.")
        return payload

    def do_POST(self) -> None:
        if self.path != "/api/urls":
            self._send_json(404, {"error": "not_found"})
            return
        try:
            payload = self._read_json()
            result = create_link(payload.get("url"), payload.get("code"))
        except ValueError as error:
            self._send_json(400, {"error": "invalid_request", "message": str(error)})
            return
        except FileExistsError:
            self._send_json(409, {"error": "code_conflict"})
            return
        except sqlite3.Error:
            self._send_json(503, {"error": "persistence_unavailable"})
            return
        self._send_json(201, result)

    def do_GET(self) -> None:
        path = urlsplit(self.path).path
        if path == "/health":
            try:
                with db_connection() as connection:
                    connection.execute("SELECT 1")
            except sqlite3.Error:
                self._send_json(503, {"status": "unavailable"})
                return
            self._send_json(200, {"status": "ok"})
            return

        prefix = "/api/urls/"
        suffix = "/analytics"
        if path.startswith(prefix) and path.endswith(suffix):
            code = path[len(prefix) : -len(suffix)]
            if not CODE_PATTERN.fullmatch(code):
                self._send_json(400, {"error": "invalid_code"})
                return
            try:
                analytics = get_analytics(code)
            except sqlite3.Error:
                self._send_json(503, {"error": "persistence_unavailable"})
                return
            if analytics is None:
                self._send_json(404, {"error": "not_found"})
                return
            self._send_json(200, analytics)
            return

        code = path.removeprefix("/")
        if not code or "/" in code or not CODE_PATTERN.fullmatch(code):
            self._send_json(404, {"error": "not_found"})
            return
        try:
            destination = get_link(code)
            if destination is None:
                self._send_json(404, {"error": "not_found"})
                return
            if not record_click(code):
                self._send_json(404, {"error": "not_found"})
                return
        except sqlite3.Error:
            self._send_json(503, {"error": "persistence_unavailable"})
            return
        self.send_response(302)
        self.send_header("Location", destination)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", "0")
        self.end_headers()


def serve(host: str = "127.0.0.1", port: int = 8080) -> None:
    initialize_database()
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"URL shortener listening at http://{host}:{server.server_port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    serve()
