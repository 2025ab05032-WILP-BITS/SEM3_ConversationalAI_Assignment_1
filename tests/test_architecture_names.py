import unittest

from experiments.check_architecture_names import check_diagrams, check_labels


class ArchitectureNamesTests(unittest.TestCase):
    def test_current_diagrams_reference_real_sources(self):
        """Verifies that all current architecture diagrams reference files and symbols that exist in the codebase."""
        self.assertEqual(check_diagrams(), [])

    def test_reports_missing_files_and_wrong_module_symbols(self):
        # Check that the diagram validator reports both an unknown file and a symbol in the wrong module.
        labels = "service_mate/unknown.py::read() service_mate/agent.py::MemoryStore.retrieve() missing_call()"
        self.assertEqual(check_labels(labels), [
            "Missing file service_mate/unknown.py.",
            "Missing definition service_mate/agent.py::MemoryStore.retrieve.",
            "Missing definition missing_call().",
        ])
