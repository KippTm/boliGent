from pathlib import Path
import tempfile
import unittest

from boligent.config import ConfigError, load_config

REPO_ROOT = Path(__file__).resolve().parent.parent


class TestConfig(unittest.TestCase):
    def test_example_config_loads_with_expected_defaults(self) -> None:
        cfg = load_config(REPO_ROOT / "config.example.yml")
        self.assertEqual(cfg.search.max_price_dkk, 12000)
        self.assertEqual(cfg.search.min_sqm, 50)
        self.assertIn("kereby", cfg.sources.enabled)
        postcodes = cfg.search.resolved_postcodes()
        self.assertIn(2000, postcodes)  # Frederiksberg included
        self.assertIn(2200, postcodes)  # Nørrebro included
        self.assertNotIn(2700, postcodes)  # Brønshøj excluded
        self.assertNotIn(2720, postcodes)  # Vanløse excluded

    def test_missing_file_raises_friendly_error(self) -> None:
        with self.assertRaises(ConfigError):
            load_config("/nonexistent/path/config.yml")

    def test_enabled_ntfy_without_topic_fails_validation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "bad.yml"
            p.write_text("notifications:\n  ntfy:\n    enabled: true\n    topic: ''\n", encoding="utf-8")
            with self.assertRaises(ConfigError) as ctx:
                load_config(p)
            self.assertIn("topic", str(ctx.exception))

    def test_enabled_telegram_without_chat_id_fails_validation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "bad.yml"
            p.write_text(
                "notifications:\n  telegram:\n    enabled: true\n    bot_token: 'abc:123'\n    chat_id: ''\n",
                encoding="utf-8",
            )
            with self.assertRaises(ConfigError) as ctx:
                load_config(p)
            self.assertIn("chat_id", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
