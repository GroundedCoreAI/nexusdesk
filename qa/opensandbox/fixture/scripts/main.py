"""Reviewed offline calculation. Only the two synthetic items are accepted."""

import json
import resource
import subprocess
import sys
import tempfile
from pathlib import Path

MAX_INPUT_BYTES = 8192
MAX_OUTPUT_BYTES = 1024


def emit(stream, message):
    """Each invocation of the fixture emits at most one bounded line in total."""
    line = message.encode("utf-8") + b"\n"
    if len(line) > MAX_OUTPUT_BYTES:
        raise ValueError("output limit")
    stream.write(line)


def calculate():
    try:
        with Path("input.json").open("rb") as source:
            raw = source.read(MAX_INPUT_BYTES + 1)
        if len(raw) > MAX_INPUT_BYTES:
            raise ValueError("input limit")
        items = json.loads(raw)["items"]
        if (
            not isinstance(items, list)
            or len(items) != 2
            or any(type(item) is not int or item != 1250 for item in items)
        ):
            raise ValueError("unexpected fixture")
        result = json.dumps({"total_cents": sum(items)})
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        emit(sys.stderr.buffer, "invalid fixture")
        return 1
    emit(sys.stdout.buffer, result)
    return 0


def limit_capture():
    # File-backed stdout and stderr inherit this hard kernel limit across exec.
    resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_OUTPUT_BYTES, MAX_OUTPUT_BYTES))


def capture(argv):
    # This launcher is single-threaded and accepts no user-supplied argv.
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        child = subprocess.run(
            argv,
            stdin=subprocess.DEVNULL,
            stdout=out,
            stderr=err,
            preexec_fn=limit_capture,
            timeout=10,
            check=False,
        )
        out.seek(0)
        err.seek(0)
        return child.returncode, out.read(MAX_OUTPUT_BYTES), err.read(MAX_OUTPUT_BYTES)


def main():
    try:
        code, out, err = capture([sys.executable, "-I", "-B", __file__, "--calculate"])
    except (OSError, subprocess.SubprocessError):
        return 1
    if code or err or out != b'{"total_cents": 2500}\n':
        emit(sys.stderr.buffer, "invalid fixture")
        return 1
    sys.stdout.buffer.write(out)
    return 0


if __name__ == "__main__":
    if sys.argv[1:] == ["--calculate"]:
        if resource.getrlimit(resource.RLIMIT_FSIZE) != (
            MAX_OUTPUT_BYTES,
            MAX_OUTPUT_BYTES,
        ):
            sys.exit(1)
        sys.exit(calculate())
    sys.exit(main())
