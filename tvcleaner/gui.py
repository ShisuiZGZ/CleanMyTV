"""Interfaz gráfica (tkinter, incluido con Python en Windows)."""
import queue
import threading
import tkinter as tk
from datetime import datetime
from tkinter import filedialog, messagebox, ttk

from . import __version__, cleaner, debloat, theme
from .adb import Adb, AdbError, Device, download_platform_tools
from .config import Config, app_dir
from .gui_media import MediaTabsMixin
from .gui_tabs import ExtraTabsMixin
from .parsers import fmt_kb

RISK_TEXT = {
    "protected": "Protegida",
    "safe": "Segura de quitar",
    "user": "Instalada por ti",
    "caution": "Sistema (precaución)",
}
FILTERS = ["Todas", "Instaladas por ti", "Sistema", "Desactivadas", "Seguras de quitar"]


def friendly(exc):
    text = str(exc) or exc.__class__.__name__
    low = text.lower()
    if "offline" in low:
        text += "\n\nLa tele aparece sin conexión. Comprueba que está encendida y en la misma red."
    return text


class App(MediaTabsMixin, ExtraTabsMixin, tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"TV Cleaner {__version__}")
        self.geometry("1360x820")
        self.minsize(1280, 720)

        self.base = app_dir()
        self.cfg = Config(self.base / "config.json")
        self.adb = Adb(self.cfg.data["adb_path"], self.base)
        self.device = None
        self.apps = []
        self.busy = False
        self.q = queue.Queue()
        self.log_path = self.base / "tvcleaner.log"

        self._build()
        self.after(100, self._poll)
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.log(f"TV Cleaner {__version__} iniciado")
        self._refresh_adb_label()

    # ------------------------------------------------------------------ infraestructura
    def log(self, msg):
        """Seguro desde cualquier hilo."""
        stamp = datetime.now().strftime("%H:%M:%S")
        self.q.put(("log", f"[{stamp}] {msg}"))

    def _append_log(self, line):
        self.txt_log.configure(state="normal")
        self.txt_log.insert("end", line + "\n")
        self.txt_log.see("end")
        self.txt_log.configure(state="disabled")
        try:
            with open(self.log_path, "a", encoding="utf-8") as fh:
                fh.write(line + "\n")
        except OSError:
            pass

    def run_bg(self, work, done=None, msg="Trabajando…"):
        if self.busy:
            messagebox.showinfo("Ocupado", "Espera a que termine la operación actual.")
            return
        self.busy = True
        self.status.set(msg)
        self.progress.start(12)

        def target():
            try:
                res, exc = work(), None
            except Exception as e:  # noqa: BLE001 - se muestra al usuario
                res, exc = None, e
            self.q.put(("done", done, res, exc))

        threading.Thread(target=target, daemon=True).start()

    def _poll(self):
        while True:
            try:
                item = self.q.get_nowait()
            except queue.Empty:
                break
            if item[0] == "log":
                self._append_log(item[1])
                continue
            if item[0] == "status":
                self.status.set(item[1])
                continue
            _, done, res, exc = item
            self.busy = False
            self.progress.stop()
            self.status.set(self._conn_text())
            self._update_conn_chip()
            if done:
                done(res, exc)
            elif exc:
                self.fail(exc)
        self.after(100, self._poll)

    def fail(self, exc):
        self.log(f"ERROR: {exc}")
        messagebox.showerror("Error", friendly(exc))

    def _conn_text(self):
        if self.device:
            return f"Conectado a {self.device.serial}"
        return "Sin conexión"

    def _update_conn_chip(self):
        if self.device:
            self.lbl_conn.configure(text=f"●  Conectado · {self.device.serial}", fg=theme.GOOD)
        else:
            self.lbl_conn.configure(text="●  Sin conexión", fg=theme.BAD)

    def _need_device(self):
        if not self.device:
            messagebox.showinfo("Sin conexión", "Primero conecta con la tele en la pestaña Conexión.")
            self.nb.select(self.tab_conn)
            return False
        return True

    def _make_tree(self, parent, cols, widths, height=12):
        frame = ttk.Frame(parent)
        tree = ttk.Treeview(
            frame, columns=[c[0] for c in cols], show="headings", selectmode="extended", height=height
        )
        for (cid, title), width in zip(cols, widths):
            tree.heading(cid, text=title)
            tree.column(cid, width=width, anchor="w")
        sb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        return frame, tree

    def on_close(self):
        if getattr(self, "msg_server", None):
            self.msg_server.stop()
        self.destroy()

    # ------------------------------------------------------------------ construcción
    def _build(self):
        theme.apply_theme(self)

        head = ttk.Frame(self, padding=(18, 12, 18, 4))
        head.pack(fill="x")
        ttk.Label(head, text="TV Cleaner", style="Header.TLabel").pack(side="left")
        ttk.Label(head, text=f"v{__version__}", style="Muted.TLabel").pack(side="left", padx=(8, 0), pady=(8, 0))
        self.lbl_conn = tk.Label(head, text="●  Sin conexión", bg=theme.BG, fg=theme.BAD, font=("Segoe UI", 10, "bold"))
        self.lbl_conn.pack(side="right")

        bar = ttk.Frame(self, padding=(14, 6))
        bar.pack(side="bottom", fill="x")
        self.status = tk.StringVar(value="Sin conexión")
        ttk.Label(bar, textvariable=self.status, style="Muted.TLabel").pack(side="left")
        self.progress = ttk.Progressbar(bar, mode="indeterminate", length=140)
        self.progress.pack(side="right")

        self.nb = theme.SideNotebook(self)
        self.nb.pack(fill="both", expand=True, padx=(8, 8), pady=(0, 0))
        self.nb.section("Tu tele")
        self._tab_conn()
        self._tab_clean()
        self._tab_bloat()
        self._build_extra_tabs()
        self._build_media_tabs()
        self.nb.section("Programa")
        self._tab_log()

    # --- Conexión
    def _tab_conn(self):
        tab = self.tab_conn = ttk.Frame(self.nb, padding=14)
        self.nb.add(tab, text="Conexión")

        self.v_host = tk.StringVar(value=self.cfg.data["host"])
        self.v_port = tk.StringVar(value=str(self.cfg.data["port"]))
        self.v_adb = tk.StringVar(value=self.cfg.data["adb_path"])

        form = ttk.LabelFrame(tab, text="Tu tele", padding=10)
        form.pack(fill="x")
        ttk.Label(form, text="IP de la tele:").grid(row=0, column=0, sticky="w", pady=3)
        ttk.Entry(form, textvariable=self.v_host, width=22).grid(row=0, column=1, sticky="w", padx=6)
        ttk.Label(form, text="Puerto:").grid(row=0, column=2, sticky="w", padx=(14, 0))
        ttk.Entry(form, textvariable=self.v_port, width=8).grid(row=0, column=3, sticky="w", padx=6)
        ttk.Label(
            form,
            text="La IP está en la tele: Ajustes → Red → tu Wi-Fi (o en Opciones de desarrollador).",
            foreground=theme.MUTED,
        ).grid(row=1, column=0, columnspan=4, sticky="w", pady=(2, 0))

        btns = ttk.Frame(tab)
        btns.pack(fill="x", pady=10)
        ttk.Button(btns, text="Conectar", command=self.on_connect).pack(side="left")
        ttk.Button(btns, text="Desconectar", command=self.on_disconnect).pack(side="left", padx=6)
        ttk.Button(btns, text="Emparejar (código)…", command=self.on_pair).pack(side="left")
        ttk.Button(btns, text="Buscar tele en la red", command=self.on_scan).pack(side="left", padx=6)

        adbf = ttk.LabelFrame(tab, text="ADB", padding=10)
        adbf.pack(fill="x", pady=(6, 0))
        ttk.Entry(adbf, textvariable=self.v_adb, width=60).grid(row=0, column=0, sticky="we")
        ttk.Button(adbf, text="Buscar…", command=self.on_browse_adb).grid(row=0, column=1, padx=6)
        ttk.Button(adbf, text="Descargar ADB", command=self.on_download_adb).grid(row=0, column=2)
        self.lbl_adb = ttk.Label(adbf, text="", foreground=theme.MUTED)
        self.lbl_adb.grid(row=1, column=0, columnspan=3, sticky="w", pady=(4, 0))
        adbf.columnconfigure(0, weight=1)

        self.info_var = tk.StringVar(value="Sin conexión todavía.")
        info = ttk.LabelFrame(tab, text="Estado de la tele", padding=10)
        info.pack(fill="x", pady=(12, 0))
        ttk.Label(info, textvariable=self.info_var, justify="left").pack(anchor="w")

        help_txt = (
            "Primera vez: la tele mostrará un aviso 'Permitir depuración'. Acéptalo y marca 'Permitir siempre'.\n"
            "Si tu tele solo ofrece 'Depuración inalámbrica' con código, usa 'Emparejar (código)…' antes de conectar."
        )
        ttk.Label(tab, text=help_txt, foreground=theme.MUTED, justify="left").pack(anchor="w", pady=(12, 0))

    def _refresh_adb_label(self):
        path = self.adb.find()
        self.lbl_adb.configure(text=f"adb encontrado: {path}" if path else "adb NO encontrado todavía.")

    def _save_conn(self):
        self.cfg.data["host"] = self.v_host.get().strip()
        try:
            self.cfg.data["port"] = int(self.v_port.get())
        except ValueError:
            pass
        self.cfg.data["adb_path"] = self.v_adb.get().strip()
        self.adb.configured = self.cfg.data["adb_path"]
        self.cfg.save()
        self._refresh_adb_label()

    def on_browse_adb(self):
        path = filedialog.askopenfilename(title="Selecciona adb.exe", filetypes=[("adb", "adb*"), ("Todos", "*.*")])
        if path:
            self.v_adb.set(path)
            self._save_conn()

    def on_download_adb(self):
        if not messagebox.askyesno(
            "Descargar ADB",
            "Se descargará 'platform-tools' oficial de Google (dl.google.com, ~7 MB) "
            "en la carpeta del programa. ¿Continuar?",
        ):
            return

        def work():
            return download_platform_tools(
                self.base, progress=lambda p: self.q.put(("status", f"Descargando ADB… {p}%"))
            )

        def done(res, exc):
            if exc:
                return self.fail(exc)
            self.v_adb.set(res)
            self._save_conn()
            self.log(f"ADB descargado en {res}")

        self.run_bg(work, done, "Descargando ADB…")

    def on_connect(self):
        self._save_conn()
        host, port = self.cfg.data["host"], self.cfg.data["port"]

        def work():
            serial = self.adb.connect(host, port)
            dev = Device(self.adb, serial)
            return dev, dev.info(), cleaner.snapshot(dev)

        def done(res, exc):
            if exc:
                self.device = None
                self.info_var.set("Sin conexión.")
                return self.fail(exc)
            self.device, info, snap = res
            self.status.set(self._conn_text())
            self.info_var.set(
                f"{info['fabricante']} {info['modelo']}  ·  Android {info['android']} (API {info['sdk']})\n"
                f"RAM disponible: {fmt_kb(snap['mem_avail_kb'])} de {fmt_kb(snap['mem_total_kb'])}\n"
                f"Almacenamiento libre: {fmt_kb(snap['data_avail_kb'])} de {fmt_kb(snap['data_total_kb'])}"
            )
            self.log(f"Conectado a {self.device.serial} ({info['modelo']})")
            self.refresh_apps()
            self.lc_refresh_status()

        self.run_bg(work, done, "Conectando…")

    def on_disconnect(self):
        if not self.device:
            return
        serial = self.device.serial
        self.device = None
        self.apps = []
        self.render_bloat()
        self.render_clean_apps()
        self.info_var.set("Sin conexión.")
        self.status.set(self._conn_text())

        def work():
            return self.adb.disconnect(serial)

        self.run_bg(work, lambda r, e: self.log(f"Desconectado de {serial}"), "Desconectando…")

    def on_pair(self):
        dlg = tk.Toplevel(self)
        dlg.title("Emparejar con código")
        dlg.transient(self)
        dlg.grab_set()
        frm = ttk.Frame(dlg, padding=14)
        frm.pack()
        ttk.Label(
            frm,
            text="En la tele: Opciones de desarrollador → Depuración inalámbrica →\n"
            "Emparejar dispositivo con código. Escribe la IP, el puerto y el código que aparecen.",
            justify="left",
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))
        v_ip = tk.StringVar(value=self.v_host.get())
        v_port = tk.StringVar()
        v_code = tk.StringVar()
        for i, (label, var) in enumerate([("IP:", v_ip), ("Puerto de emparejamiento:", v_port), ("Código (6 dígitos):", v_code)], 1):
            ttk.Label(frm, text=label).grid(row=i, column=0, sticky="w", pady=3)
            ttk.Entry(frm, textvariable=var, width=20).grid(row=i, column=1, padx=6)

        def go():
            ip, port, code = v_ip.get(), v_port.get(), v_code.get()
            dlg.destroy()

            def done(res, exc):
                if exc:
                    return self.fail(exc)
                self.log("Emparejado correctamente. Ahora pulsa Conectar (usa el puerto de 'Depuración inalámbrica').")
                messagebox.showinfo("Emparejado", "Emparejado. Ahora introduce el puerto principal de Depuración inalámbrica y pulsa Conectar.")

            self.run_bg(lambda: self.adb.pair(ip, port, code), done, "Emparejando…")

        ttk.Button(frm, text="Emparejar", command=go).grid(row=4, column=1, sticky="e", pady=(10, 0))

    # --- Limpieza
    def _tab_clean(self):
        tab = self.tab_clean = ttk.Frame(self.nb, padding=14)
        self.nb.add(tab, text="Limpieza")
        opts = self.cfg.data["clean"]
        self.v_trim = tk.BooleanVar(value=opts["trim_caches"])
        self.v_kill = tk.BooleanVar(value=opts["kill_background"])

        box = ttk.LabelFrame(tab, text="Qué limpiar", padding=10)
        box.pack(fill="x")
        ttk.Checkbutton(box, text="Borrar la caché de todas las apps", variable=self.v_trim, command=self._save_clean_opts).pack(anchor="w")
        ttk.Checkbutton(box, text="Cerrar procesos en segundo plano", variable=self.v_kill, command=self._save_clean_opts).pack(anchor="w")

        lf = ttk.LabelFrame(tab, text="Apps que se cierran siempre en cada limpieza (solo apps instaladas por ti)", padding=10)
        lf.pack(fill="both", expand=True, pady=10)
        frame, self.tree_clean = self._make_tree(
            lf, [("app", "App"), ("package", "Paquete"), ("close", "Cerrar al limpiar")], [260, 380, 130], height=8
        )
        frame.pack(fill="both", expand=True)
        row = ttk.Frame(lf)
        row.pack(fill="x", pady=(6, 0))
        ttk.Button(row, text="Actualizar apps", command=self.refresh_apps).pack(side="left")
        ttk.Button(row, text="Marcar / desmarcar selección", command=self.toggle_force_stop).pack(side="left", padx=6)

        act = ttk.Frame(tab)
        act.pack(fill="x")
        ttk.Button(act, text="Limpiar ahora", command=self.on_clean).pack(side="left")
        self.clean_result = tk.StringVar(value="")
        ttk.Label(act, textvariable=self.clean_result, justify="left").pack(side="left", padx=14)

    def _save_clean_opts(self):
        self.cfg.data["clean"]["trim_caches"] = self.v_trim.get()
        self.cfg.data["clean"]["kill_background"] = self.v_kill.get()
        self.cfg.save()

    def render_clean_apps(self):
        t = self.tree_clean
        t.delete(*t.get_children())
        marked = set(self.cfg.data["clean"]["force_stop"])
        for a in self.apps:
            if a.system and a.package not in marked:
                continue
            t.insert("", "end", iid=a.package, values=(a.label, a.package, "Sí" if a.package in marked else ""))

    def toggle_force_stop(self):
        sel = self.tree_clean.selection()
        if not sel:
            return
        marked = self.cfg.data["clean"]["force_stop"]
        for pkg in sel:
            if pkg in marked:
                marked.remove(pkg)
            else:
                marked.append(pkg)
        self.cfg.save()
        self.render_clean_apps()

    def on_clean(self):
        if not self._need_device():
            return
        self._save_clean_opts()
        opts = dict(self.cfg.data["clean"])
        if not (opts["trim_caches"] or opts["kill_background"] or opts["force_stop"]):
            messagebox.showinfo("Nada que hacer", "Marca al menos una opción de limpieza.")
            return
        extra = self.cfg.data["extra_protected"]
        self.clean_result.set("")

        def work():
            return cleaner.run_clean(self.device, opts, extra, log=self.log)

        def done(res, exc):
            if exc:
                return self.fail(exc)
            text = cleaner.summarize(res)
            self.clean_result.set(text)
            self.log("Resultado:\n" + text)
            self.cfg.add_history({"type": "clean", "summary": text})

        self.run_bg(work, done, "Limpiando…")

    # --- Bloatware
    def _tab_bloat(self):
        tab = self.tab_bloat = ttk.Frame(self.nb, padding=14)
        self.nb.add(tab, text="Bloatware")

        top = ttk.Frame(tab)
        top.pack(fill="x")
        self.v_filter = tk.StringVar(value=FILTERS[0])
        self.v_search = tk.StringVar()
        self.v_adv = tk.BooleanVar(value=False)
        ttk.Label(top, text="Mostrar:").pack(side="left")
        cb = ttk.Combobox(top, textvariable=self.v_filter, values=FILTERS, state="readonly", width=18)
        cb.pack(side="left", padx=6)
        cb.bind("<<ComboboxSelected>>", self.render_bloat)
        ttk.Label(top, text="Buscar:").pack(side="left", padx=(10, 0))
        ent = ttk.Entry(top, textvariable=self.v_search, width=24)
        ent.pack(side="left", padx=6)
        ent.bind("<KeyRelease>", self.render_bloat)
        ttk.Checkbutton(top, text="Modo avanzado (apps del sistema)", variable=self.v_adv, command=self.render_bloat).pack(side="left", padx=10)

        frame, self.tree_bloat = self._make_tree(
            tab,
            [("app", "App"), ("package", "Paquete"), ("tipo", "Tipo"), ("estado", "Estado")],
            [250, 330, 150, 90],
            height=16,
        )
        frame.pack(fill="both", expand=True, pady=8)
        self.tree_bloat.tag_configure("off", foreground="#888")

        row = ttk.Frame(tab)
        row.pack(fill="x")
        ttk.Button(row, text="Actualizar lista", command=self.refresh_apps).pack(side="left")
        ttk.Button(row, text="Desactivar seleccionadas", command=self.on_disable).pack(side="left", padx=6)
        ttk.Button(row, text="Reactivar seleccionadas", command=self.on_enable).pack(side="left")
        ttk.Button(row, text="Restaurar todo lo que desactivé", command=self.on_restore_all).pack(side="left", padx=6)
        self.lbl_count = ttk.Label(row, text="", foreground=theme.MUTED)
        self.lbl_count.pack(side="right")

    def render_bloat(self, *_):
        t = self.tree_bloat
        t.delete(*t.get_children())
        q = self.v_search.get().strip().lower()
        flt = self.v_filter.get()
        adv = self.v_adv.get()
        shown = 0
        for a in self.apps:
            if a.risk in ("protected", "caution") and not adv and not a.disabled:
                continue
            if flt == "Instaladas por ti" and a.system:
                continue
            if flt == "Sistema" and not a.system:
                continue
            if flt == "Desactivadas" and not a.disabled:
                continue
            if flt == "Seguras de quitar" and a.risk != "safe":
                continue
            if q and q not in a.label.lower() and q not in a.package.lower():
                continue
            t.insert(
                "",
                "end",
                iid=a.package,
                values=(a.label, a.package, RISK_TEXT[a.risk], "Desactivada" if a.disabled else "Activa"),
                tags=("off",) if a.disabled else (),
            )
            shown += 1
        self.lbl_count.configure(text=f"{shown} apps mostradas")

    def refresh_apps(self):
        if not self._need_device():
            return
        extra_p, extra_s = self.cfg.data["extra_protected"], self.cfg.data["extra_safe"]

        def work():
            return debloat.list_apps(self.device, extra_p, extra_s)

        def done(res, exc):
            if exc:
                return self.fail(exc)
            self.apps = res
            self.render_bloat()
            self.render_clean_apps()
            self.log(f"{len(res)} apps leídas de la tele")

        self.run_bg(work, done, "Leyendo apps…")

    def _selected_apps(self):
        by_pkg = {a.package: a for a in self.apps}
        return [by_pkg[p] for p in self.tree_bloat.selection() if p in by_pkg]

    def on_disable(self):
        if not self._need_device():
            return
        sel = self._selected_apps()
        blocked = [a for a in sel if a.risk == "protected"]
        sel = [a for a in sel if a.risk != "protected" and not a.disabled]
        if blocked:
            messagebox.showwarning("Protegidas", "Estas apps están protegidas y se omiten:\n" + "\n".join(a.package for a in blocked))
        if not sel:
            return
        risky = [a for a in sel if a.risk == "caution"]
        text = f"Se desactivarán {len(sel)} app(s):\n\n" + "\n".join(f"• {a.label}" for a in sel[:15])
        if len(sel) > 15:
            text += f"\n… y {len(sel) - 15} más"
        text += "\n\nPuedes reactivarlas desde esta pestaña en cualquier momento."
        if risky:
            text += (
                f"\n\nATENCIÓN: {len(risky)} son apps del SISTEMA sin catalogar. Desactivar una esencial "
                "puede dejar la tele sin imagen, sin sonido o sin arrancar bien."
            )
            if not messagebox.askyesno("Apps del sistema", text + "\n\n¿Seguro que quieres continuar?", icon="warning", default="no"):
                return
        elif not messagebox.askyesno("Desactivar apps", text + "\n\n¿Continuar?"):
            return
        self._bulk(sel, debloat.disable, "Desactivando…")

    def on_enable(self):
        if not self._need_device():
            return
        sel = [a for a in self._selected_apps() if a.disabled]
        if not sel:
            messagebox.showinfo("Reactivar", "Selecciona apps desactivadas.")
            return
        self._bulk(sel, debloat.enable, "Reactivando…")

    def _bulk(self, apps, fn, msg):
        def work():
            results = []
            for a in apps:
                ok, out = fn(self.device, a.package, self.cfg)
                self.log(f"{'OK' if ok else 'ERROR'} {a.package}: {out}")
                results.append(ok)
            return results

        def done(res, exc):
            if exc:
                return self.fail(exc)
            bad = res.count(False)
            if bad:
                messagebox.showwarning("Resultado", f"{bad} de {len(res)} operaciones fallaron. Mira la pestaña Registro.")
            self.refresh_apps_after_bulk()

        self.run_bg(work, done, msg)

    def refresh_apps_after_bulk(self):
        # run_bg libera 'busy' antes de llamar a done(), así que podemos encadenar.
        self.refresh_apps()

    def on_restore_all(self):
        if not self._need_device():
            return
        n = len(self.cfg.data["disabled_by_tool"])
        if not n:
            messagebox.showinfo("Restaurar", "El programa no tiene nada desactivado.")
            return
        if not messagebox.askyesno("Restaurar", f"Se reactivarán las {n} apps que desactivó este programa. ¿Continuar?"):
            return

        def work():
            return debloat.restore_all(self.device, self.cfg, log=self.log)

        def done(res, exc):
            if exc:
                return self.fail(exc)
            ok, bad = res
            messagebox.showinfo("Restaurar", f"Reactivadas: {ok}. Con error: {bad}.")
            self.refresh_apps()

        self.run_bg(work, done, "Restaurando…")

    # --- Registro
    def _tab_log(self):
        tab = self.tab_log = ttk.Frame(self.nb, padding=10)
        self.nb.add(tab, text="Registro")
        self.txt_log = tk.Text(tab, state="disabled", wrap="word", height=20)
        sb = ttk.Scrollbar(tab, orient="vertical", command=self.txt_log.yview)
        self.txt_log.configure(yscrollcommand=sb.set)
        self.txt_log.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")


def main():
    App().mainloop()
