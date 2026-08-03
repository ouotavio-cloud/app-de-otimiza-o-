import unittest

import apps


class TestApps(unittest.TestCase):
    """Fora do Windows, winreg não existe e as funções devem falhar de
    forma controlada (RuntimeError), em vez de estourar ImportError.
    """

    def test_list_installed_apps_raises_outside_windows(self):
        if apps.winreg is not None:
            self.skipTest("Rodando no Windows; winreg disponível.")

        with self.assertRaises(RuntimeError):
            apps.list_installed_apps()

    def test_uninstall_app_raises_outside_windows(self):
        if apps.winreg is not None:
            self.skipTest("Rodando no Windows; winreg disponível.")

        with self.assertRaises(RuntimeError):
            apps.uninstall_app("qualquer coisa")


if __name__ == "__main__":
    unittest.main()
