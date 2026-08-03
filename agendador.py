"""agendador.py - abre um app e clica pra selecioná-lo após inatividade.

Detecta inatividade do usuário (tempo sem mexer mouse/teclado) via
GetLastInputInfo do Windows e, ao ultrapassar o limite configurado
dentro da janela de horário permitida, dispara uma ação (abrir programa
+ clicar). A verificação roda em background (threading.Timer encadeado,
não um laço bloqueante) enquanto o monitor estiver ativo, então continua
funcionando mesmo com a janela de configuração fechada — só para quando
`.parar()` é chamado.
"""
import ctypes
import datetime
import os
import subprocess
import threading

_MOUSEEVENTF_LEFTDOWN = 0x0002
_MOUSEEVENTF_LEFTUP = 0x0004


def _require_windows():
    if os.name != "nt":
        raise RuntimeError("Recurso disponível apenas no Windows.")


def tempo_ocioso_segundos():
    """Retorna há quantos segundos o usuário não mexe mouse/teclado."""
    _require_windows()

    class LASTINPUTINFO(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]

    info = LASTINPUTINFO()
    info.cbSize = ctypes.sizeof(LASTINPUTINFO)
    ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info))
    tick_atual = ctypes.windll.kernel32.GetTickCount()
    return (tick_atual - info.dwTime) / 1000


def posicao_atual_mouse():
    """Retorna a posição atual (x, y) do cursor do mouse."""
    _require_windows()

    class POINT(ctypes.Structure):
        _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

    point = POINT()
    ctypes.windll.user32.GetCursorPos(ctypes.byref(point))
    return point.x, point.y


def clicar_na_posicao(x, y):
    """Move o cursor até (x, y) e simula um clique com o botão esquerdo."""
    _require_windows()
    ctypes.windll.user32.SetCursorPos(x, y)
    ctypes.windll.user32.mouse_event(_MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
    ctypes.windll.user32.mouse_event(_MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)


def abrir_programa(caminho):
    subprocess.Popen([caminho])


class MonitorOciosidade:
    """Verifica periodicamente (a cada `intervalo_verificacao` segundos) o
    tempo ocioso do usuário e dispara `acao` quando ele ultrapassa
    `limite_segundos` — mas só se a hora atual estiver entre
    `hora_inicio` (inclusive) e `hora_fim` (exclusive); fora dessa janela
    a ação nunca dispara, mesmo com a máquina ligada e ociosa. Se
    `hora_inicio`/`hora_fim` não forem informados, não há restrição de
    horário.

    Dispara uma única vez por período de ociosidade: só volta a poder
    disparar depois que o usuário mexer o mouse/teclado de novo e ficar
    ocioso outra vez — senão a ação repetiria a cada verificação enquanto
    a máquina seguisse parada.
    """

    def __init__(
        self,
        limite_segundos,
        acao,
        intervalo_verificacao=15,
        hora_inicio=None,
        hora_fim=None,
        medir_ociosidade=None,
        agora=None,
    ):
        self._limite = limite_segundos
        self._acao = acao
        self._intervalo = intervalo_verificacao
        self._hora_inicio = hora_inicio
        self._hora_fim = hora_fim
        self._medir_ociosidade = medir_ociosidade or tempo_ocioso_segundos
        self._agora = agora or datetime.datetime.now
        self._ja_disparou = False
        self._ativo = False
        self._timer = None

    def iniciar(self):
        self._medir_ociosidade()  # falha cedo (RuntimeError) fora do Windows
        self._ativo = True
        self._verificar()
        return self

    def _dentro_do_horario(self):
        if self._hora_inicio is None or self._hora_fim is None:
            return True
        hora_atual = self._agora().hour
        return self._hora_inicio <= hora_atual < self._hora_fim

    def _verificar(self):
        if not self._ativo:
            return

        if not self._dentro_do_horario():
            self._ja_disparou = False
        else:
            ocioso = self._medir_ociosidade()
            if ocioso >= self._limite:
                if not self._ja_disparou:
                    self._ja_disparou = True
                    self._acao()
            else:
                self._ja_disparou = False

        self._timer = threading.Timer(self._intervalo, self._verificar)
        self._timer.daemon = True
        self._timer.start()

    def parar(self):
        self._ativo = False
        if self._timer:
            self._timer.cancel()
