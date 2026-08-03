"""gui.py - interface gráfica do App Facilitador.

Operações demoradas (varredura de arquivos, leitura do registro) rodam
em thread separada; só o cálculo acontece lá dentro. O resultado volta
pra thread principal via self.after(0, callback) antes de tocar em
qualquer widget do tkinter — mexer nos widgets direto dentro da thread
de fundo quebra com "RuntimeError: main thread is not in main loop".
"""
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import apps as apps_module
import duplicados
import excluir
import otimizacao
import scanner


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("App Facilitador")
        self.geometry("720x520")

        top_bar = ttk.Frame(self)
        top_bar.pack(fill="x", padx=8, pady=(8, 0))
        ttk.Button(
            top_bar, text="Otimização da máquina", command=self._open_optimization_window
        ).pack(side="right")

        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True)

        notebook.add(FilesTab(notebook), text="Arquivos não usados")
        notebook.add(DuplicatesTab(notebook), text="Arquivos duplicados")
        notebook.add(AppsTab(notebook), text="Apps instalados")

    def _open_optimization_window(self):
        OptimizationWindow(self)


class FilesTab(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        self.found_files = []

        top = ttk.Frame(self)
        top.pack(fill="x", padx=8, pady=8)

        self.folder_var = tk.StringVar()
        ttk.Entry(top, textvariable=self.folder_var, width=45).pack(side="left", padx=(0, 4))
        ttk.Button(top, text="Escolher pasta", command=self._choose_folder).pack(side="left")

        self.days_var = tk.IntVar(value=90)
        ttk.Label(top, text="Dias sem uso:").pack(side="left", padx=(12, 4))
        ttk.Spinbox(top, from_=1, to=3650, textvariable=self.days_var, width=6).pack(side="left")

        self.scan_button = ttk.Button(top, text="Varrer", command=self._start_scan)
        self.scan_button.pack(side="left", padx=(12, 0))

        self.status_var = tk.StringVar(value="")
        ttk.Label(self, textvariable=self.status_var).pack(anchor="w", padx=8)

        self.listbox = tk.Listbox(self, selectmode="extended")
        self.listbox.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        ttk.Button(self, text="Excluir selecionados", command=self._delete_selected).pack(
            anchor="e", padx=8, pady=(0, 8)
        )

    def _choose_folder(self):
        folder = filedialog.askdirectory()
        if folder:
            self.folder_var.set(folder)

    def _start_scan(self):
        folder = self.folder_var.get().strip()
        if not folder:
            messagebox.showwarning("App Facilitador", "Escolha uma pasta primeiro.")
            return

        self.scan_button.config(state="disabled")
        self.status_var.set("Varrendo, aguarde...")
        self.listbox.delete(0, "end")
        self.found_files = []

        days = self.days_var.get()

        def worker():
            error = None
            try:
                result = scanner.scan_unused_files(folder, days)
            except OSError as exc:
                result = []
                error = str(exc)
            self.after(0, self._scan_done, result, error)

        threading.Thread(target=worker, daemon=True).start()

    def _scan_done(self, result, error):
        self.scan_button.config(state="normal")
        if error:
            messagebox.showerror("App Facilitador", f"Erro ao varrer: {error}")
            return

        self.found_files = result
        self.status_var.set(f"{len(result)} arquivo(s) encontrado(s).")
        for item in result:
            size_mb = item["size"] / (1024 * 1024)
            self.listbox.insert(
                "end", f"{item['path']}  —  {size_mb:.2f} MB  —  {item['days_unused']} dias sem uso"
            )

    def _delete_selected(self):
        selected = self.listbox.curselection()
        if not selected:
            messagebox.showinfo("App Facilitador", "Nenhum arquivo selecionado.")
            return

        paths = [self.found_files[i]["path"] for i in selected]
        confirm = messagebox.askyesno(
            "Confirmar exclusão",
            f"Excluir permanentemente {len(paths)} arquivo(s)?\nEsta ação não pode ser desfeita.",
        )
        if not confirm:
            return

        results = excluir.delete_paths(paths)
        failed_paths = {path for path, ok, _ in results if not ok}

        for index in sorted(selected, reverse=True):
            path = self.found_files[index]["path"]
            if path not in failed_paths:
                self.listbox.delete(index)
                del self.found_files[index]

        failures = [r for r in results if not r[1]]
        if failures:
            messagebox.showerror(
                "App Facilitador",
                "Falha ao excluir:\n" + "\n".join(f"{p}: {e}" for p, _, e in failures),
            )


class DuplicatesTab(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        self.items = []

        top = ttk.Frame(self)
        top.pack(fill="x", padx=8, pady=8)

        self.folder_var = tk.StringVar()
        ttk.Entry(top, textvariable=self.folder_var, width=45).pack(side="left", padx=(0, 4))
        ttk.Button(top, text="Escolher pasta", command=self._choose_folder).pack(side="left")

        self.scan_button = ttk.Button(top, text="Varrer duplicados", command=self._start_scan)
        self.scan_button.pack(side="left", padx=(12, 0))

        self.status_var = tk.StringVar(value="")
        ttk.Label(self, textvariable=self.status_var).pack(anchor="w", padx=8)

        ttk.Label(
            self,
            text='Cada grupo mantém o primeiro arquivo como "mantido"; os demais, marcados '
            'como "duplicata", já vêm pré-selecionados para exclusão.',
            wraplength=680,
            foreground="gray",
        ).pack(anchor="w", padx=8, pady=(0, 4))

        self.listbox = tk.Listbox(self, selectmode="extended")
        self.listbox.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        ttk.Button(self, text="Excluir selecionados", command=self._delete_selected).pack(
            anchor="e", padx=8, pady=(0, 8)
        )

    def _choose_folder(self):
        folder = filedialog.askdirectory()
        if folder:
            self.folder_var.set(folder)

    def _start_scan(self):
        folder = self.folder_var.get().strip()
        if not folder:
            messagebox.showwarning("App Facilitador", "Escolha uma pasta primeiro.")
            return

        self.scan_button.config(state="disabled")
        self.status_var.set("Procurando duplicados, aguarde...")
        self.listbox.delete(0, "end")
        self.items = []

        def worker():
            error = None
            try:
                groups = duplicados.find_duplicate_files(folder)
            except OSError as exc:
                groups = []
                error = str(exc)
            self.after(0, self._scan_done, groups, error)

        threading.Thread(target=worker, daemon=True).start()

    def _scan_done(self, groups, error):
        self.scan_button.config(state="normal")
        if error:
            messagebox.showerror("App Facilitador", f"Erro ao varrer: {error}")
            return

        self.items = []
        for group in groups:
            for position, entry in enumerate(group):
                self.items.append({
                    "path": entry["path"],
                    "size": entry["size"],
                    "is_keeper": position == 0,
                })

        total_duplicates = sum(1 for item in self.items if not item["is_keeper"])
        self.status_var.set(
            f"{len(groups)} grupo(s) de duplicados — {total_duplicates} arquivo(s) redundante(s)."
        )

        for index, item in enumerate(self.items):
            size_mb = item["size"] / (1024 * 1024)
            tag = "mantido" if item["is_keeper"] else "duplicata"
            self.listbox.insert("end", f"[{tag}] {item['path']}  —  {size_mb:.2f} MB")
            if not item["is_keeper"]:
                self.listbox.selection_set(index)

    def _delete_selected(self):
        selected = self.listbox.curselection()
        if not selected:
            messagebox.showinfo("App Facilitador", "Nenhum arquivo selecionado.")
            return

        paths = [self.items[i]["path"] for i in selected]
        confirm = messagebox.askyesno(
            "Confirmar exclusão",
            f"Excluir permanentemente {len(paths)} arquivo(s) duplicado(s)?\nEsta ação não pode ser desfeita.",
        )
        if not confirm:
            return

        results = excluir.delete_paths(paths)
        failed_paths = {path for path, ok, _ in results if not ok}

        for index in sorted(selected, reverse=True):
            path = self.items[index]["path"]
            if path not in failed_paths:
                self.listbox.delete(index)
                del self.items[index]

        failures = [r for r in results if not r[1]]
        if failures:
            messagebox.showerror(
                "App Facilitador",
                "Falha ao excluir:\n" + "\n".join(f"{p}: {e}" for p, _, e in failures),
            )


class AppsTab(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        self.apps_list = []

        top = ttk.Frame(self)
        top.pack(fill="x", padx=8, pady=8)

        self.refresh_button = ttk.Button(top, text="Atualizar lista", command=self._start_load)
        self.refresh_button.pack(side="left")

        self.status_var = tk.StringVar(value="")
        ttk.Label(self, textvariable=self.status_var).pack(anchor="w", padx=8)

        self.listbox = tk.Listbox(self, selectmode="extended")
        self.listbox.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        ttk.Button(self, text="Desinstalar selecionados", command=self._uninstall_selected).pack(
            anchor="e", padx=8, pady=(0, 8)
        )

        self._start_load()

    def _start_load(self):
        self.refresh_button.config(state="disabled")
        self.status_var.set("Carregando...")
        self.listbox.delete(0, "end")

        def worker():
            error = None
            try:
                result = apps_module.list_installed_apps()
            except RuntimeError as exc:
                result = []
                error = str(exc)
            self.after(0, self._load_done, result, error)

        threading.Thread(target=worker, daemon=True).start()

    def _load_done(self, result, error):
        self.refresh_button.config(state="normal")
        if error:
            self.status_var.set(error)
            return

        self.apps_list = result
        self.status_var.set(f"{len(result)} aplicativo(s) instalado(s).")
        for app in result:
            label = app["name"]
            if app.get("version"):
                label += f" ({app['version']})"
            self.listbox.insert("end", label)

    def _uninstall_selected(self):
        selected = self.listbox.curselection()
        if not selected:
            messagebox.showinfo("App Facilitador", "Nenhum aplicativo selecionado.")
            return

        names = [self.apps_list[i]["name"] for i in selected]
        confirm = messagebox.askyesno(
            "Confirmar desinstalação",
            "Desinstalar:\n" + "\n".join(names) + "\n\nEsta ação não pode ser desfeita.",
        )
        if not confirm:
            return

        for index in selected:
            app = self.apps_list[index]
            try:
                apps_module.uninstall_app(app["uninstall_string"])
            except RuntimeError as exc:
                messagebox.showerror("App Facilitador", str(exc))
                return

        self._start_load()


class OptimizationWindow(tk.Toplevel):
    _ICONS = {"ok": "✔", "atencao": "⚠", "indisponivel": "—", "erro": "✖"}

    def __init__(self, parent):
        super().__init__(parent)
        self.title("Otimização básica da máquina")
        self.geometry("480x320")
        self.resizable(False, False)

        self.status_var = tk.StringVar(value="Verificando...")
        ttk.Label(self, textvariable=self.status_var).pack(anchor="w", padx=12, pady=(12, 4))

        self.text = tk.Text(self, height=14, width=56, state="disabled", wrap="word")
        self.text.pack(fill="both", expand=True, padx=12, pady=(0, 8))

        self.check_button = ttk.Button(self, text="Verificar novamente", command=self._start_check)
        self.check_button.pack(anchor="e", padx=12, pady=(0, 12))

        self._start_check()

    def _start_check(self):
        self.check_button.config(state="disabled")
        self.status_var.set("Verificando...")

        def worker():
            results = otimizacao.run_checks()
            self.after(0, self._show_results, results)

        threading.Thread(target=worker, daemon=True).start()

    def _show_results(self, results):
        self.check_button.config(state="normal")
        self.status_var.set("Verificação concluída. Nenhuma alteração é feita automaticamente.")

        self.text.config(state="normal")
        self.text.delete("1.0", "end")
        for item in results:
            icon = self._ICONS.get(item["status"], "•")
            self.text.insert("end", f"{icon} {item['title']}\n    {item['detail']}\n\n")
        self.text.config(state="disabled")


def main():
    App().mainloop()


if __name__ == "__main__":
    main()
