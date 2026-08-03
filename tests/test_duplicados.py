import os
import tempfile
import unittest

import duplicados


class TestDuplicados(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.root = self.tmpdir.name

    def tearDown(self):
        self.tmpdir.cleanup()

    def _make_file(self, relative_path, content):
        path = os.path.join(self.root, relative_path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(content)
        return path

    def test_finds_files_with_identical_content(self):
        a = self._make_file("a.txt", "conteudo repetido")
        b = self._make_file(os.path.join("sub", "b.txt"), "conteudo repetido")

        groups = duplicados.find_duplicate_files(self.root)

        self.assertEqual(len(groups), 1)
        paths = {entry["path"] for entry in groups[0]}
        self.assertEqual(paths, {a, b})

    def test_ignores_files_with_different_content(self):
        self._make_file("a.txt", "conteudo A")
        self._make_file("b.txt", "conteudo B, diferente")

        groups = duplicados.find_duplicate_files(self.root)

        self.assertEqual(groups, [])

    def test_ignores_empty_files(self):
        self._make_file("a.txt", "")
        self._make_file("b.txt", "")

        groups = duplicados.find_duplicate_files(self.root)

        self.assertEqual(groups, [])

    def test_ignores_system_folders(self):
        self._make_file(os.path.join("Windows", "a.txt"), "igual")
        b = self._make_file("b.txt", "igual")
        c = self._make_file("c.txt", "igual")
        self._make_file(os.path.join("Program Files", "app", "d.txt"), "igual")

        groups = duplicados.find_duplicate_files(self.root)

        self.assertEqual(len(groups), 1)
        paths = {entry["path"] for entry in groups[0]}
        self.assertEqual(paths, {b, c})

    def test_does_not_group_unrelated_unique_sizes(self):
        self._make_file("a.txt", "x")
        self._make_file("b.txt", "yy")
        self._make_file("c.txt", "zzz")

        groups = duplicados.find_duplicate_files(self.root)

        self.assertEqual(groups, [])


if __name__ == "__main__":
    unittest.main()
