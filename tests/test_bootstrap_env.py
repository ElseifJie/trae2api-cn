"""The optional .env bootstrap helper never ships or overwrites real secrets."""

from __future__ import annotations

import os
import stat
import tempfile
import unittest
from pathlib import Path

from scripts.bootstrap_env import PLACEHOLDER_LINE, bootstrap


class BootstrapEnvTests(unittest.TestCase):
    def _write_template(self, root: Path) -> None:
        (root / ".env.example").write_text(
            "TRAE_AUTH_SOURCE=web-login\n"
            f"{PLACEHOLDER_LINE}\n"
            "PORT=8000\n",
            encoding="utf-8",
        )

    def test_creates_env_with_a_random_key_and_private_permissions(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self._write_template(root)

            path, changed = bootstrap(root)

            self.assertTrue(changed)
            self.assertEqual(path, root / ".env")
            text = path.read_text(encoding="utf-8")
            self.assertNotIn(PLACEHOLDER_LINE, text)
            self.assertIn("TRAE_AUTH_SOURCE=web-login\n", text)
            self.assertIn("PORT=8000\n", text)
            key = [line for line in text.splitlines() if line.startswith("RELAY_API_KEYS=")][0]
            self.assertEqual(len(key.split("=", 1)[1]), 64)
            if os.name == "posix":
                self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            # The checked-in template itself must never gain a generated key.
            self.assertIn(PLACEHOLDER_LINE, (root / ".env.example").read_text(encoding="utf-8"))

    def test_existing_configured_env_is_not_modified(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self._write_template(root)
            configured = "RELAY_API_KEYS=already-configured\nTRAE_TOKEN=keep-me\n"
            (root / ".env").write_text(configured, encoding="utf-8")

            path, changed = bootstrap(root)

            self.assertFalse(changed)
            self.assertEqual(path.read_text(encoding="utf-8"), configured)

    def test_existing_placeholder_key_is_replaced_without_touching_other_lines(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self._write_template(root)
            (root / ".env").write_text(
                "TRAE_TOKEN=keep-me\n" f"{PLACEHOLDER_LINE}\n", encoding="utf-8"
            )

            path, changed = bootstrap(root)

            self.assertTrue(changed)
            text = path.read_text(encoding="utf-8")
            self.assertIn("TRAE_TOKEN=keep-me\n", text)
            self.assertNotIn(PLACEHOLDER_LINE, text)


if __name__ == "__main__":
    unittest.main()
