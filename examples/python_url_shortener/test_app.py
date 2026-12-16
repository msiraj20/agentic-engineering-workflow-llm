from __future__ import annotations

import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import app


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


class UrlShortenerApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_directory = tempfile.TemporaryDirectory()
        self.old_database = os.environ.get("URL_SHORTENER_DB")
        os.environ["URL_SHORTENER_DB"] = str(Path(self.temp_directory.name) / "test.sqlite3")
        app.initialize_database()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_port}"
        self.no_redirect = urllib.request.build_opener(NoRedirect)

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)
        if self.old_database is None:
            os.environ.pop("URL_SHORTENER_DB", None)
        else:
            os.environ["URL_SHORTENER_DB"] = self.old_database
        self.temp_directory.cleanup()

    def post(self, payload: object, content_type: str = "application/json"):
        request = urllib.request.Request(
            self.base_url + "/api/urls",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": content_type},
            method="POST",
        )
        return urllib.request.urlopen(request, timeout=3)

    def get_json(self, path: str) -> tuple[int, dict[str, object]]:
        try:
            response = urllib.request.urlopen(self.base_url + path, timeout=3)
        except urllib.error.HTTPError as error:
            response = error
        return response.code, json.loads(response.read().decode("utf-8"))

    def test_create_redirect_and_analytics(self) -> None:
        response = self.post({"url": "https://example.com/products?id=2"})
        self.assertEqual(response.status, 201)
        created = json.loads(response.read().decode("utf-8"))
        code = created["code"]

        try:
            self.no_redirect.open(self.base_url + "/" + code, timeout=3)
            self.fail("Redirect should be returned to the caller.")
        except urllib.error.HTTPError as error:
            self.assertEqual(error.code, 302)
            self.assertEqual(error.headers["Location"], "https://example.com/products?id=2")

        status, analytics = self.get_json(f"/api/urls/{code}/analytics")
        self.assertEqual(status, 200)
        self.assertEqual(analytics["click_count"], 1)

    def test_rejects_non_http_url(self) -> None:
        try:
            self.post({"url": "javascript:alert(1)"})
            self.fail("Invalid destination should be rejected.")
        except urllib.error.HTTPError as error:
            self.assertEqual(error.code, 400)

    def test_rejects_invalid_json_and_content_type(self) -> None:
        request = urllib.request.Request(
            self.base_url + "/api/urls",
            data=b'{"url":',
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.assertRaises(urllib.error.HTTPError) as malformed:
            urllib.request.urlopen(request, timeout=3)
        self.assertEqual(malformed.exception.code, 400)

        request = urllib.request.Request(
            self.base_url + "/api/urls",
            data=b'{"url":"https://example.com"}',
            headers={"Content-Type": "text/plain"},
            method="POST",
        )
        with self.assertRaises(urllib.error.HTTPError) as wrong_type:
            urllib.request.urlopen(request, timeout=3)
        self.assertEqual(wrong_type.exception.code, 400)

    def test_conflicting_custom_code_returns_conflict(self) -> None:
        first = self.post({"url": "https://example.com", "code": "mycode"})
        first.read()
        with self.assertRaises(urllib.error.HTTPError) as conflict:
            self.post({"url": "https://example.org", "code": "mycode"})
        self.assertEqual(conflict.exception.code, 409)

    def test_missing_short_code_and_analytics_return_not_found(self) -> None:
        status, payload = self.get_json("/missing1")
        self.assertEqual(status, 404)
        self.assertEqual(payload["error"], "not_found")
        status, payload = self.get_json("/api/urls/missing1/analytics")
        self.assertEqual(status, 404)
        self.assertEqual(payload["error"], "not_found")

    def test_health_endpoint(self) -> None:
        status, payload = self.get_json("/health")
        self.assertEqual(status, 200)
        self.assertEqual(payload["status"], "ok")

    def test_persistence_failure_is_reported_as_unavailable(self) -> None:
        database_is_directory = Path(self.temp_directory.name) / "not-a-database"
        database_is_directory.mkdir()
        os.environ["URL_SHORTENER_DB"] = str(database_is_directory)
        request = urllib.request.Request(
            self.base_url + "/api/urls",
            data=json.dumps({"url": "https://example.com"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.assertRaises(urllib.error.HTTPError) as unavailable:
            urllib.request.urlopen(request, timeout=3)
        self.assertEqual(unavailable.exception.code, 503)
        payload = json.loads(unavailable.exception.read().decode("utf-8"))
        self.assertEqual(payload["error"], "persistence_unavailable")


if __name__ == "__main__":
    unittest.main()
