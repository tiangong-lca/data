#!/usr/bin/env python3
"""Change-scoped XML validator for TianGong LCA Data.

Validates added or modified XML files (or explicitly supplied paths) without
scanning the entire historical dataset snapshot:
  1. XML well-formedness
  2. Relative `uri` target existence within the repository (diff-scoped against
     `--base` so newly added files and newly introduced missing targets fail
     while pre-existing base gaps warn transparently; strict when explicit
     file paths are validated)
  3. ILCD lowercase UUID format on `refObjectId` attributes and `<common:UUID>`
  4. Strict TIDAS/CAS `<CASNumber>` format (`^[0-9]{2,7}-[0-9]{2}-[0-9]$`) and
     official CAS check-digit validation on flow datasets
  5. Batched offline XSD validation via `xmllint --nonet` using
     `schemas/catalog.xml` when `xmllint` is available, with temporary
     validation-copy normalization for verified valid unpadded/7-digit CAS
     numbers (obsolete ILCD 1.1 `\d{6}-\d{2}-\d` facet) and W3C-XSD default
     `xml:lang="en"` on `<generalComment>` (libxml2 internal-error workaround)
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path

COMMON_NS = "http://lca.jrc.it/ILCD/Common"
FLOW_NS = "http://lca.jrc.it/ILCD/Flow"
UUID_RE = re.compile(
    r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\Z"
)
CAS_RE = re.compile(r"[0-9]{2,7}-[0-9]{2}-[0-9]\Z")
ILCD_CAS_RE = re.compile(r"[0-9]{6}-[0-9]{2}-[0-9]\Z")
CAS_ELEMENT_RE = re.compile(
    r"(<(?:[A-Za-z_][\w.-]*:)?CASNumber(?:\s[^>]*)?>)([^<]*)(</(?:[A-Za-z_][\w.-]*:)?CASNumber>)"
)
LCIA_GENERAL_COMMENT_NO_ATTR_RE = re.compile(r"<generalComment(\s*/?)>")
XMLLINT_BATCH_SIZE = 500
VALID_ILCD_CAS_PLACEHOLDER = "000050-00-0"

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


def resolve_merge_base(
    repo_root: Path, base_ref: str, head_ref: str | None = None
) -> str:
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
    return merge_base_proc.stdout.strip()


def discover_changed_xml_files_with_base(
    repo_root: Path, base_ref: str, head_ref: str | None = None
) -> tuple[str, list[Path]]:
    env = clean_git_env(repo_root)
    merge_base = resolve_merge_base(repo_root, base_ref, head_ref)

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
    return merge_base, sorted(changed)


def discover_changed_xml_files(
    repo_root: Path, base_ref: str, head_ref: str | None = None
) -> list[Path]:
    _, changed = discover_changed_xml_files_with_base(repo_root, base_ref, head_ref)
    return changed


def is_valid_cas_number(value: str) -> bool:
    if not CAS_RE.fullmatch(value):
        return False
    digits = value.replace("-", "")
    expected = (
        sum(int(ch) * (idx + 1) for idx, ch in enumerate(reversed(digits[:-1]))) % 10
    )
    return expected == int(digits[-1])


def check_cas_numbers(root: ET.Element, xml_path: Path, repo_root: Path) -> list[str]:
    errors: list[str] = []
    display_xml = format_relpath(xml_path, repo_root)
    cas_tag = f"{{{FLOW_NS}}}CASNumber"

    for elem in root.iter():
        if elem.tag == cas_tag:
            value = elem.text or ""
            if not is_valid_cas_number(value):
                errors.append(
                    f"{display_xml}: <CASNumber> has invalid CAS number '{value}'"
                )
    return errors


def _git_path_exists_at_ref(repo_root: Path, ref: str, rel_posix: str) -> bool:
    env = clean_git_env(repo_root)
    proc = subprocess.run(
        ["git", "-C", str(repo_root), "cat-file", "-e", f"{ref}:{rel_posix}"],
        capture_output=True,
        env=env,
        check=False,
    )
    return proc.returncode == 0


def collect_baseline_missing_uris(
    repo_root: Path,
    base_ref: str,
    xml_path: Path,
    candidate_missing: set[tuple[str, str]],
) -> set[tuple[str, str]]:
    """Return subset of `candidate_missing` already missing in `base_ref` for `xml_path`.

    Returns an empty set for newly added files, unparseable base files, or
    targets that existed at `base_ref` (fail closed).
    """
    if not candidate_missing:
        return set()

    repo_root_resolved = repo_root.resolve()
    try:
        rel_posix = xml_path.resolve().relative_to(repo_root_resolved).as_posix()
    except ValueError:
        return set()

    env = clean_git_env(repo_root)
    proc = subprocess.run(
        ["git", "-C", str(repo_root), "show", f"{base_ref}:{rel_posix}"],
        capture_output=True,
        env=env,
        check=False,
    )
    if proc.returncode != 0:
        return set()

    try:
        base_root = ET.fromstring(proc.stdout)
    except ET.ParseError:
        return set()

    present_in_base: set[tuple[str, str]] = set()
    for elem in base_root.iter():
        raw_uri = elem.attrib.get("uri")
        if raw_uri is None:
            continue
        _, local_name = split_clark_tag(elem.tag)
        key = (local_name, raw_uri)
        if key in candidate_missing:
            present_in_base.add(key)

    missing_in_base: set[tuple[str, str]] = set()
    for local_name, raw_uri in present_in_base:
        parsed = urllib.parse.urlsplit(raw_uri.strip())
        if parsed.scheme or parsed.netloc or not parsed.path:
            continue
        rel_target = urllib.parse.unquote(parsed.path)
        if os.path.isabs(rel_target):
            continue
        resolved_target = (xml_path.parent / rel_target).resolve()
        if not is_within_directory(resolved_target, repo_root_resolved):
            continue
        target_rel_posix = resolved_target.relative_to(repo_root_resolved).as_posix()
        if not _git_path_exists_at_ref(repo_root, base_ref, target_rel_posix):
            missing_in_base.add((local_name, raw_uri))
    return missing_in_base


def check_relative_uris_with_baseline(
    root: ET.Element,
    xml_path: Path,
    repo_root: Path,
    *,
    baseline_ref: str | None = None,
) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    repo_root_resolved = repo_root.resolve()
    display_xml = format_relpath(xml_path, repo_root)
    missing_entries: list[tuple[str, str]] = []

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
            missing_entries.append((local_name, raw_uri))

    if not missing_entries:
        return errors, warnings

    baseline_missing: set[tuple[str, str]] = set()
    if baseline_ref is not None:
        baseline_missing = collect_baseline_missing_uris(
            repo_root, baseline_ref, xml_path, set(missing_entries)
        )

    short_base = baseline_ref[:12] if baseline_ref else ""
    for local_name, raw_uri in missing_entries:
        if baseline_ref is not None and (local_name, raw_uri) in baseline_missing:
            warnings.append(
                f"{display_xml}: <{local_name}> pre-existing missing relative uri target "
                f"'{raw_uri}' (unchanged from base {short_base})"
            )
        else:
            errors.append(
                f"{display_xml}: <{local_name}> missing relative uri target '{raw_uri}'"
            )
    return errors, warnings


def check_relative_uris(
    root: ET.Element, xml_path: Path, repo_root: Path
) -> list[str]:
    errors, _ = check_relative_uris_with_baseline(
        root, xml_path, repo_root, baseline_ref=None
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


def normalize_xml_for_xmllint(raw_text: str, schema_filename: str) -> str | None:
    """Return normalized XML text for a temporary xmllint copy, or None if unchanged.

    Only applies narrowly scoped, schema-preserving adaptations:
      - `ILCD_FlowDataSet.xsd`: normalizes already-verified valid `<CASNumber>`
        values (unpadded 2-5 digit or 7-digit prefixes) to a valid 6-2-1 string
        so xmllint still enforces every other ILCD 1.1 XSD constraint; invalid
        CAS values are left untouched so both Python and xmllint fail closed.
      - `ILCD_LCIAMethodDataSet.xsd`: materializes the W3C-XSD-declared
        `default="en"` attribute on attribute-free `<generalComment>` tags to
        avoid libxml2's `xmlSchemaVAttributesComplex` internal error (rc=3).
    """
    if schema_filename == "ILCD_FlowDataSet.xsd":
        if "CASNumber" not in raw_text:
            return None

        changed = False

        def _replace_cas(match: re.Match[str]) -> str:
            nonlocal changed
            open_tag, value, close_tag = match.group(1), match.group(2), match.group(3)
            if ILCD_CAS_RE.fullmatch(value) or not is_valid_cas_number(value):
                return match.group(0)
            prefix, mid, chk = value.split("-")
            changed = True
            if len(prefix) < 6:
                normalized = f"{prefix.zfill(6)}-{mid}-{chk}"
            else:
                normalized = VALID_ILCD_CAS_PLACEHOLDER
            return f"{open_tag}{normalized}{close_tag}"

        updated = CAS_ELEMENT_RE.sub(_replace_cas, raw_text)
        return updated if changed else None

    if schema_filename == "ILCD_LCIAMethodDataSet.xsd":
        if "<generalComment" not in raw_text:
            return None
        updated, count = LCIA_GENERAL_COMMENT_NO_ATTR_RE.subn(
            r'<generalComment xml:lang="en"\1>', raw_text
        )
        return updated if count > 0 else None

    return None


def prepare_xmllint_target(
    xml_path: Path, schema_filename: str, temp_dir: Path, index: int
) -> Path:
    if schema_filename not in (
        "ILCD_FlowDataSet.xsd",
        "ILCD_LCIAMethodDataSet.xsd",
    ):
        return xml_path

    try:
        raw_text = xml_path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return xml_path
    normalized = normalize_xml_for_xmllint(raw_text, schema_filename)
    if normalized is None:
        return xml_path

    temp_path = temp_dir / f"{index:06d}_{xml_path.name}"
    temp_path.write_text(normalized, encoding="utf-8")
    return temp_path


def run_xmllint(
    xml_path: Path,
    schema_path: Path,
    catalog_path: Path,
    xmllint_bin: str,
    *,
    display_path: Path | None = None,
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
    if display_path is not None and display_path != xml_path:
        detail = detail.replace(str(xml_path), str(display_path))
    return False, detail or f"xmllint exited with status {proc.returncode}"


def run_xmllint_batch(
    xml_paths: list[Path],
    schema_filename: str,
    schema_path: Path,
    catalog_path: Path,
    xmllint_bin: str,
    repo_root: Path,
    *,
    batch_size: int = XMLLINT_BATCH_SIZE,
) -> list[str]:
    """Validate XML files against one XSD schema in bounded batches."""
    errors: list[str] = []
    env = os.environ.copy()
    env["XML_CATALOG_FILES"] = str(catalog_path)

    for start in range(0, len(xml_paths), batch_size):
        chunk_paths = xml_paths[start : start + batch_size]
        with tempfile.TemporaryDirectory(prefix="validate-xml-batch-") as tmp_name:
            tmp_dir = Path(tmp_name)
            chunk: list[tuple[Path, Path]] = [
                (
                    orig_path,
                    prepare_xmllint_target(orig_path, schema_filename, tmp_dir, idx),
                )
                for idx, orig_path in enumerate(chunk_paths)
            ]
            lint_args = [str(lint_path) for _, lint_path in chunk]
            proc = subprocess.run(
                [
                    xmllint_bin,
                    "--nonet",
                    "--noout",
                    "--schema",
                    str(schema_path),
                    *lint_args,
                ],
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            if proc.returncode == 0:
                continue

            validated_paths: set[str] = set()
            for line in (proc.stderr or "").splitlines():
                if line.endswith(" validates"):
                    validated_paths.add(line[: -len(" validates")])

            for orig_path, lint_path in chunk:
                if str(lint_path) in validated_paths:
                    continue
                ok, detail = run_xmllint(
                    lint_path,
                    schema_path,
                    catalog_path,
                    xmllint_bin,
                    display_path=orig_path,
                )
                if not ok:
                    display_xml = format_relpath(orig_path, repo_root)
                    errors.append(
                        f"{display_xml}: offline XSD validation failed: {detail}"
                    )

    return errors


def _validate_xml_python_checks(
    xml_path: Path,
    repo_root: Path,
    *,
    baseline_ref: str | None = None,
) -> tuple[list[str], list[str], str | None]:
    """Run Python structural checks and return `(errors, warnings, schema_filename)`."""
    errors: list[str] = []
    warnings: list[str] = []
    display_xml = format_relpath(xml_path, repo_root)

    try:
        tree = ET.parse(xml_path)
    except (ET.ParseError, OSError) as exc:
        errors.append(f"{display_xml}: XML well-formedness error: {exc}")
        return errors, warnings, None

    root = tree.getroot()
    uri_errors, uri_warnings = check_relative_uris_with_baseline(
        root, xml_path, repo_root, baseline_ref=baseline_ref
    )
    errors.extend(uri_errors)
    warnings.extend(uri_warnings)
    errors.extend(check_uuids(root, xml_path, repo_root))
    errors.extend(check_cas_numbers(root, xml_path, repo_root))

    root_key = split_clark_tag(root.tag)
    schema_filename = SCHEMA_MAP.get(root_key)
    if schema_filename is None and is_dataset_path(xml_path, repo_root):
        errors.append(
            f"{display_xml}: unrecognized ILCD root element {{{root_key[0]}}}{root_key[1]}"
        )
    return errors, warnings, schema_filename


def validate_xml_file(
    xml_path: Path,
    repo_root: Path,
    *,
    catalog_path: Path | None = None,
    use_xmllint: bool = True,
    require_xmllint: bool = False,
    xmllint_bin: str | None = None,
    baseline_ref: str | None = None,
) -> tuple[list[str], list[str]]:
    """Return (errors, warnings) for one XML file."""
    display_xml = format_relpath(xml_path, repo_root)
    errors, warnings, schema_filename = _validate_xml_python_checks(
        xml_path, repo_root, baseline_ref=baseline_ref
    )
    if schema_filename is None or not use_xmllint:
        return errors, warnings

    resolved_xmllint = (
        xmllint_bin if xmllint_bin is not None else shutil.which("xmllint")
    )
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

    with tempfile.TemporaryDirectory(prefix="validate-xml-") as tmp_name:
        lint_target = prepare_xmllint_target(
            xml_path, schema_filename, Path(tmp_name), 0
        )
        ok, detail = run_xmllint(
            lint_target,
            schema_path,
            resolved_catalog,
            resolved_xmllint,
            display_path=xml_path,
        )
    if not ok:
        errors.append(f"{display_xml}: offline XSD validation failed: {detail}")

    return errors, warnings


def validate_xml_files(
    targets: list[Path],
    repo_root: Path,
    *,
    catalog_path: Path | None = None,
    use_xmllint: bool = True,
    require_xmllint: bool = False,
    xmllint_bin: str | None = None,
    baseline_ref: str | None = None,
    batch_size: int = XMLLINT_BATCH_SIZE,
) -> tuple[list[str], list[str]]:
    """Validate multiple XML files with batched schema-grouped `xmllint`."""
    all_errors: list[str] = []
    all_warnings: list[str] = []
    schema_groups: dict[str, list[Path]] = {}

    for xml_path in targets:
        errors, warnings, schema_filename = _validate_xml_python_checks(
            xml_path, repo_root, baseline_ref=baseline_ref
        )
        all_errors.extend(errors)
        all_warnings.extend(warnings)
        if schema_filename is not None and use_xmllint:
            schema_groups.setdefault(schema_filename, []).append(xml_path)

    if not schema_groups or not use_xmllint:
        return all_errors, all_warnings

    resolved_xmllint = (
        xmllint_bin if xmllint_bin is not None else shutil.which("xmllint")
    )
    if not resolved_xmllint:
        message = "xmllint not found on PATH; skipped offline XSD validation"
        if require_xmllint:
            for paths in schema_groups.values():
                for xml_path in paths:
                    all_errors.append(f"{format_relpath(xml_path, repo_root)}: {message}")
        else:
            all_warnings.append(message)
        return all_errors, all_warnings

    resolved_catalog = catalog_path or (repo_root / "schemas" / "catalog.xml")
    if not resolved_catalog.is_file():
        for paths in schema_groups.values():
            for xml_path in paths:
                all_errors.append(
                    f"{format_relpath(xml_path, repo_root)}: missing XML catalog {resolved_catalog}"
                )
        return all_errors, all_warnings

    for schema_filename, xml_paths in sorted(schema_groups.items()):
        schema_path = repo_root / "schemas" / schema_filename
        if not schema_path.is_file():
            for xml_path in xml_paths:
                all_errors.append(
                    f"{format_relpath(xml_path, repo_root)}: missing bundled schema {schema_path}"
                )
            continue

        all_errors.extend(
            run_xmllint_batch(
                xml_paths,
                schema_filename,
                schema_path,
                resolved_catalog,
                resolved_xmllint,
                repo_root,
                batch_size=batch_size,
            )
        )

    return all_errors, all_warnings


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Validate changed XML files (well-formedness, relative URIs, "
            "refObjectId UUIDs, strict CAS check digits, and batched offline "
            "XSD via xmllint --nonet)."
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

    baseline_ref: str | None = None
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
            baseline_ref, targets = discover_changed_xml_files_with_base(
                repo_root, args.base, args.head
            )
        except RuntimeError as exc:
            print(str(exc), file=sys.stderr)
            return 2

    if not targets:
        print("No changed XML files to validate.")
        return 0

    xmllint_bin = None if args.no_xmllint else shutil.which("xmllint")
    all_errors, all_warnings = validate_xml_files(
        targets,
        repo_root,
        catalog_path=args.catalog,
        use_xmllint=not args.no_xmllint,
        require_xmllint=args.require_xmllint,
        xmllint_bin=xmllint_bin or "",
        baseline_ref=baseline_ref,
    )

    seen_warnings: set[str] = set()
    for warning in all_warnings:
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
