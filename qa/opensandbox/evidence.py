"""Offline completeness check. Never grants approval or contacts a deployment."""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

from qualification import fingerprint, missing

# Values are digests of restricted evidence, not operator-entered pass flags.
CASES = {
    "P0-IT-01": (
        "endpoint_auth",
        "direct_access_denied",
        "proxy_key_redaction",
        "fixture_result",
        "fresh_filesystem",
    ),
    "P0-IT-02": ("reachable_controls", "dns_and_ip_denial", "identity_limits_streams"),
    "P0-IT-03": ("cancel_deadline", "lost_destroy_ack", "client_death_expiry"),
    "P0-IT-04": ("accepted_create_count", "filtered_inventory", "foreign_sentinel"),
    "P0-IT-05": ("no_filter", "early_partial", "authoritative_post_expiry"),
    "P0-CM-01": ("independent_inventory", "access_withdrawal", "application_diff"),
    "P0-CM-02": ("component_inventory", "recovery_decision", "scope_review"),
}


def template(candidate):
    return {
        "candidate_sha256": fingerprint(candidate),
        "cases": {
            case: {item: None for item in required} for case, required in CASES.items()
        },
    }


def check(candidate, packet, folder):
    issues = missing(candidate, credential_present=True)
    expected = template(candidate)
    if (
        not isinstance(packet, dict)
        or packet.keys() != expected.keys()
        or packet.get("candidate_sha256") != expected["candidate_sha256"]
        or not isinstance(packet.get("cases"), dict)
        or packet["cases"].keys() != CASES.keys()
    ):
        return ["candidate_or_schema_mismatch"]
    used = set()
    for case, required in CASES.items():
        row = packet["cases"][case]
        if not isinstance(row, dict) or row.keys() != set(required):
            issues.append(case + ".schema")
            continue
        for name in required:
            digest = row[name]
            if not isinstance(digest, str) or not re.fullmatch("[a-f0-9]{64}", digest):
                issues.append(case + "." + name)
                continue
            path = folder / case / (name + ".json")
            if (
                path.is_symlink()
                or path.parent.is_symlink()
                or not path.is_file()
                or path.stat().st_size > 65536
            ):
                issues.append(case + "." + name)
                continue
            try:
                item = json.loads(path.read_text())
            except (OSError, ValueError):
                issues.append(case + "." + name)
                continue
            if (
                not isinstance(item, dict)
                or set(item)
                != {"candidate_sha256", "case", "check", "result", "artifact_sha256"}
                or item["candidate_sha256"] != expected["candidate_sha256"]
                or item["case"] != case
                or item["check"] != name
                or item["result"] != "observed"
                or not isinstance(item["artifact_sha256"], str)
                or not re.fullmatch("[a-f0-9]{64}", item["artifact_sha256"])
                or fingerprint(item) != digest
                or digest in used
            ):
                issues.append(case + "." + name)
            used.add(digest)
    return issues


def attach(candidate, packet, target, case, name, artifact):
    if (
        case not in CASES
        or name not in CASES[case]
        or packet.get("candidate_sha256") != fingerprint(candidate)
        or missing(candidate, credential_present=True)
        or not artifact.is_file()
        or not artifact.stat().st_size
    ):
        raise ValueError("invalid evidence")
    with artifact.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    item = {
        "candidate_sha256": fingerprint(candidate),
        "case": case,
        "check": name,
        "result": "observed",
        "artifact_sha256": digest,
    }
    path = target.parent / case / (name + ".json")
    if not path.parent.is_dir():
        path.parent.mkdir(parents=True)
    if path.parent.is_symlink() or target.is_symlink():
        raise ValueError("invalid path")
    with path.open("x") as out:
        json.dump(item, out, indent=2)
    packet["cases"][case][name] = fingerprint(item)
    temp = target.with_suffix(".pending")
    with temp.open("x") as out:
        json.dump(packet, out, indent=2)
        out.write("\n")
    temp.replace(target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("packet", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--init", action="store_true")
    mode.add_argument("--attach", nargs=3, metavar=("CASE", "CHECK", "ARTIFACT"))
    args = parser.parse_args()
    try:
        candidate = json.loads(args.manifest.read_text())
        if args.init:
            with args.packet.open("x") as out:
                json.dump(template(candidate), out, indent=2)
                out.write("\n")
        packet = json.loads(args.packet.read_text())
        if args.attach:
            case, name, artifact = args.attach
            attach(candidate, packet, args.packet, case, name, Path(artifact))
        issues = check(candidate, packet, args.packet.parent)
    except (OSError, ValueError, AttributeError, KeyError, TypeError):
        print('{"status":"invalid_input_or_existing_packet"}')
        return 2
    print(
        json.dumps(
            {
                "status": "pending_env" if issues else "manual_review_required",
                "phase_1b_authorized": False,
                "missing_or_invalid": issues,
            },
            indent=2,
        )
    )
    return 2 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
