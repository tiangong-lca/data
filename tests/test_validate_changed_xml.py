import importlib.util
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = REPO_ROOT / "scripts" / "validate-changed-xml.py"

SPEC = importlib.util.spec_from_file_location("validate_changed_xml", SCRIPT_PATH)
assert SPEC is not None and SPEC.loader is not None
VALIDATOR = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(VALIDATOR)


VALID_SOURCE_XML = """<?xml version="1.0" encoding="utf-8"?>
<sourceDataSet xmlns="http://lca.jrc.it/ILCD/Source"
               xmlns:common="http://lca.jrc.it/ILCD/Common"
               xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
               version="1.1">
  <sourceInformation>
    <dataSetInformation>
      <common:UUID>4bc9807c-8f71-409d-91a0-b6e84199aa78</common:UUID>
      <common:shortName xml:lang="en">Example Source</common:shortName>
      <referenceToDigitalFile uri="../external_docs/example.pdf"/>
    </dataSetInformation>
  </sourceInformation>
  <administrativeInformation>
    <dataEntryBy>
      <common:timeStamp>2026-01-01T00:00:00Z</common:timeStamp>
      <common:referenceToDataSetFormat type="source data set"
        refObjectId="a97a0155-0234-4b87-b4ce-a45da52f2a40"
        uri="../sources/a97a0155-0234-4b87-b4ce-a45da52f2a40.xml"/>
    </dataEntryBy>
    <publicationAndOwnership>
      <common:dataSetVersion>01.00.000</common:dataSetVersion>
    </publicationAndOwnership>
  </administrativeInformation>
</sourceDataSet>
"""

VALID_METHODOLOGIES_XML = """<?xml version="1.0" encoding="UTF-8"?>
<ILCDLCIAMethodologies xmlns="http://lca.jrc.it/ILCD/LCIAMethodologies">
  <methodology name="Environmental Footprint"/>
</ILCDLCIAMethodologies>
"""


def _git(repo: Path, *args: str) -> str:
    env = VALIDATOR.clean_git_env()
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        env=env,
        check=True,
    )
    return proc.stdout.strip()


