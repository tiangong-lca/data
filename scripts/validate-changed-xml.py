#!/usr/bin/env python3
"""Change-scoped XML validator for TianGong LCA Data.

Validates added or modified XML files (or explicitly supplied paths) without
scanning the entire historical dataset snapshot:
  1. XML well-formedness
  2. Relative `uri` target existence within the repository
  3. ILCD lowercase UUID format on `refObjectId` attributes and `<common:UUID>`
  4. Offline XSD validation via `xmllint --nonet` using `schemas/catalog.xml`
     when `xmllint` is available
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path

COMMON_NS = "http://lca.jrc.it/ILCD/Common"
UUID_RE = re.compile(
    r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\Z"
)

SCHEMA_MAP: dict[tuple[str, str], str] = {
    ("http://lca.jrc.it/ILCD/Process", "processDataSet"): "ILCD_ProcessDataSet.xsd",
    ("http://lca.jrc.it/ILCD/Flow", "flowDataSet"): "ILCD_FlowDataSet.xsd",
    (
        "http://lca.jrc.it/ILCD/FlowProperty",
        "flowPropertyDataSet",
    ): "ILCD_FlowPropertyDataSet.xsd",
    (
        "http://lca.jrc.it/ILCD/UnitGroup",
        "unitGroupDataSet",
    ): "ILCD_UnitGroupDataSet.xsd",
    ("http://lca.jrc.it/ILCD/Source", "sourceDataSet"): "ILCD_SourceDataSet.xsd",
    ("http://lca.jrc.it/ILCD/Contact", "contactDataSet"): "ILCD_ContactDataSet.xsd",
    (
        "http://lca.jrc.it/ILCD/LCIAMethod",
        "LCIAMethodDataSet",
    ): "ILCD_LCIAMethodDataSet.xsd",
    (
        "http://lca.jrc.it/ILCD/LCIAMethodologies",
        "ILCDLCIAMethodologies",
    ): "ILCD_LCIAMethodologies.xsd",
    ("http://lca.jrc.it/ILCD/Locations", "ILCDLocations"): "ILCD_Locations.xsd",
    ("http://lca.jrc.it/ILCD/Categories", "CategorySystem"): "ILCD_Categories.xsd",
    ("http://lca.jrc.it/ILCD/Wrapper", "ILCD"): "ILCD_ILCD.xsd",
}

GIT_ENV_OVERRIDES = (
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_COMMON_DIR",
)


def split_clark_tag(tag: str) -> tuple[str, str]:
    if tag.startswith("{"):
        namespace, _, local_name = tag[1:].partition("}")
        return namespace, local_name
    return "", tag


def is_within_directory(path: Path, root: Path) -> bool:
    try:
        return os.path.commonpath([str(root), str(path)]) == str(root)
    except ValueError:
        return False


def format_relpath(path: Path, repo_root: Path) -> str:
    try:
        return str(path.resolve().relative_to(repo_root.resolve()))
    except ValueError:
        return str(path)


def is_dataset_path(path: Path, repo_root: Path) -> bool:
    try:
        rel = path.resolve().relative_to(repo_root.resolve())
    except ValueError:
        return False
    return bool(rel.parts) and rel.parts[0] == "tiangong_lca_data"


def clean_git_env(repo_root: Path | None = None) -> dict[str, str]:
    env = os.environ.copy()
    for key in GIT_ENV_OVERRIDES:
        env.pop(key, None)
    if repo_root is not None:
        dot_git = repo_root / ".git"
        if dot_git.is_file():
            first_line = dot_git.read_text(encoding="utf-8", errors="replace").splitlines()
            if first_line and first_line[0].startswith("gitdir:"):
                raw_gitdir = first_line[0].split(":", 1)[1].strip()
                gitdir = Path(raw_gitdir)
                if not gitdir.is_absolute():
                    gitdir = (repo_root / gitdir).resolve()
                env["GIT_DIR"] = str(gitdir)
                env["GIT_WORK_TREE"] = str(repo_root.resolve())
    return env


def discover_changed_xml_files(
    repo_root: Path, base_ref: str, head_ref: str | None = None
) -> list[Path]:
    env = clean_git_env(repo_root)
    merge_target = head_ref if head_ref is not None else "HEAD"
    merge_base_proc = subprocess.run(
        ["git", "-C", str(repo_root), "merge-base", merge_target, base_ref],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    if merge_base_proc.returncode != 0:
        raise RuntimeError(
            f"Could not resolve merge-base for {merge_target} and {base_ref}: "
            f"{merge_base_proc.stderr.strip()}"
        )
    merge_base = merge_base_proc.stdout.strip()

    diff_cmd = [
        "git",
        "-C",
        str(repo_root),
        "diff",
        "--name-only",
        "--diff-filter=ACMR",
        "-z",
        merge_base,
    ]
    if head_ref is not None:
        diff_cmd.append(head_ref)

    diff_proc = subprocess.run(
        diff_cmd,
        capture_output=True,
        env=env,
        check=False,
    )
    if diff_proc.returncode != 0:
        stderr = diff_proc.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"git diff failed: {stderr}")

    changed: list[Path] = []
    for raw_entry in diff_proc.stdout.split(b"\0"):
        if not raw_entry:
            continue
        rel_path = raw_entry.decode("utf-8", errors="surrogateescape")
        if not rel_path.lower().endswith(".xml"):
            continue
        candidate = repo_root / rel_path
        if candidate.is_file():
            changed.append(candidate)
    return sorted(changed)


def check_relative_uris(
    root: ET.Element, xml_path: Path, repo_root: Path
) -> list[str]:
    errors: list[str] = []
    repo_root_resolved = repo_root.resolve()
    display_xml = format_relpath(xml_path, repo_root)

    for elem in root.iter():
        raw_uri = elem.attrib.get("uri")
        if raw_uri is None:
            continue
        trimmed = raw_uri.strip()
        if not trimmed:
            continue
        parsed = urllib.parse.urlsplit(trimmed)
        if parsed.scheme or parsed.netloc:
            continue
        if not parsed.path:
            continue

        rel_target = urllib.parse.unquote(parsed.path)
        _, local_name = split_clark_tag(elem.tag)
        if os.path.isabs(rel_target):
            errors.append(
                f"{display_xml}: <{local_name}> has absolute local uri '{raw_uri}'"
            )
            continue

        resolved_target = (xml_path.parent / rel_target).resolve()
        if not is_within_directory(resolved_target, repo_root_resolved):
            errors.append(
                f"{display_xml}: <{local_name}> relative uri '{raw_uri}' escapes repository root"
            )
            continue
        if not resolved_target.exists():
            errors.append(
                f"{display_xml}: <{local_name}> missing relative uri target '{raw_uri}'"
            )
    return errors


def check_uuids(root: ET.Element, xml_path: Path, repo_root: Path) -> list[str]:
    errors: list[str] = []
    display_xml = format_relpath(xml_path, repo_root)
    uuid_tag = f"{{{COMMON_NS}}}UUID"

    for elem in root.iter():
        _, local_name = split_clark_tag(elem.tag)
        if "refObjectId" in elem.attrib:
            ref_id = elem.attrib["refObjectId"].strip()
            if not UUID_RE.fullmatch(ref_id):
                errors.append(
                    f"{display_xml}: <{local_name}> has invalid refObjectId UUID '{elem.attrib['refObjectId']}'"
                )
        if elem.tag == uuid_tag:
            value = (elem.text or "").strip()
            if not UUID_RE.fullmatch(value):
                errors.append(
                    f"{display_xml}: <common:UUID> has invalid UUID '{value}'"
                )
    return errors


def run_xmllint(
    xml_path: Path,
    schema_path: Path,
    catalog_path: Path,
    xmllint_bin: str,
) -> tuple[bool, str]:
    env = os.environ.copy()
    env["XML_CATALOG_FILES"] = str(catalog_path)
    proc = subprocess.run(
        [
            xmllint_bin,
            "--nonet",
            "--noout",
            "--schema",
            str(schema_path),
            str(xml_path),
        ],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    if proc.returncode == 0:
        return True, ""
    detail = (proc.stderr or proc.stdout).strip()
    return False, detail or f"xmllint exited with status {proc.returncode}"


def validate_xml_file(
    xml_path: Path,
    repo_root: Path,
    *,
    catalog_path: Path | None = None,
    use_xmllint: bool = True,
    require_xmllint: bool = False,
    xmllint_bin: str | None = None,
) -> tuple[list[str], list[str]]:
    """Return (errors, warnings) for one XML file."""
    errors: list[str] = []
    warnings: list[str] = []
    display_xml = format_relpath(xml_path, repo_root)

    try:
        tree = ET.parse(xml_path)
    except (ET.ParseError, OSError) as exc:
        errors.append(f"{display_xml}: XML well-formedness error: {exc}")
        return errors, warnings

    root = tree.getroot()
    errors.extend(check_relative_uris(root, xml_path, repo_root))
    errors.extend(check_uuids(root, xml_path, repo_root))

    root_key = split_clark_tag(root.tag)
    schema_filename = SCHEMA_MAP.get(root_key)
    if schema_filename is None:
        if is_dataset_path(xml_path, repo_root):
            errors.append(
                f"{display_xml}: unrecognized ILCD root element {{{root_key[0]}}}{root_key[1]}"
            )
        return errors, warnings

    if not use_xmllint:
        return errors, warnings

    resolved_xmllint = xmllint_bin if xmllint_bin is not None else shutil.which("xmllint")
    if not resolved_xmllint:
        message = "xmllint not found on PATH; skipped offline XSD validation"
        if require_xmllint:
            errors.append(f"{display_xml}: {message}")
        else:
            warnings.append(message)
        return errors, warnings

    schema_path = repo_root / "schemas" / schema_filename
    resolved_catalog = catalog_path or (repo_root / "schemas" / "catalog.xml")
    if not schema_path.is_file():
        errors.append(f"{display_xml}: missing bundled schema {schema_path}")
        return errors, warnings
    if not resolved_catalog.is_file():
        errors.append(f"{display_xml}: missing XML catalog {resolved_catalog}")
        return errors, warnings

    ok, detail = run_xmllint(xml_path, schema_path, resolved_catalog, resolved_xmllint)
    if not ok:
        errors.append(f"{display_xml}: offline XSD validation failed: {detail}")

    return errors, warnings


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Validate changed XML files (well-formedness, relative URIs, "
            "refObjectId UUIDs, and offline XSD via xmllint --nonet)."
        )
    )
    parser.add_argument(
        "files",
        nargs="*",
        help="Explicit XML file paths to validate instead of git diff discovery.",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=None,
        help="Repository root directory (defaults to parent of scripts/).",
    )
    parser.add_argument(
        "--base",
        default="origin/main",
        help="Git base ref for changed-file discovery (default: origin/main).",
    )
    parser.add_argument(
        "--head",
        default=None,
        help="Optional Git head ref for changed-file discovery (defaults to working tree).",
    )
    parser.add_argument(
        "--catalog",
        type=Path,
        default=None,
        help="Optional OASIS XML catalog path (defaults to <repo-root>/schemas/catalog.xml).",
    )
    parser.add_argument(
        "--no-xmllint",
        action="store_true",
        help="Skip offline xmllint XSD validation.",
    )
    parser.add_argument(
        "--require-xmllint",
        action="store_true",
        help="Fail if xmllint is not available on PATH.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    repo_root = (
        args.repo_root.resolve()
        if args.repo_root is not None
        else Path(__file__).resolve().parent.parent
    )

    if args.files:
        targets: list[Path] = []
        for raw in args.files:
            candidate = Path(raw)
            if not candidate.is_absolute():
                cwd_candidate = (Path.cwd() / candidate).resolve()
                repo_candidate = (repo_root / candidate).resolve()
                candidate = cwd_candidate if cwd_candidate.exists() else repo_candidate
            if not candidate.is_file():
                print(f"File not found: {raw}", file=sys.stderr)
                return 2
            targets.append(candidate)
    else:
        try:
            targets = discover_changed_xml_files(repo_root, args.base, args.head)
        except RuntimeError as exc:
            print(str(exc), file=sys.stderr)
            return 2

    if not targets:
        print("No changed XML files to validate.")
        return 0

    all_errors: list[str] = []
    seen_warnings: set[str] = set()
    xmllint_bin = None if args.no_xmllint else shutil.which("xmllint")

    for xml_path in targets:
        errors, warnings = validate_xml_file(
            xml_path,
            repo_root,
            catalog_path=args.catalog,
            use_xmllint=not args.no_xmllint,
            require_xmllint=args.require_xmllint,
            xmllint_bin=xmllint_bin or "",
        )
        all_errors.extend(errors)
        for warning in warnings:
            if warning not in seen_warnings:
                seen_warnings.add(warning)
                print(f"Warning: {warning}", file=sys.stderr)

    if all_errors:
        for err in all_errors:
            print(f"ERROR: {err}", file=sys.stderr)
        print(
            f"XML validation failed: {len(all_errors)} error(s) across {len(targets)} file(s).",
            file=sys.stderr,
        )
        return 1

    print(f"Validated {len(targets)} XML file(s) with 0 errors.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
