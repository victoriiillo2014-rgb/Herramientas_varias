import unittest

from window_host import descendant_process_ids, same_install_directory, window_candidate_score, window_process_match


class ProcessTreeTests(unittest.TestCase):
    def test_finds_direct_and_indirect_descendants(self):
        rows = [(200, 100), (300, 200), (400, 300), (500, 999)]
        self.assertEqual(descendant_process_ids(100, rows), {100, 200, 300, 400})

    def test_keeps_known_processes_when_parent_has_exited(self):
        rows = [(300, 1), (400, 300)]
        self.assertEqual(descendant_process_ids({100, 300}, rows), {100, 300, 400})


class WindowProcessMatchTests(unittest.TestCase):
    def test_pid_tree_is_primary_match(self):
        self.assertTrue(window_process_match(300, {100, 300}, False, False, None, 1000))

    def test_exact_executable_path_matches_existing_single_instance(self):
        self.assertTrue(window_process_match(900, {100}, True, False, 10, 1000))

    def test_new_helper_in_same_installation_matches_only_after_launch(self):
        self.assertTrue(window_process_match(900, {100}, False, True, 1001, 1000))
        self.assertFalse(window_process_match(900, {100}, False, True, 900, 1000))

    def test_unrelated_new_window_is_rejected(self):
        self.assertFalse(window_process_match(900, {100}, False, False, 1001, 1000))


class WindowCandidateTests(unittest.TestCase):
    def test_real_main_window_beats_startup_splash(self):
        main = window_candidate_score(100, 100, True, "Cambiador", 900000, "TkTopLevel")
        splash = window_candidate_score(200, 100, True, "Cargando...", 1200000, "TkTopLevel")
        self.assertGreater(main, splash)

    def test_root_process_breaks_otherwise_equal_tie(self):
        root = window_candidate_score(100, 100, True, "Cambiador", 500000, "TkTopLevel")
        helper = window_candidate_score(200, 100, True, "Cambiador", 500000, "TkTopLevel")
        self.assertGreater(root, helper)

    def test_same_install_directory_accepts_existing_helper_process(self):
        self.assertTrue(same_install_directory(r"C:\\Apps\\Cambiador\\Internal\\CambiadorUI.exe", r"C:\\Apps\\Cambiador\\Cambiador.exe"))
        self.assertFalse(same_install_directory(r"C:\\Other\\CambiadorUI.exe", r"C:\\Apps\\Cambiador\\Cambiador.exe"))

    def test_ownerless_main_window_is_preferred(self):
        main = window_candidate_score(100, 100, True, "Cambiador", 500000, "TkTopLevel")
        owned = window_candidate_score(100, 100, False, "Ventana auxiliar", 500000, "TkTopLevel")
        self.assertGreater(main, owned)


if __name__ == "__main__":
    unittest.main()
