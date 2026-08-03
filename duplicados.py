"""duplicados.py - localiza arquivos duplicados por hash dentro de uma pasta."""
import hashlib
import os

from scanner import IGNORED_DIR_NAMES


def _is_ignored(dir_name):
    return dir_name.lower() in IGNORED_DIR_NAMES


def _hash_file(path, chunk_size=65536):
    hasher = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(chunk_size), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def find_duplicate_files(root_dir):
    """Retorna grupos de arquivos duplicados (mesmo conteúdo) dentro de root_dir.

    Cada grupo é uma lista de dicts {path, size} com o mesmo hash. Arquivos
    cujo tamanho é único na árvore nunca chegam a ser lidos/hasheados, o que
    evita hashear a pasta inteira à toa. Arquivos vazios (0 bytes) são
    ignorados, já que costumam gerar falsos positivos sem valor prático.
    """
    by_size = {}
    for dirpath, dirnames, filenames in os.walk(root_dir, topdown=True):
        dirnames[:] = [d for d in dirnames if not _is_ignored(d)]

        for filename in filenames:
            filepath = os.path.join(dirpath, filename)
            try:
                size = os.path.getsize(filepath)
            except OSError:
                continue
            if size == 0:
                continue
            by_size.setdefault(size, []).append(filepath)

    groups = []
    for size, paths in by_size.items():
        if len(paths) < 2:
            continue

        by_hash = {}
        for path in paths:
            try:
                file_hash = _hash_file(path)
            except OSError:
                continue
            by_hash.setdefault(file_hash, []).append(path)

        for dup_paths in by_hash.values():
            if len(dup_paths) < 2:
                continue
            groups.append([{"path": p, "size": size} for p in dup_paths])

    groups.sort(key=lambda group: group[0]["size"], reverse=True)
    return groups
