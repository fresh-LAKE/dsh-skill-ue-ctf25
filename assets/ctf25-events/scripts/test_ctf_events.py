"""Regression checks; all generated data and mock bridge exports stay in temp dirs.

Run: python -B -m unittest discover -s scripts -p test_ctf_events.py
"""
import base64
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import ctf_events as c
import ctf_event_ir as ir
from ctf_expression import decode_expression, encode_expression


NATIVE_SAMPLE = c.REF / "verification-samples" / "rounding-expressions.json"


class EventTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="ue-ctf25-test-")
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)

    def package(self, rec=None):
        rec = rec or c.template("flag_on")
        rec.obj = 0
        return c.Package(bytes([6, 4, 1, 0]), 0x30,
                         [c.new_event([rec], [])], [c.Obj(0, 2, "Mario")],
                         b"TYAL" + struct.pack("<I", len(c.TYAL)) + c.TYAL + b"!DNE")

    def candidate(self):
        out = self.folder / "candidate.json"
        self.package().save(out)
        return out

    def recipe_source(self):
        package = c.Package.load(NATIVE_SAMPLE)
        package.objects.append(c.Obj(2, 3, "Group.Water", group_id=5))
        return package.to_bytes()

    def test_all_source_roundtrips_and_templates(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(c.main(["ctf_events.py", "selftest"]), 0)

    def test_native_calculation_capture_roundtrips_and_assembles(self):
        source = c.REF / "verification-samples/calculation-expressions.json"
        payload = c.read_payload(source)
        native = c.Package.from_bytes(payload)
        clipboard = json.loads(source.read_text(encoding="utf-8-sig"))
        text = next(f for f in clipboard["Formats"] if f["Id"] == 13)
        lines = base64.b64decode(text["Base64"]).decode("utf-16-le").splitlines()
        expressions = [line.split(" to ", 1)[1] for line in lines if " to " in line]
        self.assertEqual(len(expressions), 5)
        specs = []
        for action, expression in zip(native.events[0].acts, expressions):
            kind = "s" if action.op == 49 else "n"
            self.assertEqual(encode_expression(expression, kind), action.params[1].body)
            index, = struct.unpack_from("<I", action.params[0].body)
            specs.append({"template": "set_string_61" if kind == "s" else "set_value_50",
                          "object": native.objects[0].name,
                          "edit": {"variable_index": index, "expression": expression}})
        recipe = {"format": ir.RECIPE_FORMAT, "events": [
            {"conditions": [{"template": "always"}], "actions": specs},
        ]}
        assembled = ir.compile_recipe(payload, recipe).to_bytes()
        generated = c.Package.from_bytes(assembled).events[0]
        original = native.events[0]
        # A standalone recipe creates a new event ID; compare the records it contains.
        self.assertEqual([r.to_bytes() for r in generated.conds + generated.acts],
                         [r.to_bytes() for r in original.conds + original.acts])
        view = ir.export_view(payload)
        self.assertEqual(ir.build_package(payload, view).to_bytes(), payload)
        action = view["events"][0]["actions"][1]["edit"]
        action["expression"] = action["expression"].replace("12345", "67890")
        edited = ir.build_package(payload, view).to_bytes()
        self.assertEqual(ir.export_view(edited)["events"][0]["actions"][1]["edit"], action)
        action["expression"] += ' + "longer"'
        with self.assertRaisesRegex(ValueError, "expression size changed"):
            ir.build_package(payload, view)

    def test_native_rounding_expression(self):
        source = c.REF / "verification-samples/rounding-expressions.json"
        action = c.Package.load(source).events[0].acts[0]
        expression = "Round(2.5) + Floor(2.5) + Ceil(2.5) + Min(0, 1) + Max(0, 1)"
        self.assertEqual(decode_expression(action.params[1].body, "n"), expression)
        self.assertEqual(encode_expression(expression, "n"), action.params[1].body)

    def test_position_comparisons_preserve_the_active_filter(self):
        recipe = {"format": ir.RECIPE_FORMAT, "events": [
            {"conditions": [
                {"template": "keyboard_press", "edit": {"key_code": 69}},
                {"template": "cmp_x_position", "object": "Marker",
                 "edit": {"operator": ">", "value": 80}},
                {"template": "cmp_y_position", "object": "Marker",
                 "edit": {"operator": "<=", "expression": "60 + 32"}},
            ], "actions": [{"template": "add_value_50", "object": "Marker",
                            "edit": {"variable_index": 0, "value": 1}}]}]}
        package = ir.compile_recipe(None, recipe, active_names=["Marker"])
        payload = package.to_bytes()
        event = ir.export_view(payload)["events"][0]
        self.assertEqual([r["opcode"] for r in event["conditions"]], [-1, -17, -16])
        self.assertEqual(event["conditions"][1]["edit"], {"operator": ">", "value": 80})
        self.assertEqual(event["conditions"][2]["edit"], {"operator": "<=", "expression": "60 + 32"})
        self.assertTrue(all(r["object"] == "Marker" for r in event["conditions"][1:] + event["actions"]))
        self.assertEqual(ir.build_package(payload, ir.export_view(payload)).to_bytes(), payload)

    def test_set_flag_off_roundtrip(self):
        action = {"template": "set_flag_off", "object": "Active", "edit": {"flag_index": 7}}
        recipe = {"format": ir.RECIPE_FORMAT, "events": [
            {"conditions": [{"template": "always"}], "actions": [action]}]}
        payload = ir.compile_recipe(c.read_payload(NATIVE_SAMPLE), recipe).to_bytes()
        view = ir.export_view(payload)
        edit = view["events"][0]["actions"][0]["edit"]
        self.assertEqual(edit, {"flag_index": 7})
        edit["flag_index"] = 31
        result = ir.build_package(payload, view).events[0].acts[0]
        self.assertEqual(result.op, 36)
        self.assertEqual(struct.unpack_from("<I", result.params[0].body, 8)[0], 31)

    def test_new_expression_combination_and_integer_division_tokens(self):
        source = NATIVE_SAMPLE
        expression = "30.0 * Sin(45 + (5 * 1.0) / 2) + Abs(-1)"
        doc = {"format": ir.RECIPE_FORMAT, "events": [
            {"conditions": [{"template": "cmp_value_53", "object": "Active",
                             "edit": {"variable_index": 0, "operator": "<>",
                                      "expression": "5 / 2"}}],
             "actions": [{"template": "add_value_50", "object": "Active",
                          "edit": {"variable_index": 0, "expression": expression}}]},
        ]}
        output = ir.compile_recipe(c.read_payload(source), doc).to_bytes()
        view = ir.export_view(output)["events"][0]
        self.assertEqual(view["conditions"][0]["edit"],
                         {"variable_index": 0, "operator": "<>", "expression": "5 / 2"})
        self.assertEqual(view["actions"][0]["edit"]["expression"], expression)
        integers = encode_expression("5 / 2", "n")
        decimals = encode_expression("5 / 2.0", "n")
        self.assertEqual(decode_expression(integers, "n"), "5 / 2")
        self.assertEqual(decode_expression(decimals, "n"), "5 / 2.0")
        self.assertEqual(len(decimals) - len(integers), 8)

    def test_expression_diagnostics_for_invalid_or_unmapped_syntax(self):
        for expression, error in [
            ('AltValN("Active", 0)', "object references require object bindings"),
            ("Sin(1, 2)", "expected"),
            ('Sin("1")', "argument 1 needs a number"),
            ('"a" + 1', "requires two numbers"),
            ("(1 + 2", "expected"),
        ]:
            with self.subTest(expression=expression), self.assertRaisesRegex(ValueError, error):
                encode_expression(expression, "n")

    def test_recipe_binds_qualifier_and_reuses_templates_independently(self):
        payload = self.recipe_source()
        doc = {
            "format": ir.RECIPE_FORMAT,
            "events": [
                {
                    "conditions": [
                        {"template": "overlap_group", "object": "Active", "other": "Group.Water"},
                    ],
                    "actions": [
                        {"template": "set_value_50", "object": "Active",
                         "edit": {"variable_index": 45, "value": value}},
                    ],
                }
                for value in (72, -1)
            ],
        }
        built = ir.compile_recipe(payload, doc).to_bytes()
        view = ir.export_view(built)
        self.assertEqual(view["objects"], [
            {"id": 0, "name": "Active", "qualifier": None},
            {"id": 1, "name": "Group.Water", "qualifier": 5},
        ])
        self.assertEqual([event["actions"][0]["edit"]["value"] for event in view["events"]],
                         [72, -1])
        self.assertTrue(all(event["conditions"][0]["params"][0]["object"] == "Group.Water"
                            for event in view["events"]))
        events = c.Package.from_bytes(built).events
        self.assertEqual([struct.unpack_from("<HH", event.header, 10) for event in events],
                         [(1, 0), (2, 1)])
        self.assertEqual(ir.build_package(built, view).to_bytes(), built)

    def test_recipe_rejects_wrong_template_kind_and_object(self):
        payload = self.recipe_source()
        action = {"template": "set_flag_on", "object": "Group.Water"}
        doc = {"format": ir.RECIPE_FORMAT, "events": [
            {"conditions": [{"template": "flag_on", "object": "Active", "edit": {"flag_index": 0}}], "actions": [action]}]}
        with self.assertRaisesRegex(ValueError, "object must name an Active"):
            ir.compile_recipe(payload, doc)
        action.update(object="Active", template="flag_on")
        with self.assertRaisesRegex(ValueError, "wrong template kind"):
            ir.compile_recipe(payload, doc)

    def test_recipe_loop_roundtrip_and_trigger_position(self):
        payload = self.recipe_source()
        name = "更新🌱"
        doc = {"format": ir.RECIPE_FORMAT, "events": [
            {"conditions": [{"template": "run_once"}], "actions": [
                {"template": "start_loop", "edit": {"loop_name": name, "loop_count": 2}},
            ]},
            {"conditions": [{"template": "on_loop", "edit": {"loop_name": name}}], "actions": [
                {"template": "add_value_50", "object": "Active",
                 "edit": {"variable_index": 29, "value": 1}},
            ]},
        ]}
        built = ir.compile_recipe(payload, doc).to_bytes()
        view = ir.export_view(built)
        self.assertEqual(view["events"][0]["actions"][0]["edit"],
                         {"loop_name": name, "loop_count": 2})
        self.assertEqual(view["events"][1]["conditions"][0]["edit"], {"loop_name": name})
        self.assertEqual(ir.build_package(built, view).to_bytes(), built)
        old_view = json.loads(json.dumps(view))
        old_view["events"][0]["actions"][0].update(name="Unknown opcode", edit={})
        old_view["events"][1]["conditions"][0]["edit"] = {}
        self.assertEqual(ir.build_package(built, old_view).to_bytes(), built)
        doc["events"][1]["conditions"].insert(0, {"template": "always"})
        with self.assertRaisesRegex(ValueError, "first condition"):
            ir.compile_recipe(payload, doc)
        view["events"][1]["conditions"][0]["edit"]["loop_name"] = "short"
        with self.assertRaisesRegex(ValueError, "name length"):
            ir.build_package(built, view)

    def test_recipe_foreach_and_negated_overlap(self):
        payload = self.recipe_source()
        ref = {"loop_name": "swim_test"}
        doc = {"format": ir.RECIPE_FORMAT, "events": [
            {"conditions": [{"template": "always"}], "actions": [
                {"template": "start_foreach", "object": "Active", "edit": ref},
            ]},
            {"conditions": [
                {"template": "on_foreach", "object": "Active", "edit": ref},
                {"template": "not_overlap_group", "object": "Active", "other": "Group.Water"},
            ], "actions": []},
        ]}
        view = ir.export_view(ir.compile_recipe(payload, doc).to_bytes())
        self.assertEqual(view["events"][0]["actions"][0]["edit"], ref)
        self.assertEqual(view["events"][1]["conditions"][0]["edit"], ref)
        overlap = view["events"][1]["conditions"][1]
        self.assertTrue(overlap["negated"])
        self.assertEqual(overlap["params"][0]["object"], "Group.Water")

    def test_invalid_envelope_is_rejected(self):
        path = self.candidate()
        original = json.loads(path.read_text(encoding="utf-8"))
        for key, value in [("SHA256", "0" * 64), ("Length", 1), ("Base64", "!!!")]:
            with self.subTest(key=key):
                doc = json.loads(json.dumps(original))
                doc["Formats"][0][key] = value
                path.write_text(json.dumps(doc), encoding="utf-8")
                with self.assertRaises(ValueError):
                    c.Package.load(path)
        original["Formats"] *= 2
        path.write_text(json.dumps(original), encoding="utf-8")
        with self.assertRaises(ValueError):
            c.Package.load(path)

    def test_invalid_binary_lengths_are_rejected(self):
        original = self.package().to_bytes()
        # Event, record and parameter lengths respectively; none may be trusted
        # without checking the enclosing record boundary and count.
        for offset, fmt, value in [(24, "<h", -14), (38, "<H", 16),
                                   (54, "<H", 36), (54, "<H", 0)]:
            with self.subTest(offset=offset, value=value):
                data = bytearray(original)
                struct.pack_into(fmt, data, offset, value)
                with self.assertRaises(ValueError):
                    c.Package.from_bytes(data)
        end = 24 + struct.unpack_from("<I", original, 20)[0]
        data = bytearray(original[:end] + b"\0\0" + original[end:])
        struct.pack_into("<I", data, 20, end - 24 + 2)
        with self.assertRaises(ValueError):
            c.Package.from_bytes(data)

    def test_missing_embedded_object_and_duplicate_ids(self):
        pkg = self.package(c.template("overlap_group"))
        self.assertTrue(any("t1 object id" in e for e in pkg.verify()))
        pkg.objects.append(c.Obj(2, 3, "Group.Water", group_id=5))
        self.assertEqual(pkg.verify(), [])
        pkg.objects.append(c.Obj(2, 2, "Duplicate"))
        self.assertTrue(any("duplicate" in e for e in pkg.verify()))

    def test_immediate_check_uses_child_flag(self):
        rec = c.Rec(True, bytearray.fromhex(
            "1000fffff0ff00000000200000000000"), [])
        pkg = self.package(rec)
        struct.pack_into("<H", pkg.events[0].header, 8, 1)
        self.assertEqual(pkg.verify(), [])  # Group hierarchy alone is allowed.
        struct.pack_into("<H", pkg.events[0].header, 4, 0x8000)
        self.assertTrue(any("immediate" in e for e in pkg.verify()))
        struct.pack_into("<H", pkg.events[0].header, 8, 0)
        self.assertTrue(any("immediate" in e for e in pkg.verify()))

    def test_empty_icon_payload_roundtrips(self):
        pkg = self.package()
        pkg.objects[0].icon_tag = b"OIC2"
        data = pkg.to_bytes()
        self.assertEqual(c.Package.from_bytes(data).to_bytes(), data)

    def test_action_names_do_not_use_condition_opcodes(self):
        rec = c.Rec(False, bytearray(14), [])
        struct.pack_into("<hh", rec.header, 2, -1, -1)
        self.assertTrue(rec.text({0: "Mario"}).startswith("? "))

    def test_truncated_metadata_is_rejected(self):
        data = self.package().to_bytes()
        for marker, offset in [(b"SJBO", 8), (b"TYAL", 8)]:
            bad = bytearray(data)
            struct.pack_into("<I", bad, data.index(marker) + offset - 4, 0x7fffffff)
            with self.subTest(marker=marker), self.assertRaises(ValueError):
                c.Package.from_bytes(bad)

    def test_selftest_does_not_skip_bad_events(self):
        path = self.candidate()
        doc = json.loads(path.read_text(encoding="utf-8"))
        doc["Formats"][0]["SHA256"] = "0" * 64
        path.write_text(json.dumps(doc), encoding="utf-8")
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(c.main(["ctf_events.py", "selftest", str(path)]), 1)
        self.assertIn("FAIL candidate.json", output.getvalue())

    def test_diff_accepts_windows_drive_colons(self):
        pkg = self.package()
        output = io.StringIO()
        with patch.object(c.Package, "load", return_value=pkg) as load, \
                contextlib.redirect_stdout(output):
            self.assertEqual(c.main(["ctf_events.py", "diff",
                                     r"D:\some folder\left.json:0",
                                     r"C:\right.json:0"]), 0)
        self.assertEqual(load.call_args_list[0].args, (r"D:\some folder\left.json",))
        self.assertEqual(load.call_args_list[1].args, (r"C:\right.json",))

    def test_standalone_flag_action_passes_both_verifiers(self):
        out = self.folder / "candidate.json"
        recipe = self.folder / "recipe.json"
        recipe.write_text(json.dumps({"format": ir.RECIPE_FORMAT, "events": [
            {"conditions": [{"template": "always"}], "actions": [
                {"template": "set_flag_on", "object": "Active", "edit": {"flag_index": 0}}]}]}), encoding="utf-8")
        for script, args in [("ctf_event_ir.py", ["standalone", str(recipe), str(out), "--active", "Active"]),
                             ("ctf_events.py", ["verify", str(out)]),
                             ("verify_events.py", [str(out)])]:
            result = subprocess.run([sys.executable, "-B", "-X", "utf8",
                                     str(c.HERE / script), *args],
                                    capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_preflight_cli_routes_and_review(self):
        script = [sys.executable, "-B", "-X", "utf8", str(c.HERE / "ctf_event_ir.py")]
        source = NATIVE_SAMPLE
        recipe = self.folder / "recipe.json"
        output = self.folder / "reviewed.json"
        action = {"template": "set_value_50", "object": "Active",
                  "edit": {"variable_index": 0, "expression": "30 * Sin(90)"}}
        doc = {"format": ir.RECIPE_FORMAT, "events": [
            {"conditions": [{"template": "always"}], "actions": [action]},
        ]}

        def run(*arguments):
            return subprocess.run(script + [str(arg) for arg in arguments],
                                  capture_output=True, text=True, encoding="utf-8")

        for overrides, status, code in [
            ({}, "ready", None),
            ({"object": "NewActive"}, "needs_input", "object_missing"),
            ({"object": ""}, "needs_input", "object_name_required"),
            ({"template": "unmapped_operation"}, "needs_rule", "unknown_template"),
            ({"edit": {"variable_index": 0, "expression": 'X("Active")'}},
             "needs_rule", "unmapped_expression"),
            ({"edit": {"variable_index": 0, "expression": "Sin("}},
             "correct_plan", "invalid_plan"),
        ]:
            with self.subTest(overrides=overrides):
                doc["events"][0]["actions"] = [{**action, **overrides}]
                recipe.write_text(json.dumps(doc), encoding="utf-8")
                result = run("preflight", "assemble", source, recipe)
                report = json.loads(result.stdout)
                self.assertEqual(result.returncode, int(code is not None))
                self.assertEqual(report["status"], status)
                self.assertEqual(report.get("code"), code)
                if code is not None:
                    self.assertTrue(report["next"])
                self.assertFalse(output.exists())

        doc["events"][0]["actions"] = [action]
        recipe.write_text(json.dumps(doc), encoding="utf-8")
        result = run("preflight", "standalone", recipe)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["code"], "object_undeclared")
        result = run("preflight", "standalone", recipe, "--active", "Active")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(json.loads(result.stdout)["route"], "standalone")

        doc["events"][0]["conditions"] = [
            {"template": "overlap_group", "object": "Active", "other": "Group.Gravity"}
        ]
        recipe.write_text(json.dumps(doc), encoding="utf-8")
        result = run("preflight", "standalone", recipe, "--active", "Active")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["code"], "target_export_required")
        doc["events"][0]["conditions"] = [{"template": "always"}]
        recipe.write_text(json.dumps(doc), encoding="utf-8")

        result = run("assemble", source, recipe, output, "--review")
        self.assertEqual(result.returncode, 0, result.stderr)
        review = json.loads(result.stdout)
        self.assertEqual(review["verification"], "local_structure")
        emitted = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual(review["payload_sha256"], emitted["Formats"][0]["SHA256"])
        self.assertEqual(review["events"][0]["actions"][0]["edit"], action["edit"])

        view = ir.export_view(c.read_payload(output))
        view["events"][0]["actions"][0]["edit"]["expression"] = "30 * Sin(45)"
        recipe.write_text(json.dumps(view), encoding="utf-8")
        result = run("preflight", "build", output, recipe)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["route"], "build")
        edited = self.folder / "edited.json"
        result = run("build", output, recipe, edited, "--review")
        self.assertEqual(result.returncode, 0, result.stderr)
        edit = json.loads(result.stdout)["events"][0]["actions"][0]["edit"]
        self.assertEqual(edit, {"variable_index": 0, "expression": "30 * Sin(45)"})

        result = run("objects", source)
        self.assertEqual([obj["name"] for obj in json.loads(result.stdout)], ["Active"])
        result = run("templates", "--find", "set alterable value")
        self.assertIn("set_value_50", json.loads(result.stdout))
        self.assertNotIn("overlap_group", json.loads(result.stdout))

        expression_file = self.folder / "expression.txt"
        expression = '270 + 30 * Sin(Alterable Value B("重力控制器") * Alterable Value A("重力控制器"))'
        for encoding in ("utf-8-sig", "utf-16"):
            with self.subTest(encoding=encoding):
                expression_file.write_text(expression + "\n", encoding=encoding)
                result = run("check-expression", "--file", expression_file)
                self.assertEqual(result.returncode, 0, result.stderr)
        result = run("check-expression", "AltValN(Active, 102)")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("check-expression --file PATH", result.stderr)

        action["object"] = "测试对象"
        doc["events"][0]["actions"] = [action]
        recipe.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-16")
        review_file = self.folder / "review.json"
        for conflicting in (recipe, output):
            result = run("standalone", recipe, output, "--active", "测试对象",
                         "--review-output", conflicting)
            self.assertNotEqual(result.returncode, 0)
        result = run("standalone", recipe, output, "--active", "测试对象",
                     "--review-output", review_file)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("测试对象", review_file.read_text(encoding="utf-8"))
        output.write_text(output.read_text(encoding="utf-8"), encoding="utf-16")
        self.assertEqual(c.Package.load(output).objects[0].name, "测试对象")
        verification = subprocess.run([sys.executable, "-B", str(c.HERE / "verify_events.py"),
                                       str(output)], capture_output=True)
        self.assertEqual(verification.returncode, 0, verification.stderr)

    def test_alterable_value_expressions_bind_and_round_trip(self):
        source = (c.HERE.parents[1] / "ue-ctf25" / "references" / "original-captures"
                  / "mario-movement.clipboard")
        package = c.Package.load(source)
        names = {0: "Mario"}
        for event, action, text in [
            (5, 0, 'AltValN("Mario", 102) mod 360'),
            (153, 1, 'AltValN("Mario", 102) + 90 * Alterable Value AS("Mario")'),
        ]:
            payload = package.events[event].acts[action].params[1].body
            self.assertEqual(encode_expression(text, "n", {"Mario": 0}.__getitem__), payload)
            self.assertEqual(decode_expression(payload, "n", names), text)

        text = 'Abs(AltValN("重力控制器", 100 + 2)) + Alterable Value A("Actor")'
        comparison = {"template": "cmp_value_50", "object": "Actor",
                      "edit": {"variable_index": 1, "operator": "=", "expression": text}}
        doc = {"format": ir.RECIPE_FORMAT, "events": [
            {"conditions": [comparison], "actions": []},
        ]}
        with self.assertRaisesRegex(ir.PlanIssue, "重力控制器"):
            ir.compile_recipe(None, doc, active_names=["Actor"])
        result = ir.compile_recipe(None, doc, active_names=["Actor", "重力控制器"])
        self.assertEqual([(obj.id, obj.name) for obj in result.objects],
                         [(0, "Actor"), (1, "重力控制器")])
        payload = result.to_bytes()
        view = ir.export_view(payload)
        self.assertEqual(view["events"][0]["conditions"][0]["edit"]["expression"], text)
        self.assertEqual(ir.build_package(payload, view).to_bytes(), payload)

    @unittest.skipUnless(os.name == "nt" and shutil.which("powershell.exe"),
                         "requires Windows PowerShell; uses a mock bridge only")
    def test_import_wrapper_export_handling(self):
        candidate = self.candidate()
        # An old future-dated export must not hide the newly created readback.
        old = self.folder / "ctf-clipboard-old.json"
        shutil.copyfile(candidate, old)
        os.utime(old, (2200000000, 2200000000))
        bridge_dir = self.folder / "bridge"
        bridge_dir.mkdir()
        bridge = bridge_dir / "MockBridge.ps1"
        wrapper = c.HERE / "ImportAndVerify.ps1"
        for scenario, statement, expected in [
            ("success", "", 0),
            ("export_failure", "exit 7", 1),
            ("ambiguous", "Copy-Item -LiteralPath $source -Destination (Join-Path $OutputDirectory 'ctf-clipboard-extra.json')", 1),
            ("corrupt", "$doc = Get-Content -LiteralPath $dest -Raw | ConvertFrom-Json; $doc.Formats[0].SHA256 = 'bad'; $doc | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $dest -Encoding UTF8", 1),
        ]:
            with self.subTest(scenario=scenario):
                for name in ("ctf-clipboard-new.json", "ctf-clipboard-extra.json"):
                    (self.folder / name).unlink(missing_ok=True)
                bridge.write_text(
                    "param($Mode, $Path, $FormatName, $OutputDirectory)\n"
                    "if ($Mode -eq 'Import') { exit 0 }\n"
                    "$source = Join-Path $OutputDirectory 'candidate.json'\n"
                    "$dest = Join-Path $OutputDirectory 'ctf-clipboard-new.json'\n"
                    "Copy-Item -LiteralPath $source -Destination $dest\n"
                    + statement + "\n", encoding="utf-8-sig")
                result = subprocess.run([
                    "powershell.exe", "-NoProfile", "-STA", "-ExecutionPolicy", "Bypass",
                    "-File", str(wrapper), "-Path", str(candidate), "-Bridge", str(bridge)],
                    capture_output=True)
                self.assertEqual(result.returncode, expected, result.stderr)


if __name__ == "__main__":
    unittest.main()
