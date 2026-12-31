import importlib.util
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    "update_lists", Path(__file__).resolve().parents[1] / "scripts/update_lists.py"
)
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)

HOSTS_SPEC = importlib.util.spec_from_file_location(
    "manage_hosts", Path(__file__).resolve().parents[1] / "scripts/manage_hosts.py"
)
hosts_module = importlib.util.module_from_spec(HOSTS_SPEC)
HOSTS_SPEC.loader.exec_module(hosts_module)

RESOLVER_SPEC = importlib.util.spec_from_file_location(
    "resolve_trackers", Path(__file__).resolve().parents[1] / "scripts/resolve_trackers.py"
)
resolver_module = importlib.util.module_from_spec(RESOLVER_SPEC)
RESOLVER_SPEC.loader.exec_module(resolver_module)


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


class HostsMigrationTests(unittest.TestCase):
    def setUp(self):
        self.old = "\n".join(
            f"0.0.0.0 old{i}.example.com" for i in range(3000)
        )
        self.new = "\n".join(
            f"0.0.0.0 new{i}.example.com" for i in range(3000)
        )

    def test_first_migration_preserves_unrelated_hosts(self):
        original = (
            "127.0.0.1 localhost.localdomain localhost\n"
            "192.0.2.10 server.example server\n"
            "0.0.0.0 unrelated.example\n"
            + self.old + "\n"
        )
        result = hosts_module.update_hosts(original, self.new, self.old)
        self.assertIn("127.0.0.1 localhost.localdomain localhost", result)
        self.assertIn("192.0.2.10 server.example server", result)
        self.assertIn("0.0.0.0 unrelated.example", result)
        self.assertNotIn("old0.example.com", result)
        self.assertIn("0.0.0.0 new0.example.com", result)

    def test_missing_legacy_list_does_not_remove_existing_entries(self):
        original = "127.0.0.1 localhost\n0.0.0.0 old.example\n"
        result = hosts_module.update_hosts(original, self.new)
        self.assertIn("0.0.0.0 old.example", result)

    def test_repeated_update_replaces_only_managed_block(self):
        original = (
            "127.0.0.1 localhost\n"
            + hosts_module.BEGIN + "\n"
            + self.old + "\n"
            + hosts_module.END + "\n"
            "192.0.2.10 server.example\n"
        )
        result = hosts_module.update_hosts(original, self.new)
        self.assertEqual(result.count(hosts_module.BEGIN), 1)
        self.assertEqual(result.count(hosts_module.END), 1)
        self.assertNotIn("old0.example.com", result)
        self.assertIn("192.0.2.10 server.example", result)

    def test_malformed_markers_are_rejected(self):
        with self.assertRaises(ValueError):
            hosts_module.update_hosts(hosts_module.BEGIN + "\n", self.new)

    def test_invalid_blocklist_is_rejected(self):
        with self.assertRaises(ValueError):
            hosts_module.update_hosts("127.0.0.1 localhost\n", "0.0.0.0 invalid_domain\n")


class TrackerResolutionTests(unittest.TestCase):
    @staticmethod
    def answer(address):
        return [(2, 1, 6, "", (address, 0))]

    def test_resolves_and_deduplicates_ipv4_addresses(self):
        records = {
            "one.example": self.answer("8.8.8.8"),
            "two.example": self.answer("8.8.8.8"),
            "three.example": self.answer("1.1.1.1"),
            "four.example": self.answer("9.9.9.9"),
        }

        def fake_resolver(domain, *args):
            import socket
            if domain not in records:
                raise socket.gaierror()
            return records[domain]

        addresses, failed, resolved = resolver_module.resolve_trackers(
            list(records), resolver=fake_resolver,
            min_resolved_ratio=0.75, min_unique_addresses=3,
        )
        self.assertEqual(addresses, ["1.1.1.1", "8.8.8.8", "9.9.9.9"])
        self.assertEqual(failed, [])
        self.assertEqual(resolved, 4)

    def test_reports_unresolved_domains(self):
        import socket

        def fake_resolver(domain, *args):
            if domain == "missing.example":
                raise socket.gaierror()
            return self.answer("8.8.8.8")

        addresses, failed, resolved = resolver_module.resolve_trackers(
            ["one.example", "missing.example"],
            resolver=fake_resolver,
            min_resolved_ratio=0.5,
            min_unique_addresses=1,
        )
        self.assertEqual(addresses, ["8.8.8.8"])
        self.assertEqual(failed, ["missing.example"])
        self.assertEqual(resolved, 1)

    def test_ignores_non_global_ipv4_addresses(self):
        def fake_resolver(domain, *args):
            if domain == "private.example":
                return self.answer("192.168.1.1")
            return self.answer("8.8.8.8")

        addresses, failed, resolved = resolver_module.resolve_trackers(
            ["public.example", "private.example"],
            resolver=fake_resolver,
            min_resolved_ratio=0.5,
            min_unique_addresses=1,
        )
        self.assertEqual(addresses, ["8.8.8.8"])
        self.assertEqual(failed, ["private.example"])
        self.assertEqual(resolved, 1)

    def test_rejects_low_resolution_ratio(self):
        import socket

        def fake_resolver(domain, *args):
            raise socket.gaierror()

        with self.assertRaisesRegex(ValueError, "domains resolved"):
            resolver_module.resolve_trackers(
                ["one.example", "two.example"],
                resolver=fake_resolver,
                min_resolved_ratio=0.5,
                min_unique_addresses=1,
            )

    def test_rejects_too_few_unique_addresses(self):
        def fake_resolver(domain, *args):
            return self.answer("8.8.8.8")

        with self.assertRaisesRegex(ValueError, "unique IPv4 addresses"):
            resolver_module.resolve_trackers(
                ["one.example", "two.example"],
                resolver=fake_resolver,
                min_resolved_ratio=1.0,
                min_unique_addresses=2,
            )


if __name__ == "__main__":
    unittest.main()
