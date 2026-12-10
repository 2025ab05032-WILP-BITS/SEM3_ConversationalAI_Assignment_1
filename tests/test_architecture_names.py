import unittest

from experiments.check_architecture_names import check_diagrams, check_labels


class ArchitectureNamesTests(unittest.TestCase):
    def test_current_diagrams_reference_real_sources(self):
        self.assertEqual(check_diagrams(), [])

    def test_reports_missing_files_and_wrong_module_symbols(self):
        labels = "service_mate/unknown.py::read() service_mate/agent.py::MemoryStore.retrieve() missing_call()"
        self.assertEqual(check_labels(labels), [
            "Missing file service_mate/unknown.py.",
            "Missing definition service_mate/agent.py::MemoryStore.retrieve.",
            "Missing definition missing_call().",
        ])
