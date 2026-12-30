# NexusDesk task image and specialist Skills

Line D owns this Ubuntu 24.04 workload candidate. Build from the repository root with Docker BuildKit. The context is limited to the image inputs. No application or user files are required.

```sh
docker build -f sandbox/images/codex/Dockerfile -t nexusdesk-tools:candidate sandbox
docker run --rm --pull=never --network=none nexusdesk-tools:candidate python -I /opt/toolchain/probe.py
python3 sandbox/benchmarks/offline.py nexusdesk-tools:candidate
cd backend
uv run python ../sandbox/tests/check_packages.py --export /tmp/nexusdesk-skill-packages
```

Use a fresh export directory. Each deterministic ZIP contains a single SKILL.md. The inspector verifies the name and version and emits an index of package digests. Import through the Skill library review flow and stage only approved versions read-only. The image contains no Skill packages. The offline runner mounts the test and Skill directories read-only, resolves the local image ID before running, limits resources and reports per-test durations. It uses disposable synthetic data and starts no services.

## Image contract

- Ubuntu user 1000 works under /workspace/project. Keep /workspace/input read-only. Stage only authorized inputs. Use /workspace/tmp for drafts and /workspace/output for declared final files. Set task-specific resource limits and a default-deny network boundary before execution.
- Use the Python virtual environment on PATH. Python Playwright starts Chromium Headless Shell on demand. Tesseract includes chi_sim and eng. Use ImageMagick 6 via convert. The JDK and Maven support local builds. Dependency caches for arbitrary projects are absent.
- pip and npm default to offline use. These defaults can be overridden by a process. They provide no security boundary. Never infer grants from installed tools or the local availability map. Keep online research and dynamic installation disabled until remote policy enforcement is qualified.
- Check an individual generated Office file with `python -I /opt/toolchain/office.py report.xlsx --limit 1048576` using the actual authorized byte limit. This local structural check supplements formula, content and visual review. The receiving platform must independently validate descriptors, size, digest, format and authority before publication.
- The build probes tools offline as the task user. Run the full probe only in an isolated qualification fixture. It launches a browser. Inspect /opt/toolchain/inventory/versions.json without executing tools for regular admission. Bind a trusted copy to the released image digest. The CycloneDX inventory at /opt/toolchain/inventory/sbom.json covers dpkg, virtualenv distributions and top-level Node, npm, Codex and browser versions. Use a complete image scan for release, including bundled dependencies.

## Maintenance and handoff

The build checks installed versions against manifests/ubuntu.lock and fails on changed pins. An approved Ubuntu mirror origin may be supplied as build argument UBUNTU_MIRROR. Use a retained snapshot for historical rebuilds when distribution repositories rotate packages. Update the lock only after reviewing candidate package changes. Keep the Codex pin aligned with the root Dockerfile. Refresh Python wheel hashes after editing requirements.in with

```sh
cd sandbox/images/codex
uv pip compile --python-version 3.12 --universal --generate-hashes --no-header --no-annotate requirements.in -o requirements.txt
```

For each target architecture repeat build, probe, package validation and offline fixtures. Review package changes and scan results. Supply Line A with the verified registry digest, inventory, Skill index and evidence. Line A owns release, pre-pull and rollback. Never supply a local image ID or mutable tag as AGENT_OPENSANDBOX_CODEX_IMAGE. Keep the calculation image and Quickstart application independent.
