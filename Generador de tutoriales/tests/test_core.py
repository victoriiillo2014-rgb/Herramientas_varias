import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from recorder import event_matches_click
from window_host import descendant_process_ids, window_candidate_score

from core import (
    export_project, import_project_zip, make_step, new_project,
    normalize_project, safe_resource_path, validate_project
)


class ProcessTreeTests(unittest.TestCase):
    def test_collects_direct_and_indirect_descendants(self):
        rows = [(300, 200), (200, 100), (400, 100), (900, 800)]
        self.assertEqual(descendant_process_ids(100, rows), {100, 200, 300, 400})

    def test_keeps_root_when_it_has_no_descendants(self):
        self.assertEqual(descendant_process_ids(100, [(200, 999)]), {100})

    def test_keeps_previously_seen_processes_after_launcher_exits(self):
        known = {100, 200}
        rows = [(300, 200), (400, 999)]
        self.assertEqual(descendant_process_ids(known, rows), {100, 200, 300})


class WindowSelectionTests(unittest.TestCase):
    def test_unowned_main_window_beats_larger_owned_splash(self):
        main = window_candidate_score(240, 100, True, "Aplicación", 900_000, "TkTopLevel")
        splash = window_candidate_score(120, 100, False, "Cargando…", 1_200_000, "TkTopLevel")
        self.assertGreater(main, splash)

    def test_root_process_breaks_tie_between_unowned_windows(self):
        main = window_candidate_score(120, 120, True, "Ventana principal", 500_000, "TkTopLevel")
        child = window_candidate_score(240, 120, True, "Ventana auxiliar", 1_500_000, "TkTopLevel")
        self.assertGreater(main, child)

    def test_startup_title_is_penalized_even_when_owned(self):
        main = window_candidate_score(240, 100, True, "Editor", 700_000, "TkTopLevel")
        startup = window_candidate_score(120, 100, True, "Loading…", 900_000, "TkTopLevel")
        self.assertGreater(main, startup)

    def test_generic_window_names_are_not_tied_to_cambiador(self):
        first = window_candidate_score(120, 120, True, "Ventana principal", 500_000, "TkTopLevel")
        self.assertEqual(len(first), 6)

    def test_titled_child_window_beats_blank_launcher_window(self):
        main = window_candidate_score(240, 100, True, "Editor principal", 700_000, "TkTopLevel")
        launcher = window_candidate_score(100, 100, True, "", 900_000, "TkTopLevel")
        self.assertGreater(main, launcher)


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

    def test_warns_when_manual_step_has_recorded_event_condition(self):
        project = new_project("Avance manual")
        step = project["steps"][0]
        step["condition"] = {"type": "recorded_event", "event_id": "click-1", "timeout_seconds": 0}
        step["advance"] = "manual"
        _, warnings = validate_project(project)
        self.assertTrue(any("avance está configurado como manual" in warning for warning in warnings))

    def test_warns_when_automatic_step_has_no_trigger(self):
        project = new_project("Avance automático")
        step = project["steps"][0]
        step["advance"] = "al detectar acción"
        step["condition"] = {"type": "manual", "event_id": "", "timeout_seconds": 0}
        step["branches"] = []
        _, warnings = validate_project(project)
        self.assertTrue(any("no tiene ningún evento ni tiempo límite" in warning for warning in warnings))

    def test_accepts_automatic_step_with_timeout(self):
        project = new_project("Temporizador")
        step = project["steps"][0]
        step["advance"] = "al detectar acción"
        step["condition"] = {"type": "manual", "event_id": "", "timeout_seconds": 5}
        _, warnings = validate_project(project)
        self.assertFalse(any("no tiene ningún evento ni tiempo límite" in warning for warning in warnings))

    def test_timeout_can_be_configured_to_wait_without_advancing(self):
        project = new_project("Tiempo sin avance")
        step = project["steps"][0]
        step["advance"] = "al detectar acción"
        step["condition"] = {"type": "manual", "event_id": "", "timeout_seconds": 5, "timeout_action": "esperar"}
        _, warnings = validate_project(project)
        self.assertTrue(any("esperar sin avanzar" in warning for warning in warnings))

    def test_automatic_wait_timeout_does_not_count_as_trigger(self):
        project = new_project("Espera sin evento")
        step = project["steps"][0]
        step["advance"] = "al detectar acción"
        step["condition"] = {"type": "manual", "event_id": "", "timeout_seconds": 5, "timeout_action": "esperar"}
        _, warnings = validate_project(project)
        self.assertTrue(any("no tiene ningún evento ni tiempo límite" in warning for warning in warnings))

    def test_rejects_unknown_timeout_action(self):
        project = new_project("Acción inválida")
        project["steps"][0]["condition"]["timeout_action"] = "saltar"
        errors, _ = validate_project(project)
        self.assertTrue(any("acción de tiempo límite no reconocida" in error for error in errors))

    def test_legacy_projects_receive_default_timeout_action(self):
        project = new_project("Proyecto anterior")
        project["steps"][0]["condition"].pop("timeout_action", None)
        normalized = normalize_project(project)
        self.assertEqual(normalized["steps"][0]["condition"]["timeout_action"], "avanzar")


class EventMatchingTests(unittest.TestCase):
    def test_prefers_automation_id_even_if_control_moves(self):
        event = {"window":{"process_id":42}, "element":{"automation_id":"btn-generate","rect":[10,10,40,40]}}
        self.assertTrue(event_matches_click(event, 500, 300, {"process_id":42}, {"automation_id":"btn-generate"}))

    def test_rejects_wrong_process(self):
        event = {"window":{"process_id":42}, "element":{"automation_id":"btn-generate","rect":[10,10,40,40]}}
        self.assertFalse(event_matches_click(event, 20, 20, {"process_id":99}, {"automation_id":"btn-generate"}))

    def test_rejects_different_automation_id_even_inside_old_rectangle(self):
        event = {"window":{"process_id":42}, "element":{"automation_id":"btn-generate","rect":[10,10,40,40]}}
        self.assertFalse(event_matches_click(event, 20, 20, {"process_id":42}, {"automation_id":"btn-cancel"}))

    def test_uses_geometry_when_no_stable_selector_exists(self):
        event = {"window":{"process_id":42}, "element":{"rect":[100,100,160,140]}}
        self.assertTrue(event_matches_click(event, 120, 120, {"process_id":42}, {}))
        self.assertFalse(event_matches_click(event, 220, 220, {"process_id":42}, {}))

    def test_uses_relative_position_after_window_moves(self):
        event = {"window":{"process_id":42,"rect":[0,0,1000,800]},
                 "relative_to_window":{"x":0.5,"y":0.5},"element":{}}
        self.assertTrue(event_matches_click(event, 700, 500, {"process_id":42,"rect":[200,100,1200,900]}, {}))


if __name__ == "__main__":
    unittest.main()
