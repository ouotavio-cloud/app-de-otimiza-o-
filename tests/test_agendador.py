import datetime
import os
import time
import unittest

import agendador


class TestAgendadorForaDoWindows(unittest.TestCase):
    """Fora do Windows não há winreg/user32, então tudo que depende de
    ctypes.windll deve falhar de forma controlada (RuntimeError).
    """

    def test_clicar_na_posicao_fora_do_windows(self):
        if os.name == "nt":
            self.skipTest("Rodando no Windows.")
        with self.assertRaises(RuntimeError):
            agendador.clicar_na_posicao(0, 0)

    def test_posicao_atual_mouse_fora_do_windows(self):
        if os.name == "nt":
            self.skipTest("Rodando no Windows.")
        with self.assertRaises(RuntimeError):
            agendador.posicao_atual_mouse()

    def test_tempo_ocioso_fora_do_windows(self):
        if os.name == "nt":
            self.skipTest("Rodando no Windows.")
        with self.assertRaises(RuntimeError):
            agendador.tempo_ocioso_segundos()

    def test_monitor_sem_medir_ociosidade_falha_ao_iniciar(self):
        if os.name == "nt":
            self.skipTest("Rodando no Windows.")
        with self.assertRaises(RuntimeError):
            agendador.MonitorOciosidade(60, lambda: None).iniciar()


class TestMonitorOciosidade(unittest.TestCase):
    """Usa medir_ociosidade/agora injetados, então a lógica de disparo é
    testável sem depender do Windows nem de tempo real de inatividade.
    """

    INTERVALO = 0.02
    ESPERA = 0.08  # ~4 ciclos de verificação, margem contra flakiness

    def _monitor(self, ociosidade, disparos, hora_inicio=None, hora_fim=None, hora_atual=None):
        agora = (lambda: datetime.datetime(2024, 1, 1, hora_atual)) if hora_atual is not None else None
        return agendador.MonitorOciosidade(
            limite_segundos=5,
            acao=lambda: disparos.append(1),
            intervalo_verificacao=self.INTERVALO,
            hora_inicio=hora_inicio,
            hora_fim=hora_fim,
            medir_ociosidade=lambda: ociosidade["valor"],
            agora=agora,
        )

    def test_nao_dispara_abaixo_do_limite(self):
        ociosidade = {"valor": 0}
        disparos = []
        monitor = self._monitor(ociosidade, disparos).iniciar()

        time.sleep(self.ESPERA)
        monitor.parar()

        self.assertEqual(disparos, [])

    def test_dispara_uma_vez_ao_ultrapassar_o_limite(self):
        ociosidade = {"valor": 10}
        disparos = []
        monitor = self._monitor(ociosidade, disparos).iniciar()

        time.sleep(self.ESPERA)
        monitor.parar()

        self.assertEqual(disparos, [1])

    def test_dispara_de_novo_apos_atividade_e_nova_ociosidade(self):
        ociosidade = {"valor": 10}
        disparos = []
        monitor = self._monitor(ociosidade, disparos).iniciar()
        time.sleep(self.ESPERA)

        ociosidade["valor"] = 0  # usuário voltou a mexer
        time.sleep(self.ESPERA)

        ociosidade["valor"] = 10  # ficou ocioso de novo
        time.sleep(self.ESPERA)
        monitor.parar()

        self.assertEqual(disparos, [1, 1])

    def test_parar_impede_novos_disparos(self):
        ociosidade = {"valor": 10}
        disparos = []
        monitor = self._monitor(ociosidade, disparos).iniciar()
        time.sleep(self.ESPERA)
        monitor.parar()
        total_apos_parar = len(disparos)

        time.sleep(self.ESPERA)

        self.assertEqual(len(disparos), total_apos_parar)

    def test_nao_dispara_fora_da_janela_de_horario(self):
        ociosidade = {"valor": 10}
        disparos = []
        monitor = self._monitor(
            ociosidade, disparos, hora_inicio=9, hora_fim=16, hora_atual=22
        ).iniciar()

        time.sleep(self.ESPERA)
        monitor.parar()

        self.assertEqual(disparos, [])

    def test_dispara_dentro_da_janela_de_horario(self):
        ociosidade = {"valor": 10}
        disparos = []
        monitor = self._monitor(
            ociosidade, disparos, hora_inicio=9, hora_fim=16, hora_atual=10
        ).iniciar()

        time.sleep(self.ESPERA)
        monitor.parar()

        self.assertEqual(disparos, [1])


if __name__ == "__main__":
    unittest.main()