class ValidateChangedXmlTests(unittest.TestCase):
    def _create_sandbox(self) -> tempfile.TemporaryDirectory:
        tmp = tempfile.TemporaryDirectory()
        root = Path(tmp.name)
        shutil.copytree(REPO_ROOT / "schemas", root / "schemas")
        (root / "tiangong_lca_data" / "sources").mkdir(parents=True)
        (root / "tiangong_lca_data" / "external_docs").mkdir(parents=True)
        (root / "tiangong_lca_data" / "external_docs" / "example.pdf").write_text(
            "stub\n", encoding="utf-8"
        )
        (
            root
            / "tiangong_lca_data"
            / "sources"
            / "a97a0155-0234-4b87-b4ce-a45da52f2a40.xml"
        ).write_text("<placeholder/>\n", encoding="utf-8")
        return tmp

    def test_valid_source_xml_passes_checks(self) -> None:
        with self._create_sandbox() as tmp_name:
            root = Path(tmp_name)
            xml_path = (
                root
                / "tiangong_lca_data"
                / "sources"
                / "4bc9807c-8f71-409d-91a0-b6e84199aa78.xml"
            )
            xml_path.write_text(VALID_SOURCE_XML, encoding="utf-8")
            errors, warnings = VALIDATOR.validate_xml_file(
                xml_path, root, use_xmllint=False
            )
            self.assertEqual(errors, [])
            self.assertEqual(warnings, [])

    def test_malformed_xml_fails(self) -> None:
        with self._create_sandbox() as tmp_name:
            root = Path(tmp_name)
            xml_path = root / "tiangong_lca_data" / "sources" / "broken.xml"
            xml_path.write_text("<sourceDataSet><unclosed></sourceDataSet>", encoding="utf-8")
            errors, _ = VALIDATOR.validate_xml_file(xml_path, root, use_xmllint=False)
            self.assertEqual(len(errors), 1)
            self.assertIn("well-formedness", errors[0])

    def test_missing_relative_uri_and_escape_fail_while_external_urls_ignored(
        self,
    ) -> None:
        with self._create_sandbox() as tmp_name:
            root = Path(tmp_name)
            xml_path = root / "tiangong_lca_data" / "sources" / "refs.xml"
            xml_path.write_text(
                """<?xml version="1.0" encoding="utf-8"?>
<sourceDataSet xmlns="http://lca.jrc.it/ILCD/Source" xmlns:common="http://lca.jrc.it/ILCD/Common">
  <sourceInformation>
    <dataSetInformation>
      <common:UUID>4bc9807c-8f71-409d-91a0-b6e84199aa78</common:UUID>
      <referenceToDigitalFile uri="https://example.com/ok.pdf"/>
      <referenceToDigitalFile uri="../external_docs/does-not-exist.pdf"/>
      <referenceToDigitalFile uri="../../../../etc/passwd"/>
    </dataSetInformation>
  </sourceInformation>
</sourceDataSet>
""",
                encoding="utf-8",
            )
            errors, _ = VALIDATOR.validate_xml_file(xml_path, root, use_xmllint=False)
            self.assertEqual(len(errors), 2)
            self.assertTrue(any("missing relative uri target" in e for e in errors))
            self.assertTrue(any("escapes repository root" in e for e in errors))

    def test_invalid_ref_object_id_and_uuid_fail(self) -> None:
        with self._create_sandbox() as tmp_name:
            root = Path(tmp_name)
            xml_path = root / "tiangong_lca_data" / "sources" / "bad-uuid.xml"
            xml_path.write_text(
                """<?xml version="1.0" encoding="utf-8"?>
<sourceDataSet xmlns="http://lca.jrc.it/ILCD/Source" xmlns:common="http://lca.jrc.it/ILCD/Common">
  <sourceInformation>
    <dataSetInformation>
      <common:UUID>NOT-A-UUID</common:UUID>
    </dataSetInformation>
  </sourceInformation>
  <administrativeInformation>
    <dataEntryBy>
      <common:referenceToDataSetFormat refObjectId="A97A0155-0234-4B87-B4CE-A45DA52F2A40"
        uri="../sources/a97a0155-0234-4b87-b4ce-a45da52f2a40.xml"/>
    </dataEntryBy>
  </administrativeInformation>
</sourceDataSet>
""",
                encoding="utf-8",
            )
            errors, _ = VALIDATOR.validate_xml_file(xml_path, root, use_xmllint=False)
            self.assertEqual(len(errors), 2)
            self.assertTrue(any("common:UUID" in e for e in errors))
            self.assertTrue(any("refObjectId" in e for e in errors))

    def test_missing_xmllint_warns_by_default_and_fails_when_required(self) -> None:
        with self._create_sandbox() as tmp_name:
            root = Path(tmp_name)
            xml_path = root / "tiangong_lca_data" / "ILCDLCIAMethodologies.xml"
            xml_path.write_text(VALID_METHODOLOGIES_XML, encoding="utf-8")

            errors, warnings = VALIDATOR.validate_xml_file(
                xml_path, root, use_xmllint=True, require_xmllint=False, xmllint_bin=""
            )
            self.assertEqual(errors, [])
            self.assertEqual(len(warnings), 1)
            self.assertIn("xmllint not found", warnings[0])

            errors_req, _ = VALIDATOR.validate_xml_file(
                xml_path, root, use_xmllint=True, require_xmllint=True, xmllint_bin=""
            )
            self.assertEqual(len(errors_req), 1)
            self.assertIn("xmllint not found", errors_req[0])

    @unittest.skipUnless(shutil.which("xmllint"), "xmllint not installed")
    def test_offline_xmllint_passes_valid_and_rejects_schema_invalid(self) -> None:
        with self._create_sandbox() as tmp_name:
            root = Path(tmp_name)
            valid_xml = (
                root
                / "tiangong_lca_data"
                / "sources"
                / "4bc9807c-8f71-409d-91a0-b6e84199aa78.xml"
            )
            valid_xml.write_text(VALID_SOURCE_XML, encoding="utf-8")
            errors, warnings = VALIDATOR.validate_xml_file(
                valid_xml, root, use_xmllint=True, require_xmllint=True
            )
            self.assertEqual(errors, [])
            self.assertEqual(warnings, [])

            invalid_xml = root / "tiangong_lca_data" / "sources" / "schema-invalid.xml"
            invalid_xml.write_text(
                """<?xml version="1.0" encoding="utf-8"?>
<sourceDataSet xmlns="http://lca.jrc.it/ILCD/Source" version="1.1">
  <unexpectedElement/>
</sourceDataSet>
""",
                encoding="utf-8",
            )
            errors_bad, _ = VALIDATOR.validate_xml_file(
                invalid_xml, root, use_xmllint=True, require_xmllint=True
            )
            self.assertEqual(len(errors_bad), 1)
            self.assertIn("offline XSD validation failed", errors_bad[0])

    def test_pr_gate_requires_exact_changed_files_and_offline_schema_checks(self) -> None:
        workflow = (REPO_ROOT / ".github/workflows/validate-xml.yml").read_text()
        self.assertIn("  pull_request:\n    branches: [main]", workflow)
        self.assertIn("      - tiangong_lca_data/**", workflow)
        self.assertIn("  contents: read", workflow)
        self.assertNotIn("pull_request_target:", workflow)
        self.assertNotIn("secrets.", workflow)
        self.assertIn("ref: ${{ github.event.pull_request.head.sha }}", workflow)
        self.assertIn("fetch-depth: 0", workflow)
        self.assertIn("persist-credentials: false", workflow)
        self.assertIn("BASE_SHA: ${{ github.event.pull_request.base.sha }}", workflow)
        self.assertIn("HEAD_SHA: ${{ github.event.pull_request.head.sha }}", workflow)
        self.assertIn(
            'python3 scripts/validate-changed-xml.py --base "$BASE_SHA" --head "$HEAD_SHA" --require-xmllint',
            workflow,
        )

    def test_git_diff_discovery_and_cli_invocation(self) -> None:
        with self._create_sandbox() as tmp_name:
            root = Path(tmp_name)
            _git(root, "init", "--quiet", "-b", "main")
            _git(root, "config", "user.email", "test@example.com")
            _git(root, "config", "user.name", "Test User")

            # Seed an already-broken historical file in base commit to verify change-scoping ignores it.
            legacy = root / "tiangong_lca_data" / "sources" / "legacy.xml"
            legacy.write_text("<sourceDataSet><broken>", encoding="utf-8")
            _git(root, "add", ".")
            _git(root, "commit", "--quiet", "-m", "base")
            _git(root, "checkout", "--quiet", "-b", "feature")

            good = (
                root
                / "tiangong_lca_data"
                / "sources"
                / "4bc9807c-8f71-409d-91a0-b6e84199aa78.xml"
            )
            good.write_text(VALID_SOURCE_XML, encoding="utf-8")
            _git(root, "add", str(good))
            _git(root, "commit", "--quiet", "-m", "add valid source")

            changed = VALIDATOR.discover_changed_xml_files(root, "main", "HEAD")
            self.assertEqual(changed, [good])

            proc = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT_PATH),
                    "--repo-root",
                    str(root),
                    "--base",
                    "main",
                    "--head",
                    "HEAD",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            self.assertIn("Validated 1 XML file(s) with 0 errors.", proc.stdout)

            # Mutate the changed file to introduce a broken relative uri and confirm CLI fails.
            good.write_text(
                VALID_SOURCE_XML.replace("example.pdf", "missing.pdf"),
                encoding="utf-8",
            )
            proc_fail = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT_PATH),
                    "--repo-root",
                    str(root),
                    "--base",
                    "main",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_fail.returncode, 1)
            self.assertIn("missing relative uri target", proc_fail.stderr)


if __name__ == "__main__":
    unittest.main()
