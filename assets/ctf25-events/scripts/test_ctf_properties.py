import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import ctf_properties as p


class PropertiesTests(unittest.TestCase):
    def test_wire_layouts(self):
        samples = (
            ("values", "01000000 02000000 00000000 00000000 00000000 "
             "01000000 00000000 08000000 6e0061006d0065006400200041005600",
             [(0, "", 0), (1, "named AV", 0)]),
            ("strings", "06000000 02000000 00000000 00000000 00000000 "
             "01000000 09000000 6800610073002000760061006c0075006500 "
             "08000000 6e0061006d0065006400200041005300",
             [(0, "", ""), (1, "named AS", "has value")]),
            ("flags", "08000000 02000000 04000000 01000000 01000000 4600 "
             "02000000 00000000 00000000",
             [(4, "F", True), (2, "", False)]),
        )
        for kind, wire, records in samples:
            with self.subTest(kind=kind):
                payload = bytes.fromhex(wire)
                expected = [{"index": index, "name": name, "value": value}
                            for index, name, value in records]
                decoded = p.decode(kind, payload)
                self.assertEqual(decoded["records"], expected)
                if kind == "flags":
                    self.assertTrue(all(type(record["value"]) is bool for record in decoded["records"]))
                self.assertEqual(p.encode(decoded), payload)
                with self.assertRaises(ValueError):
                    p.decode(kind, payload[:-1])

    def test_cli_export_build_and_verify(self):
        source_doc = {"format": p.FORMAT, "kind": "strings", "records": [
            {"index": 17, "name": "消息", "value": "你好 🌱"},
            {"index": 2, "name": "", "value": ""},
        ]}
        payload = p.encode(source_doc)
        script = [sys.executable, "-B", "-X", "utf8", str(Path(p.__file__))]
        with tempfile.TemporaryDirectory() as folder:
            capture = Path(folder) / "capture.json"
            view = Path(folder) / "view.json"
            output = Path(folder) / "candidate.json"
            doc = p.clipboard_document("strings", payload)
            doc["Formats"] += p.clipboard_document("flags", bytes.fromhex("08000000 00000000"))["Formats"]
            p.write_json(capture, doc)

            def run(*args):
                return subprocess.run(script + [str(arg) for arg in args], capture_output=True,
                                      encoding="utf-8")

            result = run("export", capture, view)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(view.exists())
            result = run("export", capture, view, "--kind", "strings")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(view.read_text(encoding="utf-8")), source_doc)
            view.write_text(view.read_text(encoding="utf-8"), encoding="utf-16")
            review = Path(folder) / "review.json"
            result = run("build", view, output, "--review", "--review-output", review)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), source_doc)
            self.assertEqual(json.loads(review.read_text(encoding="utf-8")), source_doc)
            self.assertEqual(p.read_clipboard(output, None), ("strings", payload))
            output.write_text(output.read_text(encoding="utf-8"), encoding="utf-16")
            self.assertEqual(run("verify", output).returncode, 0)
            self.assertNotEqual(run("build", view, view).returncode, 0)

            doc["Formats"][0]["SHA256"] = "bad"
            p.write_json(capture, doc)
            self.assertIn("SHA-256 mismatch", run("verify", capture, "--kind", "strings").stderr)

    def test_invalid_property_edits(self):
        for kind, value in (("values", True), ("values", 1.5), ("values", 2**31),
                            ("strings", 0), ("flags", 1)):
            with self.subTest(kind=kind, value=value), self.assertRaises(ValueError):
                p.encode({"format": p.FORMAT, "kind": kind, "records": [
                    {"index": 0, "name": "", "value": value},
                ]})
        with self.assertRaisesRegex(ValueError, "duplicate property index"):
            p.encode({"format": p.FORMAT, "kind": "values", "records": [
                {"index": 4, "name": "first", "value": -32},
                {"index": 4, "name": "second", "value": 0},
            ]})
