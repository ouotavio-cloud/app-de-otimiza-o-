import os
import tempfile
import unittest

import excluir


class TestExcluir(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_deletes_file(self):
        path = os.path.join(self.tmpdir.name, "arquivo.txt")
        with open(path, "w") as f:
            f.write("x")

        results = excluir.delete_paths([path])

        self.assertFalse(os.path.exists(path))
        self.assertEqual(results, [(path, True, None)])

    def test_deletes_directory_recursively(self):
        dir_path = os.path.join(self.tmpdir.name, "pasta")
        os.makedirs(dir_path)
        with open(os.path.join(dir_path, "arquivo.txt"), "w") as f:
            f.write("x")

        results = excluir.delete_paths([dir_path])

        self.assertFalse(os.path.exists(dir_path))
        self.assertTrue(results[0][1])

    def test_reports_failure_for_missing_path(self):
        missing = os.path.join(self.tmpdir.name, "nao_existe.txt")

        results = excluir.delete_paths([missing])

        path, ok, error = results[0]
        self.assertFalse(ok)
        self.assertIsNotNone(error)

    def test_continues_after_a_failure(self):
        good_path = os.path.join(self.tmpdir.name, "bom.txt")
        with open(good_path, "w") as f:
            f.write("x")
        missing = os.path.join(self.tmpdir.name, "nao_existe.txt")

        results = excluir.delete_paths([missing, good_path])

        self.assertFalse(results[0][1])
        self.assertTrue(results[1][1])
        self.assertFalse(os.path.exists(good_path))


if __name__ == "__main__":
    unittest.main()
