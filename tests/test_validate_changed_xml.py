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

FLOW_XML_TEMPLATE = """<?xml version="1.0" encoding="UTF-8" standalone="no"?>
<flowDataSet xmlns="http://lca.jrc.it/ILCD/Flow"
             xmlns:common="http://lca.jrc.it/ILCD/Common"
             xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
             version="1.1">
  <flowInformation>
    <dataSetInformation>
      <common:UUID>11111111-2222-3333-4444-555555555555</common:UUID>
      <name>
        <baseName xml:lang="en">Example Substance</baseName>
      </name>
      <classificationInformation>
        <common:elementaryFlowCategorization>
          <common:category level="0">Emissions</common:category>
        </common:elementaryFlowCategorization>
      </classificationInformation>
      {cas_block}
      {extra_block}
    </dataSetInformation>
    <quantitativeReference>
      <referenceToReferenceFlowProperty>0</referenceToReferenceFlowProperty>
    </quantitativeReference>
  </flowInformation>
  <modellingAndValidation>
    <LCIMethod>
      <typeOfDataSet>Elementary flow</typeOfDataSet>
    </LCIMethod>
  </modellingAndValidation>
  <administrativeInformation>
    <dataEntryBy>
      <common:timeStamp>2026-01-01T00:00:00Z</common:timeStamp>
    </dataEntryBy>
    <publicationAndOwnership>
      <common:dataSetVersion>01.00.000</common:dataSetVersion>
    </publicationAndOwnership>
  </administrativeInformation>
  <flowProperties>
    <flowProperty dataSetInternalID="0">
      <referenceToFlowPropertyDataSet type="flow property data set"
        refObjectId="93a60a56-a3c8-11da-a746-0800200b9a66"
        uri="../flowproperties/93a60a56-a3c8-11da-a746-0800200b9a66.xml">
        <common:shortDescription xml:lang="en">Mass</common:shortDescription>
      </referenceToFlowPropertyDataSet>
      <meanValue>1.0</meanValue>
    </flowProperty>
  </flowProperties>
</flowDataSet>
"""

LCIA_METHOD_XML_TEMPLATE = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<LCIAMethodDataSet xmlns="http://lca.jrc.it/ILCD/LCIAMethod"
                   xmlns:common="http://lca.jrc.it/ILCD/Common"
                   xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
                   version="1.1">
  <LCIAMethodInformation>
    <dataSetInformation>
      <common:UUID>22222222-3333-4444-5555-666666666666</common:UUID>
      <common:name xml:lang="en">Example Impact</common:name>
      <methodology>Environmental Footprint</methodology>
      <impactCategory>Ozone depletion</impactCategory>
    </dataSetInformation>
    <quantitativeReference>
      <referenceQuantity type="flow property data set"
        refObjectId="93a60a56-a3c8-11da-a746-0800200b9a66"
        uri="../flowproperties/93a60a56-a3c8-11da-a746-0800200b9a66.xml">
        <common:shortDescription xml:lang="en">Mass</common:shortDescription>
      </referenceQuantity>
    </quantitativeReference>
    <geography>
      <interventionLocation>GLO</interventionLocation>
    </geography>
  </LCIAMethodInformation>
  <modellingAndValidation>
    <useAdviceForDataSet xml:lang="en">Example advice</useAdviceForDataSet>
  </modellingAndValidation>
  <administrativeInformation>
    <dataGenerator>
      <common:referenceToPersonOrEntityGeneratingTheDataSet type="contact data set"
        refObjectId="a97a0155-0234-4b87-b4ce-a45da52f2a40">
        <common:shortDescription xml:lang="en">Example Generator</common:shortDescription>
      </common:referenceToPersonOrEntityGeneratingTheDataSet>
    </dataGenerator>
    <dataEntryBy>
      <common:timeStamp>2026-01-01T00:00:00Z</common:timeStamp>
    </dataEntryBy>
    <publicationAndOwnership>
      <common:dataSetVersion>01.00.000</common:dataSetVersion>
    </publicationAndOwnership>
  </administrativeInformation>
  <characterisationFactors>
    <factor>
      <referenceToFlowDataSet type="flow data set"
        refObjectId="11111111-2222-3333-4444-555555555555"
        uri="../flows/11111111-2222-3333-4444-555555555555.xml">
        <common:shortDescription xml:lang="en">Example Substance</common:shortDescription>
      </referenceToFlowDataSet>
      <exchangeDirection>Output</exchangeDirection>
      <meanValue>0.14</meanValue>
      <dataDerivationTypeStatus>Calculated</dataDerivationTypeStatus>
      {comment_block}
    </factor>
    {extra_factor_block}
  </characterisationFactors>
