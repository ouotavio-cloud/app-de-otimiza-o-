import unittest

import otimizacao


class TestOtimizacao(unittest.TestCase):
    """Verificações são somente leitura, então basta garantir que rodam sem
    quebrar e retornam a estrutura esperada — inclusive fora do Windows,
    onde memória e itens de inicialização ficam "indisponivel".
    """

    def test_run_checks_returns_expected_titles(self):
        results = otimizacao.run_checks()

        titles = [item["title"] for item in results]
        self.assertEqual(
            titles,
            ["Espaço em disco", "Memória RAM", "Itens de inicialização", "Arquivos temporários"],
        )

    def test_every_result_has_status_and_detail(self):
        results = otimizacao.run_checks()

        valid_statuses = {"ok", "atencao", "indisponivel", "erro"}
        for item in results:
            self.assertIn(item["status"], valid_statuses)
            self.assertIsInstance(item["detail"], str)
            self.assertTrue(item["detail"])

    def test_memory_and_startup_unavailable_outside_windows(self):
        if otimizacao.winreg is not None:
            self.skipTest("Rodando no Windows; winreg disponível.")

        results = {item["title"]: item for item in otimizacao.run_checks()}
        self.assertEqual(results["Memória RAM"]["status"], "indisponivel")
        self.assertEqual(results["Itens de inicialização"]["status"], "indisponivel")


if __name__ == "__main__":
    unittest.main()
