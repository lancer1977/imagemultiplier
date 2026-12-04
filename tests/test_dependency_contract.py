from pathlib import Path
import unittest
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
MSBUILD_NS = {"m": "http://schemas.microsoft.com/developer/msbuild/2003"}

# Expected pins are hardcoded on purpose: they must not be derived from the files under test.
# Each entry: package id -> (version, {csproj Reference Include name: lib-relative DLL path}).
# lib folder names are the exact folder names inside the published nupkg for that version.
EXPECTED_PACKAGES = {
    "ICSharpCode.NRefactory": (
        "5.5.1",
        {
            "ICSharpCode.NRefactory": r"lib\Net40\ICSharpCode.NRefactory.dll",
            "ICSharpCode.NRefactory.Cecil": r"lib\Net40\ICSharpCode.NRefactory.Cecil.dll",
            "ICSharpCode.NRefactory.CSharp": r"lib\Net40\ICSharpCode.NRefactory.CSharp.dll",
            "ICSharpCode.NRefactory.Xml": r"lib\Net40\ICSharpCode.NRefactory.Xml.dll",
        },
    ),
    # 1.3.5 is the highest release with a net40 lib folder (1.3.6+ ships net45/net472 only).
    "Mono.Addins": ("1.3.5", {"Mono.Addins": r"lib\net40\Mono.Addins.dll"}),
    # Held at 0.9.5.4: ICSharpCode.NRefactory.Cecil 5.5.1 binds Mono.Cecil 0.9.5.0 exactly.
    "Mono.Cecil": (
        "0.9.5.4",
        {
            "Mono.Cecil": r"lib\net40\Mono.Cecil.dll",
            "Mono.Cecil.Mdb": r"lib\net40\Mono.Cecil.Mdb.dll",
            "Mono.Cecil.Pdb": r"lib\net40\Mono.Cecil.Pdb.dll",
            "Mono.Cecil.Rocks": r"lib\net40\Mono.Cecil.Rocks.dll",
        },
    ),
    "Newtonsoft.Json": (
        "13.0.4",
        {
            "Newtonsoft.Json, Version=13.0.0.0, Culture=neutral, "
            "PublicKeyToken=30ad4fe6b2a6aeed, processorArchitecture=MSIL": r"lib\net40\Newtonsoft.Json.dll"
        },
    ),
    # Held at 1.1.0: Svg 3.0.84 (net35) binds Fizzler 1.1.21209.0; newer Fizzler is netstandard-only.
    "Fizzler": ("1.1.0", {"Fizzler": r"lib\net35\Fizzler.dll"}),
    # Held at 3.0.84: the last Svg release with a net35 lib; later releases need net452+.
    "Svg": ("3.0.84", {"Svg": r"lib\net35\Svg.dll"}),
}


def load_packages() -> dict:
    root = ET.parse(ROOT / "ImageMultiplier/packages.config").getroot()
    return {p.get("id"): p.get("version") for p in root.findall("package")}


def load_hint_paths() -> dict:
    root = ET.parse(ROOT / "ImageMultiplier/ImageMultiplier.csproj").getroot()
    return {
        ref.get("Include"): ref.findtext("m:HintPath", namespaces=MSBUILD_NS)
        for ref in root.iterfind(".//m:Reference", MSBUILD_NS)
        if ref.find("m:HintPath", MSBUILD_NS) is not None
    }


class PackageContractTests(unittest.TestCase):
    def test_packages_config_declares_exactly_the_expected_versions(self) -> None:
        expected = {pkg_id: version for pkg_id, (version, _) in EXPECTED_PACKAGES.items()}
        self.assertEqual(expected, load_packages())

    def test_every_package_has_matching_hint_paths_with_same_version(self) -> None:
        hints = load_hint_paths()
        for pkg_id, (version, refs) in EXPECTED_PACKAGES.items():
            for include, lib_path in refs.items():
                with self.subTest(package=pkg_id, reference=include):
                    self.assertIn(include, hints)
                    self.assertEqual(rf"..\packages\{pkg_id}.{version}\{lib_path}", hints[include])

    def test_every_hint_path_belongs_to_a_declared_package(self) -> None:
        # No orphan HintPaths: each one must resolve into ..\packages\<id>.<version>\ of a
        # package declared in packages.config with that exact version.
        packages = load_packages()
        for include, hint in load_hint_paths().items():
            with self.subTest(reference=include):
                self.assertTrue(hint.startswith("..\\packages\\"), hint)
                folder = hint.split("\\")[2]
                self.assertTrue(
                    any(folder == f"{pid}.{ver}" for pid, ver in packages.items()),
                    f"{hint} does not match any packages.config entry",
                )

    def test_packages_config_declares_each_package_once(self) -> None:
        root = ET.parse(ROOT / "ImageMultiplier/packages.config").getroot()
        ids = [p.get("id") for p in root.findall("package")]
        self.assertEqual(len(ids), len(set(ids)))


class SvgRuntimeDependencyTests(unittest.TestCase):
    def test_fizzler_is_declared_for_svg_css_selectors(self) -> None:
        # Svg 3.0.84 declares Fizzler >= 1.1.0 for net35; packages.config must list it
        # explicitly because this legacy project does not resolve transitive dependencies.
        self.assertEqual("1.1.0", load_packages().get("Fizzler"))

    def test_fizzler_assembly_is_referenced_by_project(self) -> None:
        self.assertEqual(
            r"..\packages\Fizzler.1.1.0\lib\net35\Fizzler.dll",
            load_hint_paths().get("Fizzler"),
        )


if __name__ == "__main__":
    unittest.main()