</LCIAMethodDataSet>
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
        (root / "tiangong_lca_data" / "flows").mkdir(parents=True)
        (root / "tiangong_lca_data" / "flowproperties").mkdir(parents=True)
        (root / "tiangong_lca_data" / "lciamethods").mkdir(parents=True)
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
        (
            root
            / "tiangong_lca_data"
            / "flowproperties"
            / "93a60a56-a3c8-11da-a746-0800200b9a66.xml"
        ).write_text("<placeholder/>\n", encoding="utf-8")
        (
            root
            / "tiangong_lca_data"
            / "flows"
            / "11111111-2222-3333-4444-555555555555.xml"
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

    @unittest.skipUnless(shutil.which("xmllint"), "xmllint not installed")
    def test_cas_number_strict_validation_and_seven_digit_support(self) -> None:
        with self._create_sandbox() as tmp_name:
            root = Path(tmp_name)
            for label, cas in [
                ("unpadded", "71-55-6"),
                ("padded6", "000071-55-6"),
                ("seven-digit", "1000172-11-1"),
            ]:
                xml_path = root / "tiangong_lca_data" / "flows" / f"{label}.xml"
                xml_path.write_text(
                    FLOW_XML_TEMPLATE.format(
                        cas_block=f"<CASNumber>{cas}</CASNumber>", extra_block=""
                    ),
                    encoding="utf-8",
                )
                errors, warnings = VALIDATOR.validate_xml_file(
                    xml_path, root, use_xmllint=True, require_xmllint=True
                )
                self.assertEqual(errors, [], msg=f"{label} ({cas}): {errors}")
                self.assertEqual(warnings, [])

            # Invalid CAS check digit must fail closed (both Python and XSD).
            bad_check = root / "tiangong_lca_data" / "flows" / "bad-check.xml"
            bad_check.write_text(
                FLOW_XML_TEMPLATE.format(
                    cas_block="<CASNumber>71-55-7</CASNumber>", extra_block=""
                ),
                encoding="utf-8",
            )
            errors_bad_check, _ = VALIDATOR.validate_xml_file(
                bad_check, root, use_xmllint=True, require_xmllint=True
            )
            self.assertTrue(
                any("invalid CAS number '71-55-7'" in e for e in errors_bad_check),
                msg=errors_bad_check,
            )

            # Malformed CAS format must fail closed.
            bad_fmt = root / "tiangong_lca_data" / "flows" / "bad-fmt.xml"
            bad_fmt.write_text(
                FLOW_XML_TEMPLATE.format(
                    cas_block="<CASNumber>CID 7857</CASNumber>", extra_block=""
                ),
                encoding="utf-8",
            )
            errors_bad_fmt, _ = VALIDATOR.validate_xml_file(
                bad_fmt, root, use_xmllint=True, require_xmllint=True
            )
            self.assertTrue(
                any("invalid CAS number 'CID 7857'" in e for e in errors_bad_fmt),
                msg=errors_bad_fmt,
            )

            # Valid unpadded CAS must NOT relax other XSD constraints.
            bad_xsd = root / "tiangong_lca_data" / "flows" / "bad-xsd.xml"
            bad_xsd.write_text(
                FLOW_XML_TEMPLATE.format(
                    cas_block="<CASNumber>1000172-11-1</CASNumber>",
                    extra_block="<unexpectedElement/>",
                ),
                encoding="utf-8",
            )
            errors_bad_xsd, _ = VALIDATOR.validate_xml_file(
                bad_xsd, root, use_xmllint=True, require_xmllint=True
            )
            self.assertEqual(len(errors_bad_xsd), 1, msg=errors_bad_xsd)
            self.assertIn("offline XSD validation failed", errors_bad_xsd[0])
            self.assertIn("bad-xsd.xml", errors_bad_xsd[0])

    @unittest.skipUnless(shutil.which("xmllint"), "xmllint not installed")
    def test_lcia_method_empty_general_comment_passes_and_invalid_fails(self) -> None:
        with self._create_sandbox() as tmp_name:
            root = Path(tmp_name)
            for label, comment_block in [
                ("self-closing", "<generalComment/>"),
                ("unattributed-text", "<generalComment>Emissions to air</generalComment>"),
            ]:
                lcia_ok = root / "tiangong_lca_data" / "lciamethods" / f"{label}.xml"
                lcia_ok.write_text(
                    LCIA_METHOD_XML_TEMPLATE.format(
                        comment_block=comment_block, extra_factor_block=""
                    ),
                    encoding="utf-8",
                )
                errors, warnings = VALIDATOR.validate_xml_file(
                    lcia_ok, root, use_xmllint=True, require_xmllint=True
                )
                self.assertEqual(errors, [], msg=f"{label}: {errors}")
                self.assertEqual(warnings, [])

            lcia_bad = root / "tiangong_lca_data" / "lciamethods" / "bad-lcia.xml"
            lcia_bad.write_text(
                LCIA_METHOD_XML_TEMPLATE.format(
                    comment_block="<generalComment/>",
                    extra_factor_block="<unexpectedElement/>",
                ),
                encoding="utf-8",
            )
            errors_bad, _ = VALIDATOR.validate_xml_file(
                lcia_bad, root, use_xmllint=True, require_xmllint=True
            )
            self.assertEqual(len(errors_bad), 1, msg=errors_bad)
            self.assertIn("offline XSD validation failed", errors_bad[0])
            self.assertIn("bad-lcia.xml", errors_bad[0])

    @unittest.skipUnless(shutil.which("xmllint"), "xmllint not installed")
    def test_batched_xmllint_reports_exact_failing_paths(self) -> None:
        with self._create_sandbox() as tmp_name:
            root = Path(tmp_name)
            valid_paths = []
            for idx in range(5):
                p = root / "tiangong_lca_data" / "flows" / f"ok-{idx}.xml"
                p.write_text(
                    FLOW_XML_TEMPLATE.format(
                        cas_block="<CASNumber>71-55-6</CASNumber>", extra_block=""
                    ),
                    encoding="utf-8",
                )
                valid_paths.append(p)

            errors_all_ok, warnings_all_ok = VALIDATOR.validate_xml_files(
                valid_paths, root, use_xmllint=True, require_xmllint=True, batch_size=2
            )
            self.assertEqual(errors_all_ok, [])
            self.assertEqual(warnings_all_ok, [])

            bad = root / "tiangong_lca_data" / "flows" / "broken-in-batch.xml"
            bad.write_text(
                FLOW_XML_TEMPLATE.format(
                    cas_block="<CASNumber>1000172-11-1</CASNumber>",
                    extra_block="<unexpectedElement/>",
                ),
                encoding="utf-8",
            )
            errors_mixed, _ = VALIDATOR.validate_xml_files(
                [*valid_paths, bad],
                root,
                use_xmllint=True,
                require_xmllint=True,
                batch_size=3,
            )
            self.assertEqual(len(errors_mixed), 1, msg=errors_mixed)
            self.assertIn("tiangong_lca_data/flows/broken-in-batch.xml", errors_mixed[0])
            self.assertIn("offline XSD validation failed", errors_mixed[0])
            self.assertNotIn("validate-xml-batch-", errors_mixed[0])

    def test_diff_scoped_relative_uri_warns_preexisting_and_fails_new_or_deleted(
        self,
    ) -> None:
        with self._create_sandbox() as tmp_name:
            root = Path(tmp_name)
            _git(root, "init", "--quiet", "-b", "main")
            _git(root, "config", "user.email", "test@example.com")
            _git(root, "config", "user.name", "Test User")

            # Base commit has a source referencing one pre-existing missing PDF and one existing PDF.
            src = (
                root
                / "tiangong_lca_data"
                / "sources"
                / "4bc9807c-8f71-409d-91a0-b6e84199aa78.xml"
            )
            base_xml = VALID_SOURCE_XML.replace(
                '<referenceToDigitalFile uri="../external_docs/example.pdf"/>',
                '<referenceToDigitalFile uri="../external_docs/example.pdf"/>\n'
                '      <referenceToDigitalFile uri="../external_docs/preexisting-missing.pdf"/>',
            )
            src.write_text(base_xml, encoding="utf-8")
            _git(root, "add", ".")
            _git(root, "commit", "--quiet", "-m", "base with pre-existing missing uri")
            _git(root, "checkout", "--quiet", "-b", "feature")

            # 1. Modify unrelated field: pre-existing missing URI warns and exits 0.
            modified_ok = base_xml.replace("Example Source", "Example Source Updated")
            src.write_text(modified_ok, encoding="utf-8")
            proc_warn = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT_PATH),
                    "--repo-root",
                    str(root),
                    "--base",
                    "main",
                    "--no-xmllint",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_warn.returncode, 0, msg=proc_warn.stderr)
            self.assertIn("pre-existing missing relative uri target", proc_warn.stderr)
            self.assertIn("preexisting-missing.pdf", proc_warn.stderr)

            # 2. Newly introduce another missing URI: must fail closed.
            modified_new_missing = modified_ok.replace(
                '<referenceToDigitalFile uri="../external_docs/example.pdf"/>',
                '<referenceToDigitalFile uri="../external_docs/example.pdf"/>\n'
                '      <referenceToDigitalFile uri="../external_docs/newly-missing.pdf"/>',
            )
            src.write_text(modified_new_missing, encoding="utf-8")
            proc_new_fail = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT_PATH),
                    "--repo-root",
                    str(root),
                    "--base",
                    "main",
                    "--no-xmllint",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_new_fail.returncode, 1)
            self.assertIn("newly-missing.pdf", proc_new_fail.stderr)
            self.assertIn("ERROR:", proc_new_fail.stderr)

            # 3. Restore modified_ok but delete example.pdf (which existed in base): must fail closed.
            src.write_text(modified_ok, encoding="utf-8")
            (root / "tiangong_lca_data" / "external_docs" / "example.pdf").unlink()
            proc_del_fail = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT_PATH),
                    "--repo-root",
                    str(root),
                    "--base",
                    "main",
                    "--no-xmllint",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_del_fail.returncode, 1)
            self.assertIn("example.pdf", proc_del_fail.stderr)
            self.assertIn("ERROR:", proc_del_fail.stderr)

            # 4. Explicit file invocation (no --base diff mode) stays strict on missing URIs.
            proc_explicit = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT_PATH),
                    "--repo-root",
                    str(root),
                    "--no-xmllint",
                    str(src),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_explicit.returncode, 1)
            self.assertIn("preexisting-missing.pdf", proc_explicit.stderr)


if __name__ == "__main__":
    unittest.main()
