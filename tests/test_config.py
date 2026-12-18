import json
import tempfile
import unittest
from pathlib import Path

from issue_radar.config import load_config


class LoadConfigTest(unittest.TestCase):
    def write(self, data) -> Path:
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as handle:
            json.dump(data, handle)
        self.addCleanup(Path(handle.name).unlink)
        return Path(handle.name)

    def test_query_excludes_own_and_listed_owners_and_requires_public(self):
        config = load_config(self.write({"user": "me", "exclude_owners": ["my-org"]}))
        self.assertEqual(config.search_query(), "author:me is:issue is:public -user:me -user:my-org")
        self.assertEqual(config.excluded_owners, frozenset({"me", "my-org"}))

    def test_override_replaces_user(self):
        config = load_config(self.write({"user": "me"}), user_override="other")
        self.assertEqual(config.user, "other")

    def test_rejects_bad_values(self):
        for data in (
            {},
            {"user": "bad user"},
            {"user": "me", "stale_days": 0},
            {"user": "me", "exclude_owners": "org"},
        ):
            with self.subTest(data=data), self.assertRaises(ValueError):
                load_config(self.write(data))


if __name__ == "__main__":
    unittest.main()
