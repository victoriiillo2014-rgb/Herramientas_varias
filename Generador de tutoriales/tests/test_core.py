import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from core import (
    export_project, import_project_zip, make_step, new_project,
    normalize_project, safe_resource_path, validate_project
)


class ProjectCoreTests(unittest.TestCase):
    def test_starter_template_is_valid(self):
        project = normalize_project(new_project("Primera creación"))
        errors, warnings = validate_project(project)
        self.assertEqual(errors, [])
        self.assertEqual(len(project["steps"]), 4)
        self.assertEqual(project["steps"][-1]["title"], "Copiar el resultado")

    def test_export_import_keeps_selected_resources(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            library = root / "tests"
            (library / "BASE").mkdir(parents=True)
            (library / "BASE" / "persona.jpg").write_bytes(b"fake-image-data")
            (library / "ROPA").mkdir()
            (library / "ROPA" / "vestido.jpg").write_bytes(b"not-included")
            project = new_project("Prueba ZIP")
            project["resources"] = [
                {"category": "BASE", "path": "BASE/persona.jpg", "include_in_export": True},
                {"category": "ROPA", "path": "ROPA/vestido.jpg", "include_in_export": False},
            ]
            output = root / "entrega.zip"
            export_project(project, library, output)
            with zipfile.ZipFile(output) as archive:
                names = set(archive.namelist())
                self.assertIn("tutorial.json", names)
                self.assertIn("manifest.json", names)
                self.assertIn("recursos/BASE/persona.jpg", names)
                self.assertNotIn("recursos/ROPA/vestido.jpg", names)
                manifest = json.loads(archive.read("manifest.json"))
                self.assertFalse(manifest["contains_application_executable"])
            imported = import_project_zip(output, root / "projects")
            self.assertTrue(imported.is_file())
            self.assertTrue((imported.parent / "recursos" / "BASE" / "persona.jpg").is_file())
            data = json.loads(imported.read_text(encoding="utf-8"))
            self.assertEqual(data["resources"][0]["path"], "BASE/persona.jpg")

    def test_rejects_traversal_paths(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaises(ValueError):
                safe_resource_path(root, "../outside.txt")
            malicious = root / "malicious.zip"
            with zipfile.ZipFile(malicious, "w") as archive:
                archive.writestr("../outside.txt", "bad")
                archive.writestr("tutorial.json", json.dumps(new_project()))
            with self.assertRaises(ValueError):
                import_project_zip(malicious, root / "out")

    def test_validates_branch_destinations(self):
        project = new_project("Ramas")
        project["steps"][0]["branches"] = [{"when": "respuesta", "next_step": "no-existe"}]
        errors, _ = validate_project(project)
        self.assertTrue(any("destino inexistente" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
