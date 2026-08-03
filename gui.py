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

import agendador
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
        self.monitor_ociosidade = None

        top_bar = ttk.Frame(self)
        top_bar.pack(fill="x", padx=8, pady=(8, 0))
        ttk.Button(
            top_bar, text="Otimização da máquina", command=self._open_optimization_window
        ).pack(side="right")
        ttk.Button(
            top_bar, text="Agendamento", command=self._open_scheduling_window
        ).pack(side="right", padx=(0, 6))

        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True)

        notebook.add(FilesTab(notebook), text="Arquivos não usados")
        notebook.add(DuplicatesTab(notebook), text="Arquivos duplicados")
        notebook.add(AppsTab(notebook), text="Apps instalados")

        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _open_optimization_window(self):
        OptimizationWindow(self)

    def _open_scheduling_window(self):
        SchedulingWindow(self)

    def _on_close(self):
        if self.monitor_ociosidade is not None:
            self.monitor_ociosidade.parar()
        self.destroy()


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


class SchedulingWindow(tk.Toplevel):
    """Configura o monitor de inatividade: escolhe o app, a posição do
    clique, quantos minutos sem uso disparam a ação e em que janela de
    horário isso vale. O monitor fica no App (não nesta janela), então
    continua rodando mesmo se esta janela for fechada — só para quando o
    usuário clica em "Parar monitoramento" ou fecha o App Facilitador.
    """

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("Agendamento de abertura e clique")
        self.geometry("440x380")
        self.resizable(False, False)
        self.captured_position = None

        self._build_program_section()
        self._build_click_section()
        self._build_monitor_section()
        self._refresh_status()

    def _build_program_section(self):
        frame = ttk.LabelFrame(self, text="Programa a abrir")
        frame.pack(fill="x", padx=10, pady=(10, 6))

        row = ttk.Frame(frame)
        row.pack(fill="x", padx=8, pady=8)
        self.program_path_var = tk.StringVar()
        ttk.Entry(row, textvariable=self.program_path_var, width=32).pack(side="left", padx=(0, 4))
        ttk.Button(row, text="Escolher...", command=self._choose_program).pack(side="left")

    def _choose_program(self):
        path = filedialog.askopenfilename(
            title="Escolher programa",
            filetypes=[("Executáveis", "*.exe"), ("Todos os arquivos", "*.*")],
        )
        if path:
            self.program_path_var.set(path)

    def _build_click_section(self):
        frame = ttk.LabelFrame(self, text="Clique para selecionar a janela")
        frame.pack(fill="x", padx=10, pady=6)

        row = ttk.Frame(frame)
        row.pack(fill="x", padx=8, pady=8)
        self.position_var = tk.StringVar(value="Nenhuma posição capturada")
        ttk.Label(row, textvariable=self.position_var).pack(side="left")
        ttk.Button(row, text="Capturar posição (3s)", command=self._start_capture).pack(side="right")

    def _start_capture(self):
        self.position_var.set("Posicione o mouse sobre a janela... capturando em 3")
        self.after(1000, lambda: self.position_var.set("Posicione o mouse sobre a janela... capturando em 2"))
        self.after(2000, lambda: self.position_var.set("Posicione o mouse sobre a janela... capturando em 1"))
        self.after(3000, self._capture_position)

    def _capture_position(self):
        try:
            x, y = agendador.posicao_atual_mouse()
        except RuntimeError as exc:
            self.position_var.set(str(exc))
            return
        self.captured_position = (x, y)
        self.position_var.set(f"Posição capturada: ({x}, {y})")

    def _build_monitor_section(self):
        frame = ttk.LabelFrame(self, text="Quando disparar")
        frame.pack(fill="x", padx=10, pady=6)

        idle_row = ttk.Frame(frame)
        idle_row.pack(fill="x", padx=8, pady=(8, 4))
        ttk.Label(idle_row, text="Minutos sem uso:").pack(side="left")
        self.idle_minutes_var = tk.IntVar(value=60)
        ttk.Spinbox(idle_row, from_=1, to=1440, textvariable=self.idle_minutes_var, width=6).pack(
            side="left", padx=(4, 0)
        )

        hours_row = ttk.Frame(frame)
        hours_row.pack(fill="x", padx=8, pady=(0, 8))
        ttk.Label(hours_row, text="Só entre").pack(side="left")
        self.start_hour_var = tk.IntVar(value=9)
        ttk.Spinbox(hours_row, from_=0, to=23, textvariable=self.start_hour_var, width=4).pack(
            side="left", padx=4
        )
        ttk.Label(hours_row, text="h e").pack(side="left")
        self.end_hour_var = tk.IntVar(value=16)
        ttk.Spinbox(hours_row, from_=1, to=24, textvariable=self.end_hour_var, width=4).pack(
            side="left", padx=4
        )
        ttk.Label(hours_row, text="h").pack(side="left")

        self.status_var = tk.StringVar()
        ttk.Label(self, textvariable=self.status_var, foreground="gray", wraplength=400).pack(
            anchor="w", padx=18, pady=(4, 4)
        )

        button_row = ttk.Frame(self)
        button_row.pack(fill="x", padx=10, pady=(0, 10))
        self.toggle_button = ttk.Button(
            button_row, text="Iniciar monitoramento", command=self._toggle_monitor
        )
        self.toggle_button.pack(side="right")

    def _toggle_monitor(self):
        if self.app.monitor_ociosidade is not None:
            self.app.monitor_ociosidade.parar()
            self.app.monitor_ociosidade = None
            self._refresh_status()
            return

        path = self.program_path_var.get().strip()
        if not path:
            messagebox.showwarning("App Facilitador", "Escolha um programa primeiro.")
            return
        if not self.captured_position:
            messagebox.showwarning("App Facilitador", "Capture a posição do clique primeiro.")
            return

        hora_inicio = self.start_hour_var.get()
        hora_fim = self.end_hour_var.get()
        if hora_inicio >= hora_fim:
            messagebox.showwarning("App Facilitador", "A hora inicial deve ser menor que a final.")
            return

        limite_segundos = self.idle_minutes_var.get() * 60
        x, y = self.captured_position

        def acionar():
            agendador.abrir_programa(path)
            agendador.clicar_na_posicao(x, y)

        try:
            self.app.monitor_ociosidade = agendador.MonitorOciosidade(
                limite_segundos, acionar, hora_inicio=hora_inicio, hora_fim=hora_fim
            ).iniciar()
        except RuntimeError as exc:
            messagebox.showerror("App Facilitador", str(exc))
            return

        self._refresh_status()

    def _refresh_status(self):
        if self.app.monitor_ociosidade is not None:
            self.status_var.set(
                "Monitorando — continua ativo mesmo se esta janela for fechada, "
                "só para ao clicar em \"Parar monitoramento\" ou fechar o App Facilitador."
            )
            self.toggle_button.config(text="Parar monitoramento")
        else:
            self.status_var.set("Parado.")
            self.toggle_button.config(text="Iniciar monitoramento")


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
