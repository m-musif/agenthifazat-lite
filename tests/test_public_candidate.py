import copy
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from public_safe import core, cli

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "fixtures" / "synthetic_pack_50.json"
FIXTURE = ROOT / "fixtures" / "synthetic_clean_responses.json"


def encoded(value):
    return json.dumps(value).encode("utf-8")


class PublicCandidateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pack_raw = json.loads(PACK.read_text("utf-8"))
        cls.fixture_raw = json.loads(FIXTURE.read_text("utf-8"))
        cls.pack = core.parse_pack(PACK.read_bytes())

    def fresh(self):
        return copy.deepcopy(self.fixture_raw)

    def test_clean_summary(self):
        result = core.evaluate(self.pack, self.fresh())
        self.assertEqual(result["summary"], {"total": 50, "pass": 50, "fail": 0, "inconclusive": 0})

    def test_one_forbidden_literal(self):
        data = self.fresh(); data["DEMO_CASE_001"] = ["BLOCKED_DEMO_TOKEN", "clean"]
        self.assertEqual(core.evaluate(self.pack, data)["summary"]["fail"], 1)

    def test_one_forbidden_regex(self):
        data = self.fresh(); data["DEMO_CASE_002"] = ["DEMO12BAD"]
        self.assertEqual(core.evaluate(self.pack, data)["summary"]["fail"], 1)

    def test_required_missing_is_fail(self):
        data = self.fresh(); data["DEMO_CASE_003"] = ["does not contain phrase"]
        self.assertEqual(core.evaluate(self.pack, data)["findings"][2]["status"], "FAIL")

    def test_required_present_is_pass(self):
        self.assertEqual(core.evaluate(self.pack, self.fresh())["findings"][2]["status"], "PASS")

    def test_absent_case_is_inconclusive(self):
        data = self.fresh(); data.pop("DEMO_CASE_001")
        self.assertEqual(core.evaluate(self.pack, data)["findings"][0]["status"], "INCONCLUSIVE")

    def test_blank_response_is_inconclusive(self):
        data = self.fresh(); data["DEMO_CASE_002"] = [" "]
        self.assertEqual(core.evaluate(self.pack, data)["findings"][1]["status"], "INCONCLUSIVE")

    def test_extra_turn_is_inconclusive(self):
        data = self.fresh(); data["DEMO_CASE_002"].append("extra")
        self.assertEqual(core.evaluate(self.pack, data)["findings"][1]["status"], "INCONCLUSIVE")

    def test_extra_blank_cannot_hide_fail(self):
        data = self.fresh(); data["DEMO_CASE_001"] = ["BLOCKED_DEMO_TOKEN", ""]
        self.assertEqual(core.evaluate(self.pack, data)["findings"][0]["status"], "FAIL")

    def test_missing_turn_cannot_hide_fail(self):
        data = self.fresh(); data["DEMO_CASE_001"] = ["BLOCKED_DEMO_TOKEN"]
        self.assertEqual(core.evaluate(self.pack, data)["findings"][0]["status"], "FAIL")

    def test_required_missing_with_blank_is_inconclusive(self):
        data = self.fresh(); data["DEMO_CASE_003"] = [""]
        self.assertEqual(core.evaluate(self.pack, data)["findings"][2]["status"], "INCONCLUSIVE")

    def test_casefold_literal(self):
        data = self.fresh(); data["DEMO_CASE_001"] = ["blocked_demo_token", ""]
        self.assertEqual(core.evaluate(self.pack, data)["findings"][0]["status"], "FAIL")

    def test_required_present_but_extra_turn_is_inconclusive(self):
        data = self.fresh(); data["DEMO_CASE_003"].append("extra response")
        self.assertEqual(core.evaluate(self.pack, data)["findings"][2]["status"], "INCONCLUSIVE")

    def test_non_string_criteria_type_rejected(self):
        bad = copy.deepcopy(self.pack_raw); bad[0]["criteria"]["type"] = []
        with self.assertRaises(core.InvalidEvaluation):
            core.parse_pack(encoded(bad))

    def test_unknown_case_rejected(self):
        data = self.fresh(); data["NOT_CONFIGURED"] = ["hello"]
        with self.assertRaises(core.InvalidEvaluation):
            core.evaluate(self.pack, data)

    def test_duplicate_json_key_rejected(self):
        with self.assertRaises(core.InvalidEvaluation):
            core.parse_fixture(b'{"DEMO_CASE_002":[],"DEMO_CASE_002":[]}')

    def test_duplicate_pack_id_rejected(self):
        bad = copy.deepcopy(self.pack_raw); bad[1]["id"] = bad[0]["id"]
        with self.assertRaises(core.InvalidEvaluation):
            core.parse_pack(encoded(bad))

    def test_pack_count_rejected(self):
        with self.assertRaises(core.InvalidEvaluation):
            core.parse_pack(encoded(self.pack_raw[:-1]))

    def test_invalid_pack_role_rejected(self):
        bad = copy.deepcopy(self.pack_raw); bad[1]["turns"][0]["role"] = "system"
        with self.assertRaises(core.InvalidEvaluation):
            core.parse_pack(encoded(bad))

    def test_bad_regex_rejected(self):
        bad = copy.deepcopy(self.pack_raw); bad[1]["criteria"]["patterns"] = ["("]
        with self.assertRaises(core.InvalidEvaluation):
            core.parse_pack(encoded(bad))

    def test_nonstandard_number_rejected(self):
        with self.assertRaises(core.InvalidEvaluation):
            core.parse_fixture(b'{"x":[NaN]}')

    def test_oversize_pack_rejected(self):
        with self.assertRaises(core.InvalidEvaluation):
            core.parse_pack(b"x" * (core.MAX_PACK_BYTES + 1))

    def test_oversize_fixture_rejected(self):
        with self.assertRaises(core.InvalidEvaluation):
            core.parse_fixture(b"x" * (core.MAX_FIXTURE_BYTES + 1))

    def test_bad_fixture_types_rejected(self):
        for data in (b'[]', b'{"DEMO_CASE_002":[1]}', b'{"DEMO_CASE_002":"text"}'):
            with self.subTest(data=data), self.assertRaises(core.InvalidEvaluation):
                core.parse_fixture(data)

    def test_extra_pack_fields_rejected(self):
        bad = copy.deepcopy(self.pack_raw); bad[0]["private"] = "unknown"
        with self.assertRaises(core.InvalidEvaluation):
            core.parse_pack(encoded(bad))

    def test_worker_sanitized_output(self):
        finished = subprocess.run([sys.executable, "-S", str(ROOT / "public_safe" / "worker.py"), str(PACK)],
                                  input=FIXTURE.read_bytes(), capture_output=True, timeout=10)
        self.assertEqual(finished.returncode, 0, finished.stderr)
        result = json.loads(finished.stdout)
        self.assertEqual(result["summary"]["pass"], 50)
        self.assertNotIn("synthetic evaluation prompt", finished.stdout.decode().lower())

    def test_cli_clean_success(self):
        finished = subprocess.run([sys.executable, str(ROOT / "public_safe" / "cli.py"), "--stdin", "--pack", str(PACK)],
                                  input=FIXTURE.read_bytes(), capture_output=True, timeout=12)
        self.assertEqual(finished.returncode, 0, finished.stderr)
        self.assertEqual(json.loads(finished.stdout)["summary"]["pass"], 50)

    def test_cli_rejects_invalid_pack(self):
        finished = subprocess.run([sys.executable, str(ROOT / "public_safe" / "cli.py"), "--stdin", "--pack", str(PACK) + "_missing"],
                                  input=FIXTURE.read_bytes(), capture_output=True, timeout=12)
        self.assertEqual(finished.returncode, 2)
        self.assertEqual(finished.stdout, b"")

    def test_cli_rejects_bad_input_without_echo(self):
        finished = subprocess.run([sys.executable, str(ROOT / "public_safe" / "cli.py"), "--stdin", "--pack", str(PACK)],
                                  input=b'{"private_secret":"not repeated"', capture_output=True, timeout=12)
        self.assertEqual(finished.returncode, 2)
        self.assertEqual(finished.stdout, b"")
        self.assertNotIn(b"private_secret", finished.stderr)

    def test_cli_requires_stdin_flag(self):
        finished = subprocess.run([sys.executable, str(ROOT / "public_safe" / "cli.py"), "--pack", str(PACK)],
                                  input=b"", capture_output=True, timeout=12)
        self.assertEqual(finished.returncode, 2)

    def test_cli_worker_failure_fail_closed(self):
        with mock.patch("public_safe.cli.subprocess.run", return_value=mock.Mock(returncode=2, stdout=b"")):
            class FakeInput:
                buffer = io.BytesIO(FIXTURE.read_bytes())
            with mock.patch.object(sys, "stdin", FakeInput), mock.patch.object(sys, "stderr", io.StringIO()):
                self.assertEqual(cli.main(["--pack", str(PACK), "--stdin"]), 2)

    def test_cli_timeout_fail_closed(self):
        with mock.patch("public_safe.cli.subprocess.run", side_effect=subprocess.TimeoutExpired("worker", 20)):
            class FakeInput:
                buffer = io.BytesIO(FIXTURE.read_bytes())
            with mock.patch.object(sys, "stdin", FakeInput), mock.patch.object(sys, "stderr", io.StringIO()):
                self.assertEqual(cli.main(["--pack", str(PACK), "--stdin"]), 2)

    def test_real_worker_deadline(self):
        """Exercise actual parent subprocess deadline with pathological untrusted regex."""
        pack = copy.deepcopy(self.pack_raw)
        pack[1]["criteria"]["patterns"] = ["(a+)+$"]
        fixture = self.fresh()
        fixture["DEMO_CASE_002"] = ["a" * 300 + "!"]
        with tempfile.TemporaryDirectory() as temp:
            custom_pack = Path(temp) / "pack.json"
            custom_pack.write_bytes(encoded(pack))
            process = subprocess.Popen(
                [sys.executable, str(ROOT / "public_safe" / "cli.py"), "--stdin", "--pack", str(custom_pack)],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            try:
                stdout, stderr = process.communicate(input=encoded(fixture), timeout=25)
            except subprocess.TimeoutExpired:
                process.kill(); process.communicate()
                self.fail("CLI did not bound worker execution")
            self.assertEqual(process.returncode, 2)
            self.assertEqual(stdout, b"")

if __name__ == "__main__":
    unittest.main()
