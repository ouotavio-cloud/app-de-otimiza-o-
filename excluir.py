"""excluir.py - exclusão permanente de arquivos e pastas.

No Windows, os.remove/shutil.rmtree já excluem sem passar pela Lixeira,
então não é necessário pywin32 nem nenhuma dependência extra.
"""
import os
import shutil


def delete_paths(paths):
    """Exclui cada caminho em `paths` permanentemente.

    Retorna uma lista de tuplas (path, sucesso, erro) na mesma ordem
    de entrada, para que o chamador saiba exatamente o que falhou.
    """
    results = []
    for path in paths:
        try:
            if os.path.isdir(path) and not os.path.islink(path):
                shutil.rmtree(path)
            else:
                os.remove(path)
            results.append((path, True, None))
        except OSError as exc:
            results.append((path, False, str(exc)))
    return results
