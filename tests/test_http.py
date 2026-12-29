import unittest
from unittest.mock import patch

import httpx

from boligent.config import AppConfig, NotificationsConfig, SourcesConfig
from boligent.http import get_with_backoff
from boligent.runner import run_once


class TestHttpBackoff(unittest.TestCase):
    def test_403_and_404_fail_fast_without_retrying(self) -> None:
        for status_code in (403, 404):
            calls = 0

            def handler(request: httpx.Request) -> httpx.Response:
                nonlocal calls
                calls += 1
                return httpx.Response(status_code, request=request)

            with httpx.Client(transport=httpx.MockTransport(handler)) as client:
                with patch("boligent.http.time.sleep") as mock_sleep:
                    with self.assertRaises(httpx.HTTPStatusError):
                        get_with_backoff(client, "https://example.com/test", max_attempts=3)

            self.assertEqual(calls, 1, f"HTTP {status_code} should not be retried")
            mock_sleep.assert_not_called()

    def test_429_and_503_retry_and_succeed(self) -> None:
        statuses = [429, 503, 200]
        calls = 0

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal calls
            code = statuses[calls]
            calls += 1
            return httpx.Response(code, text="ok", request=request)

        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            with patch("boligent.http.time.sleep") as mock_sleep:
                resp = get_with_backoff(client, "https://example.com/test", max_attempts=3, base_delay_seconds=0.1)

        self.assertEqual(resp.status_code, 200)
        self.assertEqual(calls, 3)
        self.assertEqual(mock_sleep.call_count, 2)

    def test_network_error_retries_and_succeeds(self) -> None:
        calls = 0

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal calls
            calls += 1
            if calls == 1:
                raise httpx.ConnectError("temporary DNS blip", request=request)
            return httpx.Response(200, text="ok", request=request)

        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            with patch("boligent.http.time.sleep") as mock_sleep:
                resp = get_with_backoff(client, "https://example.com/test", max_attempts=3, base_delay_seconds=0.1)

        self.assertEqual(resp.status_code, 200)
        self.assertEqual(calls, 2)
        self.assertEqual(mock_sleep.call_count, 1)

    def test_run_once_records_403_status_and_respects_skip_sources(self) -> None:
        cfg = AppConfig(
            sources=SourcesConfig(enabled=["boligportal", "kereby"], max_pages_per_source=1),
            notifications=NotificationsConfig(console=False),
        )

        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(403, request=request)

        with patch(
            "boligent.runner.build_http_client",
            return_value=httpx.Client(transport=httpx.MockTransport(handler)),
        ):
            summary = run_once(cfg, dry_run=True, skip_sources={"kereby"})

        self.assertEqual(len(summary.source_results), 1)
        res = summary.source_results[0]
        self.assertEqual(res.source, "boligportal")
        self.assertEqual(res.status_code, 403)
        self.assertIsNotNone(res.error)


if __name__ == "__main__":
    unittest.main()
