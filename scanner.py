"""scanner.py - varre uma pasta em busca de arquivos não acessados há X dias."""
import os
import time

IGNORED_DIR_NAMES = {
    "windows",
    "program files",
    "program files (x86)",
    "programdata",
    "appdata",
    "$recycle.bin",
}


def _is_ignored(dir_name):
    return dir_name.lower() in IGNORED_DIR_NAMES


def scan_unused_files(root_dir, days_threshold):
    """Retorna arquivos cuja última atividade (max(atime, mtime)) é mais
    antiga que days_threshold dias. atime sozinho não é confiável no NTFS,
    por isso o máximo entre os dois é usado como heurística de uso real.
    """
    now = time.time()
    threshold_seconds = days_threshold * 86400
    results = []

    for dirpath, dirnames, filenames in os.walk(root_dir, topdown=True):
        dirnames[:] = [d for d in dirnames if not _is_ignored(d)]

        for filename in filenames:
            filepath = os.path.join(dirpath, filename)
            try:
                stat = os.stat(filepath)
            except OSError:
                continue

            last_activity = max(stat.st_atime, stat.st_mtime)
            age_seconds = now - last_activity
            if age_seconds >= threshold_seconds:
                results.append({
                    "path": filepath,
                    "size": stat.st_size,
                    "days_unused": int(age_seconds // 86400),
                })

    results.sort(key=lambda f: f["days_unused"], reverse=True)
    return results
