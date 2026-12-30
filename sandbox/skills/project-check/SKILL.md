---
name: project-check
description: Build or test an authorized Python, Node, Java or native project offline.
metadata:
  version: "1.0.0"
---

Required tools — `python`, `pytest`, `node`, `npm`, `git`, `java`, `javac`, `maven`, `gcc`, `g++`, `make`, `cmake`.

Use only granted inputs in /workspace/input. Work in /workspace/project and /workspace/tmp. If a required tool is unavailable, report the gap without installing packages.

1. Inspect the README, lockfiles, build scripts and Git status before executing any supplied code. Stop if project execution is outside the grant. Copy the selected tree into a new project directory, excluding credentials and VCS hooks.
2. Choose the smallest relevant test. Use python -m pytest for a Python module, npm test after inspecting lifecycle scripts, or javac -d classes followed by java -cp classes Main for plain Java. For Maven use mvn -o test only with a complete approved local repository. For native projects use a new CMake build directory and ctest --test-dir build.
3. Bound test duration and child processes. Report the exact command, exit status, failing test names and missing dependencies. Review the diff against the initial snapshot. Export requested source changes or a redacted report, excluding caches and build products.

Move only verified regular files into /workspace/output. Record names, sizes and SHA-256 digests. Keep drafts private.
