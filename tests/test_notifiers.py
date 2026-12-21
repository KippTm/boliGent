import json
import unittest

import httpx

from boligent.config import NtfyConfig, TelegramConfig
from boligent.models import Listing
from boligent.notifiers.ntfy import NtfyNotifier
from boligent.notifiers.telegram import TelegramNotifier
from boligent.store import ListingDiff


class TestNotifiers(unittest.TestCase):
    def _sample_diff(self) -> ListingDiff:
        return ListingDiff(
            kind="new",
            listing=Listing(
                source="boligportal",
                external_id="42",
                title="2-værelses på Nørrebro <lys & lækker>",
                url="https://www.boligportal.dk/lejligheder/42",
                rent_dkk=8900,
                aconto_dkk=700,
                sqm=56.0,
                rooms=2.0,
                postal_code=2200,
                city_area="København N",
                is_unlimited=True,
            ),
        )

    def test_ntfy_json_payload_handles_utf8_and_click(self) -> None:
        captured: list[dict] = []

        def handler(request: httpx.Request) -> httpx.Response:
            captured.append(json.loads(request.content.decode("utf-8")))
            return httpx.Response(200, json={"id": "ok"})

        notifier = NtfyNotifier(NtfyConfig(enabled=True, topic="secret-cph-topic", priority="high"))
        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            notifier.send_diff(client, self._sample_diff())

        self.assertEqual(len(captured), 1)
        payload = captured[0]
        self.assertEqual(payload["topic"], "secret-cph-topic")
        self.assertEqual(payload["priority"], 4)
        self.assertEqual(payload["click"], "https://www.boligportal.dk/lejligheder/42")
        self.assertIn("Nørrebro", payload["message"])
        self.assertIn("9.600 kr/md", payload["message"])

    def test_telegram_html_escaping_and_endpoint(self) -> None:
        captured: list[tuple[str, dict]] = []

        def handler(request: httpx.Request) -> httpx.Response:
            captured.append((str(request.url), json.loads(request.content.decode("utf-8"))))
            return httpx.Response(200, json={"ok": True})

        notifier = TelegramNotifier(TelegramConfig(enabled=True, bot_token="123:ABC", chat_id="999"))
        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            notifier.send_diff(client, self._sample_diff())

        self.assertEqual(len(captured), 1)
        url, body = captured[0]
        self.assertEqual(url, "https://api.telegram.org/bot123:ABC/sendMessage")
        self.assertEqual(body["chat_id"], "999")
        self.assertEqual(body["parse_mode"], "HTML")
        self.assertIn("&lt;lys &amp; lækker&gt;", body["text"])
        self.assertIn('href="https://www.boligportal.dk/lejligheder/42"', body["text"])


if __name__ == "__main__":
    unittest.main()
