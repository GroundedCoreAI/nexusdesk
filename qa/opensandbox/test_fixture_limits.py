"""Offline byte limits for the single reviewed command."""

import hashlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from fixture.scripts import main as script


class FixtureLimits(unittest.TestCase):
    def test_fixture_matches_reviewed_digests(self):
        base = Path(__file__).resolve().parent
        records = (base / "fixture.sha256").read_text().splitlines()
        self.assertEqual(len(records), 2)
        for record in records:
            digest, filename = record.split("  ")
            self.assertEqual(
                hashlib.sha256((base / filename).read_bytes()).hexdigest(), digest
            )

    def test_line_includes_newline_and_counts_encoded_bytes(self):
        stream = io.BytesIO()
        script.emit(stream, "x" * (script.MAX_OUTPUT_BYTES - 1))
        self.assertEqual(len(stream.getvalue()), script.MAX_OUTPUT_BYTES)
        with self.assertRaises(ValueError):
            script.emit(stream, "é" * (script.MAX_OUTPUT_BYTES // 2))
        self.assertEqual(len(stream.getvalue()), script.MAX_OUTPUT_BYTES)

    def test_raw_descriptors_are_capped_before_parent_reads(self):
        for fd in (1, 2):
            code, out, err = script.capture(
                [
                    sys.executable,
                    "-I",
                    "-c",
                    f"import os; os.write({fd}, b'x' * 65536); os.write({fd}, b'y')",
                ]
            )
            self.assertNotEqual(code, 0)
            self.assertEqual(out if fd == 1 else err, b"x" * script.MAX_OUTPUT_BYTES)
            self.assertLessEqual(max(len(out), len(err)), script.MAX_OUTPUT_BYTES)

    def test_child_cannot_raise_hard_limit(self):
        code, out, err = script.capture(
            [
                sys.executable,
                "-I",
                "-c",
                "import resource; resource.setrlimit(resource.RLIMIT_FSIZE, (65536, 65536))",
            ]
        )
        self.assertNotEqual(code, 0)
        self.assertFalse(out)
        self.assertLessEqual(len(err), script.MAX_OUTPUT_BYTES)

    def test_isolated_process_including_optimized_mode(self):
        fixture = Path(script.__file__).resolve()
        valid = (fixture.parents[1] / "input.json").read_bytes()
        with tempfile.TemporaryDirectory() as folder:
            for data in (
                valid,
                valid + b" " * script.MAX_INPUT_BYTES,
                b'{"items":[true,1250]}',
                b'{"items":[1250.0,1250]}',
                b"[" * 3600,
                b"private-marker",
                None,
            ):
                path = Path(folder) / "input.json"
                if data is None:
                    path.unlink()
                else:
                    path.write_bytes(data)
                result = subprocess.run(
                    [sys.executable, "-I", "-O", str(fixture)],
                    cwd=folder,
                    check=False,
                    capture_output=True,
                    timeout=5,
                )
                self.assertLessEqual(len(result.stdout) + len(result.stderr), 1024)
                if data == valid:
                    self.assertEqual(result.returncode, 0)
                    self.assertEqual(json.loads(result.stdout), {"total_cents": 2500})
                    self.assertEqual(result.stderr, b"")
                else:
                    self.assertEqual(result.returncode, 1)
                    self.assertEqual(result.stdout, b"")
                    self.assertEqual(result.stderr, b"invalid fixture\n")
