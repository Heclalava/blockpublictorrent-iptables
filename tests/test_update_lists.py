import importlib.util
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    "update_lists", Path(__file__).resolve().parents[1] / "scripts/update_lists.py"
)
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


class HostnameTests(unittest.TestCase):
    def test_plain_domain(self):
        self.assertEqual(module.extract("tracker.example.com", "domains"),
                         "tracker.example.com")

    def test_hosts_file_entry(self):
        self.assertEqual(module.extract("0.0.0.0 example.com", "domains"),
                         "example.com")

    def test_tracker_url(self):
        self.assertEqual(
            module.extract("udp://tracker.example.com:6969/announce", "urls"),
            "tracker.example.com",
        )

    def test_url_with_path_and_port(self):
        self.assertEqual(
            module.extract("https://example.com:8443/path", "domains"),
            "example.com",
        )

    def test_case_and_trailing_dot(self):
        self.assertEqual(module.hostname("Example.COM."),
                         "example.com")

    def test_idna(self):
        self.assertEqual(module.hostname("bücher.com"),
                         "xn--bcher-kva.com")

    def test_local_hostname_rejected(self):
        self.assertIsNone(module.hostname("retracker.local"))

    def test_ip_address_rejected(self):
        self.assertIsNone(module.hostname("192.0.2.1"))

    def test_invalid_hostname_rejected(self):
        for value in ("-bad.example", "bad..example",
                      "bad_domain.example", "bad.example/path"):
            with self.subTest(value=value):
                self.assertIsNone(module.hostname(value))

    def test_comments_and_empty_lines(self):
        for value in ("", "  ", "# comment", "! comment", "; comment"):
            with self.subTest(value=value):
                self.assertIsNone(module.extract(value, "domains"))

    def test_single_label_rejected(self):
        self.assertIsNone(module.hostname("localhost"))


if __name__ == "__main__":
    unittest.main()
