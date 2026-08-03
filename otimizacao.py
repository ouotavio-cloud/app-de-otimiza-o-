"""otimizacao.py - verificações básicas de otimização da máquina.

Somente leitura: nenhuma verificação aqui apaga ou altera nada, apenas
reporta números pra ajudar o usuário a decidir o que otimizar.
"""
import ctypes
import os
import shutil
import tempfile

try:
    import winreg
except ImportError:
    winreg = None

_STARTUP_SUBKEY = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run"

_DISK_FREE_WARN_PERCENT = 10
_STARTUP_ITEMS_WARN = 10
_TEMP_SIZE_WARN_MB = 500
_MEMORY_LOAD_WARN_PERCENT = 85


def _check_disk_space():
    drive = os.environ.get("SystemDrive", "C:") + os.sep
    try:
        usage = shutil.disk_usage(drive)
    except OSError as exc:
        return {"title": "Espaço em disco", "status": "erro", "detail": str(exc)}

    free_percent = usage.free / usage.total * 100
    free_gb = usage.free / (1024 ** 3)
    total_gb = usage.total / (1024 ** 3)
    detail = f"{free_gb:.1f} GB livres de {total_gb:.1f} GB ({free_percent:.0f}%) em {drive}"
    status = "atencao" if free_percent < _DISK_FREE_WARN_PERCENT else "ok"
    return {"title": "Espaço em disco", "status": status, "detail": detail}


def _check_memory():
    if os.name != "nt":
        return {"title": "Memória RAM", "status": "indisponivel", "detail": "Disponível apenas no Windows."}

    class MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_ulong),
            ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong),
            ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong),
            ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong),
            ("ullAvailVirtual", ctypes.c_ulonglong),
            ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]

    stat = MEMORYSTATUSEX()
    stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))

    total_gb = stat.ullTotalPhys / (1024 ** 3)
    avail_gb = stat.ullAvailPhys / (1024 ** 3)
    detail = f"{avail_gb:.1f} GB livres de {total_gb:.1f} GB ({stat.dwMemoryLoad}% em uso)"
    status = "atencao" if stat.dwMemoryLoad >= _MEMORY_LOAD_WARN_PERCENT else "ok"
    return {"title": "Memória RAM", "status": status, "detail": detail}


def _check_startup_items():
    if winreg is None:
        return {"title": "Itens de inicialização", "status": "indisponivel", "detail": "Disponível apenas no Windows."}

    count = 0
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(hive, _STARTUP_SUBKEY) as key:
                count += winreg.QueryInfoKey(key)[1]
        except OSError:
            continue

    detail = f"{count} programa(s) abrindo junto com o Windows"
    status = "atencao" if count >= _STARTUP_ITEMS_WARN else "ok"
    return {"title": "Itens de inicialização", "status": status, "detail": detail}


def _check_temp_files():
    temp_dir = tempfile.gettempdir()
    total_size = 0
    file_count = 0
    for dirpath, _dirnames, filenames in os.walk(temp_dir):
        for filename in filenames:
            filepath = os.path.join(dirpath, filename)
            try:
                total_size += os.path.getsize(filepath)
            except OSError:
                continue
            file_count += 1

    total_mb = total_size / (1024 * 1024)
    detail = f"{file_count} arquivo(s), {total_mb:.1f} MB em {temp_dir}"
    status = "atencao" if total_mb >= _TEMP_SIZE_WARN_MB else "ok"
    return {"title": "Arquivos temporários", "status": status, "detail": detail}


def run_checks():
    """Executa as verificações básicas e retorna uma lista de resultados.

    Cada resultado é um dict com title, status ("ok", "atencao",
    "indisponivel" ou "erro") e detail. Somente leitura: não apaga nem
    altera nada na máquina.
    """
    return [
        _check_disk_space(),
        _check_memory(),
        _check_startup_items(),
        _check_temp_files(),
    ]
