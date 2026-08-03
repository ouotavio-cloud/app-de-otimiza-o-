"""apps.py - lista e desinstala aplicativos instalados via registro do Windows."""
import subprocess

try:
    import winreg
except ImportError:
    winreg = None

_UNINSTALL_SUBKEY = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
_UNINSTALL_SUBKEY_WOW64 = r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"


def _require_windows():
    if winreg is None:
        raise RuntimeError("Esta função está disponível apenas no Windows.")


def _read_value(key, name, default=""):
    try:
        return winreg.QueryValueEx(key, name)[0]
    except FileNotFoundError:
        return default


def list_installed_apps():
    """Lê as chaves Uninstall do registro (HKLM, HKLM\\WOW6432Node, HKCU)
    e retorna uma lista de dicts com nome, editora, versão e o comando
    de desinstalação de cada aplicativo.
    """
    _require_windows()

    hives = [
        (winreg.HKEY_LOCAL_MACHINE, _UNINSTALL_SUBKEY),
        (winreg.HKEY_LOCAL_MACHINE, _UNINSTALL_SUBKEY_WOW64),
        (winreg.HKEY_CURRENT_USER, _UNINSTALL_SUBKEY),
    ]

    apps = []
    for hive, subkey_path in hives:
        try:
            root_key = winreg.OpenKey(hive, subkey_path)
        except FileNotFoundError:
            continue

        with root_key:
            count = winreg.QueryInfoKey(root_key)[0]
            for i in range(count):
                try:
                    subkey_name = winreg.EnumKey(root_key, i)
                except OSError:
                    continue

                try:
                    with winreg.OpenKey(root_key, subkey_name) as subkey:
                        name = _read_value(subkey, "DisplayName", default=None)
                        uninstall_string = _read_value(subkey, "UninstallString", default=None)
                        if not name or not uninstall_string:
                            continue

                        apps.append({
                            "name": name,
                            "publisher": _read_value(subkey, "Publisher"),
                            "version": _read_value(subkey, "DisplayVersion"),
                            "uninstall_string": uninstall_string,
                        })
                except OSError:
                    continue

    apps.sort(key=lambda app: app["name"].lower())
    return apps


def uninstall_app(uninstall_string):
    """Executa o UninstallString de um aplicativo."""
    _require_windows()
    subprocess.run(uninstall_string, shell=True, check=False)
