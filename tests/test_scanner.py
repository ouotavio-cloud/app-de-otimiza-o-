import os
import tempfile
import time
import unittest

import scanner


class TestScanner(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.root = self.tmpdir.name

    def tearDown(self):
        self.tmpdir.cleanup()

    def _make_file(self, relative_path, days_old):
        path = os.path.join(self.root, relative_path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write("conteudo")
        old_time = time.time() - days_old * 86400
        os.utime(path, (old_time, old_time))
        return path

    def test_finds_files_older_than_threshold(self):
        old_path = self._make_file("antigo.txt", days_old=100)
        self._make_file("recente.txt", days_old=1)

        result = scanner.scan_unused_files(self.root, days_threshold=90)

        paths = [item["path"] for item in result]
        self.assertEqual(paths, [old_path])

    def test_ignores_system_folders(self):
        self._make_file(os.path.join("Windows", "arquivo.txt"), days_old=200)
        self._make_file(os.path.join("Program Files", "app", "dado.bin"), days_old=200)
        visible = self._make_file("visivel.txt", days_old=200)

        result = scanner.scan_unused_files(self.root, days_threshold=90)

        paths = [item["path"] for item in result]
        self.assertEqual(paths, [visible])

    def test_results_sorted_by_days_unused_descending(self):
        self._make_file("a.txt", days_old=95)
        self._make_file("b.txt", days_old=200)

        result = scanner.scan_unused_files(self.root, days_threshold=90)

        self.assertEqual([item["days_unused"] for item in result], [200, 95])


if __name__ == "__main__":
    unittest.main()
