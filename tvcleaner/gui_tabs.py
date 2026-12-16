"""Pestañas añadidas: Extras, Mensajes, Herramientas y Launcher (se mezclan en la clase App)."""
import os
import random
import re
import socket
import sys
import threading
import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox, simpledialog, ttk

from . import apkinstall, backup, debloat, discovery, extras, launcher, launcher_config, notify, theme
from .adb import AdbError
from .messenger import MessageServer


def _hex_to_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _lerp3(colors, t):
    """Color en la posición t (0..1) de un degradado de 3 colores."""
    rgb = [_hex_to_rgb(c) for c in colors]
    if t < 0.5:
        a, b, u = rgb[0], rgb[1], t * 2
    else:
        a, b, u = rgb[1], rgb[2], (t - 0.5) * 2
    return "#%02x%02x%02x" % tuple(int(a[i] + (b[i] - a[i]) * u) for i in range(3))


SW, SH, SGAP = 80, 50, 8  # tamaño de las muestras de tema
SHAPE_LABELS = {"rounded": "Redondeadas", "square": "Cuadradas", "pill": "Píldora"}
SHAPE_IDS = {v: k for k, v in SHAPE_LABELS.items()}


class ExtraTabsMixin:
    # ------------------------------------------------------------------ utilidades
    def _build_extra_tabs(self):
        self.msg_server = None
        self.lc_apps = []
        self._tab_extras()
        self.nb.section("Comunicar")
        self._tab_messages()
        self._tab_tools()
        self.nb.section("Launcher")
        self._tab_launcher()

    def fire(self, fn):
        """Acción rápida en segundo plano que no bloquea la interfaz (mando, etc.)."""

        def target():
            try:
                fn()
            except Exception as exc:  # noqa: BLE001
                self.log(f"ERROR: {exc}")

        threading.Thread(target=target, daemon=True).start()

    # ------------------------------------------------------------------ buscar tele
    def on_scan(self):
        def work():
            found = []
            try:
                for kind, host, port in self.adb.mdns_services():
                    if kind == "connect":
                        found.append((host, port, "Depuración inalámbrica"))
            except AdbError:
                pass  # sin adb todavía: seguimos con el escaneo de puertos
            known = {h for h, _p, _d in found}
            for host in discovery.scan_network(5555):
                if host not in known:
                    found.append((host, 5555, "Puerto 5555 abierto"))
            return found

        def done(res, exc):
            if exc:
                return self.fail(exc)
            if not res:
                messagebox.showinfo(
                    "Buscar tele",
                    "No he encontrado ninguna tele con la depuración activada.\n\n"
                    "Comprueba que está encendida, en la misma red y con la depuración de red/inalámbrica activada.",
                )
                return
            if len(res) == 1:
                self._use_found(*res[0][:2])
                return
            self._pick_found(res)

        self.run_bg(work, done, "Buscando teles en la red…")

    def _use_found(self, host, port):
        self.v_host.set(host)
        self.v_port.set(str(port))
        self._save_conn()
        self.log(f"Tele encontrada: {host}:{port}")

    def _pick_found(self, items):
        dlg = tk.Toplevel(self)
        dlg.title("Teles encontradas")
        dlg.transient(self)
        dlg.grab_set()
        frm = ttk.Frame(dlg, padding=12)
        frm.pack()
        ttk.Label(frm, text="Elige tu tele:").pack(anchor="w")
        lb = tk.Listbox(frm, width=48, height=min(10, len(items)), exportselection=False)
        for host, port, how in items:
            lb.insert("end", f"{host}:{port}   ({how})")
        lb.selection_set(0)
        lb.pack(pady=8)

        def use():
            sel = lb.curselection()
            if sel:
                self._use_found(*items[sel[0]][:2])
            dlg.destroy()

        ttk.Button(frm, text="Usar esta", command=use).pack(anchor="e")

    # ------------------------------------------------------------------ Extras
    def _tab_extras(self):
        tab = self.tab_extras = ttk.Frame(self.nb, padding=14)
        self.nb.add(tab, text="Extras")

        remote = ttk.LabelFrame(tab, text="Mando en pantalla", padding=10)
        remote.pack(side="left", fill="y", anchor="n")
        layout = [
            ["", "Arriba", ""],
            ["Izquierda", "OK", "Derecha"],
            ["", "Abajo", ""],
            ["Atrás", "Inicio", "Menú"],
            ["Vol -", "Silencio", "Vol +"],
            ["", "Play/Pausa", ""],
        ]
        for r, row in enumerate(layout):
            for c, name in enumerate(row):
                if name:
                    ttk.Button(remote, text=name, width=10, command=lambda n=name: self._press(n)).grid(
                        row=r, column=c, padx=3, pady=3
                    )

        right = ttk.Frame(tab)
        right.pack(side="left", fill="both", expand=True, padx=(16, 0), anchor="n")

        dns = ttk.LabelFrame(right, text="DNS privado (bloquear anuncios en toda la tele)", padding=10)
        dns.pack(fill="x")
        self.v_dns_preset = tk.StringVar(value=list(extras.DNS_PRESETS)[0])
        self.v_dns_host = tk.StringVar(value=list(extras.DNS_PRESETS.values())[0])
        cb = ttk.Combobox(dns, textvariable=self.v_dns_preset, values=list(extras.DNS_PRESETS), state="readonly", width=28)
        cb.grid(row=0, column=0, sticky="w")
        cb.bind("<<ComboboxSelected>>", lambda e: self.v_dns_host.set(extras.DNS_PRESETS[self.v_dns_preset.get()]))
        ttk.Entry(dns, textvariable=self.v_dns_host, width=30).grid(row=0, column=1, padx=8)
        btns = ttk.Frame(dns)
        btns.grid(row=1, column=0, columnspan=2, sticky="w", pady=(8, 0))
        ttk.Button(btns, text="Aplicar", command=self.on_dns_apply).pack(side="left")
        ttk.Button(btns, text="Volver a automático", command=self.on_dns_reset).pack(side="left", padx=6)
        ttk.Button(btns, text="Ver estado", command=self.on_dns_status).pack(side="left")
        self.lbl_dns = ttk.Label(dns, text="", foreground=theme.MUTED)
        self.lbl_dns.grid(row=2, column=0, columnspan=2, sticky="w", pady=(6, 0))

        anim = ttk.LabelFrame(right, text="Velocidad de animaciones", padding=10)
        anim.pack(fill="x", pady=10)
        self.v_anim = tk.StringVar(value=list(extras.ANIMATION_SCALES)[1])
        ttk.Combobox(anim, textvariable=self.v_anim, values=list(extras.ANIMATION_SCALES), state="readonly", width=22).pack(side="left")
        ttk.Button(anim, text="Aplicar", command=self.on_anim_apply).pack(side="left", padx=8)
        ttk.Label(anim, text="Menos animaciones = tele más ágil.", foreground=theme.MUTED).pack(side="left")

        sysf = ttk.LabelFrame(right, text="Sistema", padding=10)
        sysf.pack(fill="x")
        ttk.Button(sysf, text="Reiniciar la tele", command=self.on_reboot).pack(side="left")

    def _press(self, name):
        if not self.device:
            self.log("Conecta primero con la tele para usar el mando.")
            return
        key = extras.KEYS[name]
        self.fire(lambda: extras.send_key(self.device, key))

    def on_dns_apply(self):
        if not self._need_device():
            return
        host = self.v_dns_host.get()

        def done(res, exc):
            if exc:
                return self.fail(exc)
            self.lbl_dns.configure(text=f"DNS privado activo: {res[1]}")
            self.log(f"DNS privado aplicado: {res[1]}")

        self.run_bg(lambda: extras.set_private_dns(self.device, host), done, "Aplicando DNS…")

    def on_dns_reset(self):
        if not self._need_device():
            return

        def done(res, exc):
            if exc:
                return self.fail(exc)
            self.lbl_dns.configure(text="DNS privado: automático")
            self.log("DNS privado restaurado a automático")

        self.run_bg(lambda: extras.reset_private_dns(self.device), done, "Restaurando DNS…")

    def on_dns_status(self):
        if not self._need_device():
            return

        def done(res, exc):
            if exc:
                return self.fail(exc)
            mode, host = res
            self.lbl_dns.configure(text=f"Modo: {mode}" + (f" · Servidor: {host}" if host else ""))

        self.run_bg(lambda: extras.get_private_dns(self.device), done, "Leyendo DNS…")

    def on_anim_apply(self):
        if not self._need_device():
            return
        value = extras.ANIMATION_SCALES[self.v_anim.get()]

        def done(res, exc):
            if exc:
                return self.fail(exc)
            self.log(f"Animaciones: {self.v_anim.get()}")

        self.run_bg(lambda: extras.set_animation_scale(self.device, value), done, "Aplicando…")

    def on_reboot(self):
        if not self._need_device():
            return
        if not messagebox.askyesno("Reiniciar", "¿Reiniciar la tele ahora? Se perderá la conexión."):
            return

        def done(res, exc):
            self.device = None
            self.status.set(self._conn_text())
            self.log("Tele reiniciándose; vuelve a conectar en un minuto.")

        self.run_bg(lambda: extras.reboot(self.device), done, "Reiniciando…")

    # ------------------------------------------------------------------ Mensajes
    def _tab_messages(self):
        tab = self.tab_msgs = ttk.Frame(self.nb, padding=14)
        self.nb.add(tab, text="Mensajes")

        send = ttk.LabelFrame(tab, text="Enviar un mensaje a la tele ahora", padding=10)
        send.pack(fill="x")
        self.v_msg_title = tk.StringVar(value="Mensaje")
        self.v_msg_secs = tk.StringVar(value="8")
        ttk.Label(send, text="Título:").grid(row=0, column=0, sticky="w")
        ttk.Entry(send, textvariable=self.v_msg_title, width=30).grid(row=0, column=1, sticky="w", padx=6)
        ttk.Label(send, text="Segundos:").grid(row=0, column=2, padx=(14, 0))
        ttk.Spinbox(send, from_=3, to=30, textvariable=self.v_msg_secs, width=5).grid(row=0, column=3, padx=6)
        self.txt_msg = tk.Text(send, height=3, width=60, wrap="word")
        self.txt_msg.grid(row=1, column=0, columnspan=4, sticky="we", pady=6)
        ttk.Button(send, text="Enviar mensaje", command=self.on_send_message).grid(row=2, column=0, sticky="w")

        web = ttk.LabelFrame(tab, text="Página web para mandar mensajes desde el móvil (misma red Wi-Fi)", padding=10)
        web.pack(fill="x", pady=12)
        msgcfg = self.cfg.data["messages"]
        self.v_web_port = tk.StringVar(value=str(msgcfg["port"]))
        self.v_web_pin = tk.StringVar(value=msgcfg["pin"])
        ttk.Label(web, text="Puerto:").grid(row=0, column=0, sticky="w")
        ttk.Entry(web, textvariable=self.v_web_port, width=8).grid(row=0, column=1, sticky="w", padx=6)
        ttk.Label(web, text="PIN:").grid(row=0, column=2, padx=(14, 0))
        ttk.Entry(web, textvariable=self.v_web_pin, width=10).grid(row=0, column=3, padx=6)
        ttk.Button(web, text="Nuevo PIN", command=lambda: self.v_web_pin.set(f"{random.randint(0, 9999):04d}")).grid(row=0, column=4)
        self.btn_web = ttk.Button(web, text="Iniciar página", command=self.on_toggle_web)
        self.btn_web.grid(row=1, column=0, columnspan=2, sticky="w", pady=(10, 0))
        self.v_web_url = tk.StringVar(value="")
        ttk.Entry(web, textvariable=self.v_web_url, width=40, state="readonly").grid(row=1, column=2, columnspan=2, pady=(10, 0), padx=6, sticky="w")
        ttk.Button(web, text="Copiar enlace", command=self._copy_web_url).grid(row=1, column=4, pady=(10, 0))
        ttk.Label(
            web,
            text="Abre el enlace en el móvil (misma Wi-Fi), escribe el PIN y el mensaje. Quien tenga el enlace y el PIN puede mandar mensajes a tu tele.\n"
            "La primera vez, el Firewall de Windows pedirá permiso: acepta solo para 'Redes privadas'.\n"
            "El programa y la conexión con la tele deben estar abiertos mientras uses la página.",
            foreground=theme.MUTED,
            justify="left",
        ).grid(row=2, column=0, columnspan=5, sticky="w", pady=(10, 0))

        tvweb = ttk.LabelFrame(tab, text="Página de mensajes dentro de la tele (funciona sin el programa abierto)", padding=10)
        tvweb.pack(fill="x")
        self.v_tvweb_status = tk.StringVar(value="")
        self.btn_tvweb = ttk.Button(tvweb, text="Activar en la tele", command=self.on_toggle_tvweb)
        self.btn_tvweb.grid(row=0, column=0, sticky="w")
        ttk.Entry(tvweb, textvariable=self.v_tvweb_status, width=44, state="readonly").grid(row=0, column=1, padx=8, sticky="w")
        ttk.Label(
            tvweb,
            text="Usa el puerto y el PIN de arriba. La tele guarda la página y responde sola: puedes cerrar este programa y apagar el PC.\n"
            "Necesita que el launcher esté instalado y con internet permitido (Inicio → «Reparar internet del launcher»).",
            foreground=theme.MUTED,
            justify="left",
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(8, 0))
        self._refresh_tvweb()

    def _refresh_tvweb(self):
        ms = self.lc["messages"]
        if ms["enabled"]:
            self.btn_tvweb.configure(text="Desactivar en la tele")
            self.v_tvweb_status.set(f"Activa en la tele, puerto {ms['port']} (PIN {ms['pin']})")
        else:
            self.btn_tvweb.configure(text="Activar en la tele")
            self.v_tvweb_status.set("Desactivada")

    def on_toggle_tvweb(self):
        if not self._need_device():
            return
        ms = self.lc["messages"]
        if ms["enabled"]:
            ms["enabled"] = False
        else:
            try:
                port = int(self.v_web_port.get())
                if not 1024 <= port <= 65535:
                    raise ValueError
            except ValueError:
                return messagebox.showerror("Puerto", "Usa un puerto entre 1024 y 65535.")
            pin = self.v_web_pin.get().strip()
            if not re.fullmatch(r"\d{4,8}", pin):
                pin = f"{random.randint(0, 9999):04d}"
                self.v_web_pin.set(pin)
            ms.update({"enabled": True, "pin": pin, "port": port})
        self.cfg.data["messages"] = {"port": ms["port"], "pin": ms["pin"] or self.v_web_pin.get()}
        config = launcher_config.validate_config(self.lc)
        self.cfg.data["launcher"] = config
        self.cfg.save()
        enabled = ms["enabled"]

        def work():
            launcher.prepare_permissions(self.device)
            launcher.push_config(self.device, config)

        def done(res, exc):
            if exc:
                return self.fail(exc)
            self._refresh_tvweb()
            if enabled:
                host = str(self.device.serial).split(":")[0]
                url = f"http://{host}:{ms['port']}"
                self.v_web_url.set(url)
                self.log(f"Página de mensajes en la tele: {url}")
                messagebox.showinfo("Activada", f"Abre en el móvil:\n{url}\n\nPIN: {ms['pin']}\n\nProbaré que responde en unos segundos; si no, mira «Reparar internet del launcher».")
            else:
                self.log("Página de mensajes de la tele desactivada")

        self.run_bg(work, done, "Configurando la tele…")

    def on_send_message(self):
        if not self._need_device():
            return
        title = self.v_msg_title.get()
        text = self.txt_msg.get("1.0", "end").strip()
        try:
            secs = int(self.v_msg_secs.get())
        except ValueError:
            secs = 8

        def done(res, exc):
            if exc:
                return self.fail(exc)
            self.log(f"Mensaje enviado ({res})")
            self.txt_msg.delete("1.0", "end")

        self.run_bg(lambda: notify.send_message(self.device, title, text, secs), done, "Enviando mensaje…")

    def _server_send(self, title, text, seconds, sender=""):
        dev = self.device
        if not dev:
            return False, "La tele no está conectada al programa."
        how = notify.send_message(dev, title, text, seconds, sender)
        self.log(f"Mensaje desde la web ({how}): {text[:60]}")
        return True, "Enviado a la tele ✓"

    def on_toggle_web(self):
        if self.msg_server and self.msg_server.running:
            self.msg_server.stop()
            self.msg_server = None
            self.btn_web.configure(text="Iniciar página")
            self.v_web_url.set("")
            self.log("Página de mensajes detenida")
            return
        try:
            port = int(self.v_web_port.get())
            if not 1024 <= port <= 65535:
                raise ValueError
        except ValueError:
            messagebox.showerror("Puerto", "Usa un puerto entre 1024 y 65535.")
            return
        pin = self.v_web_pin.get().strip()
        if not re.fullmatch(r"\d{4,8}", pin):
            pin = f"{random.randint(0, 9999):04d}"
            self.v_web_pin.set(pin)
        self.cfg.data["messages"] = {"port": port, "pin": pin}
        self.cfg.save()
        srv = MessageServer(self._server_send, pin=pin, port=port, on_log=self.log)
        try:
            srv.start()
        except OSError as exc:
            messagebox.showerror("No se pudo iniciar", f"El puerto {port} no está disponible: {exc}")
            return
        self.msg_server = srv
        url = f"http://{discovery.local_ip()}:{srv.port}"
        self.v_web_url.set(url)
        self.btn_web.configure(text="Detener página")
        self.log(f"Página de mensajes en marcha: {url}")

    def _copy_web_url(self):
        url = self.v_web_url.get()
        if url:
            self.clipboard_clear()
            self.clipboard_append(url)

    # ------------------------------------------------------------------ Herramientas
    def _tab_tools(self):
        tab = self.tab_tools = ttk.Frame(self.nb, padding=14)
        self.nb.add(tab, text="Herramientas")

        apk = ttk.LabelFrame(tab, text="Instalar una app (APK)", padding=10)
        apk.pack(fill="x")
        self.v_apk = tk.StringVar()
        ttk.Entry(apk, textvariable=self.v_apk, width=62).grid(row=0, column=0, sticky="we")
        ttk.Button(apk, text="Elegir…", command=self.on_pick_apk).grid(row=0, column=1, padx=6)
        ttk.Button(apk, text="Instalar", command=self.on_install_apk).grid(row=0, column=2)
        ttk.Label(
            apk,
            text="Instala solo APK de fuentes de confianza (por ejemplo, la web oficial del desarrollador).",
            foreground=theme.MUTED,
        ).grid(row=1, column=0, columnspan=3, sticky="w", pady=(6, 0))
        apk.columnconfigure(0, weight=1)

        bk = ttk.LabelFrame(tab, text="Copias de seguridad", padding=10)
        bk.pack(fill="x", pady=12)
        ttk.Button(bk, text="Guardar copia ahora", command=self.on_backup).pack(side="left")
        ttk.Button(bk, text="Restaurar desde archivo…", command=self.on_restore_backup).pack(side="left", padx=6)
        ttk.Button(bk, text="Abrir carpeta de copias", command=self.on_open_backups).pack(side="left")
        ttk.Label(
            tab,
            text="Una copia guarda qué apps tienes desactivadas y todos tus ajustes (limpieza, listas protegidas y launcher).",
            foreground=theme.MUTED,
        ).pack(anchor="w")

    def on_pick_apk(self):
        path = filedialog.askopenfilename(title="Elige un APK", filetypes=[("APK", "*.apk"), ("Todos", "*.*")])
        if path:
            self.v_apk.set(path)

    def on_install_apk(self):
        if not self._need_device():
            return
        path = self.v_apk.get().strip().strip('"')
        try:
            p, size = apkinstall.check_apk(path)
        except AdbError as exc:
            return self.fail(exc)
        if not messagebox.askyesno(
            "Instalar APK", f"Se instalará en la tele:\n\n{p.name} ({size / 1048576:.1f} MB)\n\n¿Continuar?"
        ):
            return

        def done(res, exc):
            if exc:
                return self.fail(exc)
            ok, out, hint = res
            self.log(f"Instalar {p.name}: {out}")
            if ok:
                messagebox.showinfo("Instalado", f"{p.name} instalado correctamente.")
            else:
                messagebox.showerror("No se pudo instalar", (hint + "\n\n" if hint else "") + out)

        self.run_bg(lambda: apkinstall.install_apk(self.device, p), done, "Instalando APK…")

    def on_backup(self):
        if not self._need_device():
            return

        def work():
            data = backup.export_backup(self.device, self.cfg)
            return backup.save_backup(data, self.base / "copias"), len(data["disabled_packages"])

        def done(res, exc):
            if exc:
                return self.fail(exc)
            self.log(f"Copia guardada: {res[0]} ({res[1]} apps desactivadas)")
            messagebox.showinfo("Copia guardada", f"Guardada en:\n{res[0]}")

        self.run_bg(work, done, "Guardando copia…")

    def on_restore_backup(self):
        if not self._need_device():
            return
        path = filedialog.askopenfilename(
            title="Elige una copia", initialdir=str(self.base / "copias"), filetypes=[("Copia", "*.json")]
        )
        if not path:
            return
        try:
            data = backup.load_backup(path)
        except AdbError as exc:
            return self.fail(exc)
        if not messagebox.askyesno(
            "Restaurar copia",
            f"Copia del {data.get('created', '?')} con {len(data['disabled_packages'])} apps desactivadas.\n\n"
            "Se dejará la tele con esas apps desactivadas (solo se reactivan las que desactivó este programa) y "
            "se restaurarán tus ajustes. ¿Continuar?",
        ):
            return

        def done(res, exc):
            if exc:
                return self.fail(exc)
            d, e, s, f = res
            self.log(f"Copia restaurada: {d} desactivadas, {e} reactivadas, {s} omitidas, {f} con error")
            messagebox.showinfo("Restaurado", f"Desactivadas: {d}\nReactivadas: {e}\nOmitidas: {s}\nCon error: {f}")
            self._reload_launcher_ui()
            self.refresh_apps()

        self.run_bg(lambda: backup.restore_backup(self.device, self.cfg, data, log=self.log), done, "Restaurando…")

    def on_open_backups(self):
        folder = self.base / "copias"
        folder.mkdir(exist_ok=True)
        if sys.platform == "win32":
            os.startfile(str(folder))  # noqa: S606 - carpeta propia
        else:
            messagebox.showinfo("Copias", str(folder))

    # ------------------------------------------------------------------ Launcher
    @property
    def lc(self):
        return self.cfg.data["launcher"]

    def _tab_launcher(self):
        tab = self.tab_launcher = ttk.Frame(self.nb, padding=10)
        self.nb.add(tab, text="Launcher")
        left = ttk.Frame(tab)
        left.pack(side="left", fill="y", anchor="n")
        right = ttk.Frame(tab)
        right.pack(side="left", fill="both", expand=True, padx=(12, 0))

        # --- estado
        st = ttk.LabelFrame(left, text="TV Cleaner Home en tu tele", padding=8)
        st.pack(fill="x")
        self.lbl_lc_state = ttk.Label(st, text="Conecta con la tele para ver el estado.", justify="left", wraplength=380)
        self.lbl_lc_state.pack(anchor="w")
        row1 = ttk.Frame(st)
        row1.pack(fill="x", pady=(6, 0))
        ttk.Button(row1, text="Instalar launcher…", command=self.on_lc_install).pack(side="left")
        ttk.Button(row1, text="Usar como inicio", command=self.on_lc_set_home).pack(side="left", padx=4)
        row2 = ttk.Frame(st)
        row2.pack(fill="x", pady=(6, 0))
        ttk.Button(row2, text="Volver al original", command=self.on_lc_restore_home).pack(side="left")
        ttk.Button(row2, text="Abrir (probar)", command=self.on_lc_open).pack(side="left", padx=4)
        ttk.Button(row2, text="Actualizar", command=self.lc_refresh_status).pack(side="left")

        # --- apariencia
        ap = ttk.LabelFrame(left, text="Apariencia", padding=8)
        ap.pack(fill="x", pady=8)
        self.cv_themes = tk.Canvas(ap, width=4 * (SW + SGAP) + SGAP, height=2 * (SH + 30 + SGAP) + SGAP, highlightthickness=0)
        self.cv_themes.pack()
        self.cv_themes.bind("<Button-1>", self._on_theme_click)
        form = ttk.Frame(ap)
        form.pack(fill="x", pady=(8, 0))
        lc = self.lc
        self.v_lc_accent = tk.StringVar(value=lc["accent"])
        self.v_lc_shape = tk.StringVar(value=SHAPE_LABELS[lc["tile_shape"]])
        self.v_lc_clock = tk.BooleanVar(value=lc["show_clock"])
        self.v_lc_24h = tk.BooleanVar(value=lc["clock_24h"])
        self.v_lc_date = tk.BooleanVar(value=lc["show_date"])
        self.v_lc_idle = tk.StringVar(value=str(lc["idle_minutes"]))
        self.v_lc_greet = tk.StringVar(value=lc["greeting"])
        ttk.Label(form, text="Color de acento:").grid(row=0, column=0, sticky="w")
        ttk.Entry(form, textvariable=self.v_lc_accent, width=10).grid(row=0, column=1, sticky="w", padx=6)
        ttk.Button(form, text="Elegir…", command=self._pick_accent).grid(row=0, column=2, sticky="w")
        ttk.Label(form, text="Vacío = el color del tema.", foreground=theme.MUTED).grid(row=5, column=0, columnspan=4, sticky="w", pady=(4, 0))
        ttk.Label(form, text="Forma de las apps:").grid(row=1, column=0, sticky="w", pady=4)
        cb = ttk.Combobox(form, textvariable=self.v_lc_shape, values=list(SHAPE_LABELS.values()), state="readonly", width=12)
        cb.grid(row=1, column=1, sticky="w", padx=6)
        ttk.Label(form, text="Saludo:").grid(row=2, column=0, sticky="w")
        ttk.Entry(form, textvariable=self.v_lc_greet, width=24).grid(row=2, column=1, columnspan=3, sticky="w", padx=6)
        ttk.Checkbutton(form, text="Mostrar reloj", variable=self.v_lc_clock).grid(row=3, column=0, sticky="w", pady=(6, 0))
        ttk.Checkbutton(form, text="24 horas", variable=self.v_lc_24h).grid(row=3, column=1, sticky="w", pady=(6, 0))
        ttk.Checkbutton(form, text="Mostrar fecha", variable=self.v_lc_date).grid(row=3, column=2, columnspan=2, sticky="w", pady=(6, 0))
        ttk.Label(form, text="Modo reposo (min, 0 = no):").grid(row=4, column=0, columnspan=2, sticky="w", pady=(4, 0))
        ttk.Spinbox(form, from_=0, to=120, textvariable=self.v_lc_idle, width=5).grid(row=4, column=2, sticky="w", pady=(4, 0))
        for var in (self.v_lc_accent, self.v_lc_shape, self.v_lc_clock, self.v_lc_24h, self.v_lc_date, self.v_lc_idle, self.v_lc_greet):
            var.trace_add("write", self._lc_vars_changed)
        self._draw_themes()

        # --- filas
        rf = ttk.LabelFrame(right, text="Filas y orden de las apps", padding=8)
        rf.pack(fill="both", expand=True)
        cols = ttk.Frame(rf)
        cols.pack(fill="both", expand=True)

        c1 = ttk.Frame(cols)
        c1.pack(side="left", fill="y")
        ttk.Label(c1, text="Filas").pack(anchor="w")
        self.lb_rows = tk.Listbox(c1, width=18, height=12, exportselection=False)
        self.lb_rows.pack()
        self.lb_rows.bind("<<ListboxSelect>>", lambda e: self._render_row_apps())
        b1 = ttk.Frame(c1)
        b1.pack(fill="x", pady=4)
        ttk.Button(b1, text="Nueva", width=7, command=self.on_row_new).pack(side="left")
        ttk.Button(b1, text="Renombrar", width=9, command=self.on_row_rename).pack(side="left", padx=2)
        b1b = ttk.Frame(c1)
        b1b.pack(fill="x")
        ttk.Button(b1b, text="Borrar", width=7, command=self.on_row_delete).pack(side="left")
        ttk.Button(b1b, text="▲", width=3, command=lambda: self._move_row(-1)).pack(side="left", padx=2)
        ttk.Button(b1b, text="▼", width=3, command=lambda: self._move_row(1)).pack(side="left")

        c2 = ttk.Frame(cols)
        c2.pack(side="left", fill="y", padx=6)
        self.lbl_row_apps = ttk.Label(c2, text="Apps de la fila")
        self.lbl_row_apps.pack(anchor="w")
        self.lb_row_apps = tk.Listbox(c2, width=13, height=12, exportselection=False, selectmode="extended")
        self.lb_row_apps.pack()
        b2 = ttk.Frame(c2)
        b2.pack(fill="x", pady=4)
        ttk.Button(b2, text="Quitar", width=7, command=self.on_row_app_remove).pack(side="left")
        ttk.Button(b2, text="▲", width=3, command=lambda: self._move_row_app(-1)).pack(side="left", padx=2)
        ttk.Button(b2, text="▼", width=3, command=lambda: self._move_row_app(1)).pack(side="left")

        c3 = ttk.Frame(cols)
        c3.pack(side="left", fill="both", expand=True)
        ttk.Label(c3, text="Apps de la tele").pack(anchor="w")
        frame, self.tree_lc_apps = self._make_tree(c3, [("app", "App"), ("state", "")], [125, 60], height=11)
        frame.pack(fill="both", expand=True)
        b3 = ttk.Frame(c3)
        b3.pack(fill="x", pady=4)
        ttk.Button(b3, text="← Añadir", command=self.on_row_app_add).pack(side="left")
        ttk.Button(b3, text="Ocultar", command=self.on_toggle_hidden).pack(side="left", padx=4)
        ttk.Label(
            rf,
            text="La fila 'Todas las apps' muestra todo lo que no hayas ocultado. 'Ocultar' quita una app de esa fila.",
            foreground=theme.MUTED,
            wraplength=560,
            justify="left",
        ).pack(anchor="w", pady=(6, 0))

        act = ttk.Frame(right)
        act.pack(fill="x", pady=(8, 0))
        ttk.Button(act, text="Enviar a la tele", command=self.on_lc_push).pack(side="left")
        ttk.Button(act, text="Restablecer diseño", command=self.on_lc_reset).pack(side="left", padx=6)
        ttk.Button(act, text="Cargar apps de la tele", command=self.lc_load_apps).pack(side="left")
        self._render_rows()

    def _reload_launcher_ui(self):
        """Vuelve a pintar el editor desde la configuración (tras restaurar una copia)."""
        lc = self.lc
        self._lc_loading = True
        for var, val in (
            (self.v_lc_accent, lc["accent"]),
            (self.v_lc_shape, SHAPE_LABELS[lc["tile_shape"]]),
            (self.v_lc_clock, lc["show_clock"]),
            (self.v_lc_24h, lc["clock_24h"]),
            (self.v_lc_date, lc["show_date"]),
            (self.v_lc_idle, str(lc["idle_minutes"])),
            (self.v_lc_greet, lc["greeting"]),
        ):
            var.set(val)
        self._lc_loading = False
        self._draw_themes()
        self._render_rows()
        if hasattr(self, "_reload_home_ui"):
            self._reload_home_ui()

    # --- apariencia
    def _draw_themes(self):
        c = self.cv_themes
        c.delete("all")
        sel = self.lc["theme"]
        w, h, gap = SW, SH, SGAP
        for i, t in enumerate(launcher_config.THEMES):
            col, row = i % 4, i // 4
            x, y = 4 + col * (w + gap), 4 + row * (h + 30 + gap)
            for k in range(h):
                c.create_line(x, y + k, x + w, y + k, fill=_lerp3(t["colors"], k / (h - 1)))
            c.create_rectangle(x + 8, y + h - 14, x + 28, y + h - 6, fill=t["accent"], outline="")
            outline = "#ffffff" if t["id"] == sel else "#555555"
            c.create_rectangle(x, y, x + w, y + h, outline=outline, width=3 if t["id"] == sel else 1)
            c.create_text(x + w / 2, y + h + 12, text=t["name"], fill=theme.FG, font=("Segoe UI", 9, "bold" if t["id"] == sel else "normal"))

    def _on_theme_click(self, event):
        w, h, gap = SW, SH, SGAP
        col = (event.x - 4) // (w + gap)
        row = (event.y - 4) // (h + 30 + gap)
        idx = row * 4 + col
        if 0 <= col < 4 and 0 <= row < 2 and 0 <= idx < len(launcher_config.THEMES):
            self.lc["theme"] = launcher_config.THEMES[idx]["id"]
            self.cfg.save()
            self._draw_themes()

    def _pick_accent(self):
        _rgb, hex_color = colorchooser.askcolor(title="Color de acento")
        if hex_color:
            self.v_lc_accent.set(hex_color.upper())

    def _lc_vars_changed(self, *_):
        if getattr(self, "_lc_loading", False):
            return
        lc = self.lc
        accent = self.v_lc_accent.get().strip()
        if accent == "" or re.fullmatch(r"#[0-9A-Fa-f]{6}", accent):
            lc["accent"] = accent.upper()
        lc["tile_shape"] = SHAPE_IDS.get(self.v_lc_shape.get(), lc["tile_shape"])
        lc["show_clock"] = self.v_lc_clock.get()
        lc["clock_24h"] = self.v_lc_24h.get()
        lc["show_date"] = self.v_lc_date.get()
        try:
            lc["idle_minutes"] = max(0, min(120, int(self.v_lc_idle.get())))
        except ValueError:
            pass
        lc["greeting"] = self.v_lc_greet.get().strip()[:40]
        self.cfg.save()

    # --- filas
    def _rows(self):
        return self.lc["rows"]

    def _sel_row_index(self):
        sel = self.lb_rows.curselection()
        return sel[0] if sel else None

    def _render_rows(self, select=None):
        self.lb_rows.delete(0, "end")
        for r in self._rows():
            suffix = "(todas)" if r["type"] == "all" else f"({len(r['apps'])})"
            self.lb_rows.insert("end", f"{r['title']} {suffix}")
        if self._rows():
            idx = 0 if select is None else max(0, min(select, len(self._rows()) - 1))
            self.lb_rows.selection_set(idx)
        self._render_row_apps()

    def _label_for(self, pkg):
        for a in self.lc_apps:
            if a["package"] == pkg:
                return a["label"]
        return debloat.label_for(pkg)

    def _render_row_apps(self):
        self.lb_row_apps.delete(0, "end")
        idx = self._sel_row_index()
        if idx is None:
            self.lbl_row_apps.configure(text="Apps de la fila")
            return
        row = self._rows()[idx]
        self.lbl_row_apps.configure(text=f"Apps de «{row['title']}»")
        if row["type"] == "all":
            self.lb_row_apps.insert("end", "(muestra todas las apps)")
            return
        for pkg in row["apps"]:
            self.lb_row_apps.insert("end", self._label_for(pkg))

    def _save_rows(self, select=None):
        self.cfg.save()
        self._render_rows(select)

    def on_row_new(self):
        title = simpledialog.askstring("Nueva fila", "Nombre de la fila:", parent=self)
        if not title or not title.strip():
            return
        existing = {r["id"] for r in self._rows()}
        n = 1
        while f"fila{n}" in existing:
            n += 1
        if len(self._rows()) >= launcher_config.MAX_ROWS:
            return messagebox.showinfo("Filas", f"Máximo {launcher_config.MAX_ROWS} filas.")
        self._rows().append({"id": f"fila{n}", "title": title.strip()[:40], "type": "apps", "apps": []})
        self._save_rows(len(self._rows()) - 1)

    def on_row_rename(self):
        idx = self._sel_row_index()
        if idx is None:
            return
        row = self._rows()[idx]
        title = simpledialog.askstring("Renombrar", "Nuevo nombre:", initialvalue=row["title"], parent=self)
        if title and title.strip():
            row["title"] = title.strip()[:40]
            self._save_rows(idx)

    def on_row_delete(self):
        idx = self._sel_row_index()
        if idx is None:
            return
        if messagebox.askyesno("Borrar fila", f"¿Borrar la fila «{self._rows()[idx]['title']}»?"):
            del self._rows()[idx]
            self._save_rows(idx)

    def _move_row(self, delta):
        idx = self._sel_row_index()
        rows = self._rows()
        if idx is None or not 0 <= idx + delta < len(rows):
            return
        rows[idx], rows[idx + delta] = rows[idx + delta], rows[idx]
        self._save_rows(idx + delta)

    def _sel_row_app_indexes(self):
        return list(self.lb_row_apps.curselection())

    def on_row_app_remove(self):
        idx = self._sel_row_index()
        if idx is None or self._rows()[idx]["type"] == "all":
            return
        apps = self._rows()[idx]["apps"]
        for i in sorted(self._sel_row_app_indexes(), reverse=True):
            if i < len(apps):
                del apps[i]
        self._save_rows(idx)

    def _move_row_app(self, delta):
        idx = self._sel_row_index()
        sel = self._sel_row_app_indexes()
        if idx is None or len(sel) != 1 or self._rows()[idx]["type"] == "all":
            return
        apps, i = self._rows()[idx]["apps"], sel[0]
        if not 0 <= i + delta < len(apps):
            return
        apps[i], apps[i + delta] = apps[i + delta], apps[i]
        self.cfg.save()
        self._render_row_apps()
        self.lb_row_apps.selection_set(i + delta)

    def on_row_app_add(self):
        idx = self._sel_row_index()
        if idx is None:
            return
        row = self._rows()[idx]
        if row["type"] == "all":
            return messagebox.showinfo("Fila", "Esta fila muestra todas las apps automáticamente.")
        for pkg in self.tree_lc_apps.selection():
            if pkg not in row["apps"] and len(row["apps"]) < launcher_config.MAX_APPS_PER_ROW:
                row["apps"].append(pkg)
        self._save_rows(idx)

    def on_toggle_hidden(self):
        hidden = self.lc["hidden"]
        for pkg in self.tree_lc_apps.selection():
            if pkg in hidden:
                hidden.remove(pkg)
            else:
                hidden.append(pkg)
        self.cfg.save()
        self._render_lc_apps()

    def _render_lc_apps(self):
        t = self.tree_lc_apps
        t.delete(*t.get_children())
        hidden = set(self.lc["hidden"])
        for a in sorted(self.lc_apps, key=lambda x: x["label"].lower()):
            t.insert("", "end", iid=a["package"], values=(a["label"], "oculta" if a["package"] in hidden else ""))
        self._render_row_apps()


    def lc_load_apps(self):
        if not self._need_device():
            return
        extra_p, extra_s = self.cfg.data["extra_protected"], self.cfg.data["extra_safe"]

        def work():
            if launcher.is_installed(self.device):
                apps = launcher.fetch_apps(self.device)
                if apps:
                    return apps
            listed = debloat.list_apps(self.device, extra_p, extra_s)
            return [
                {"package": a.package, "label": a.label}
                for a in listed
                if a.risk in ("user", "safe") and not a.disabled
            ]

        def done(res, exc):
            if exc:
                return self.fail(exc)
            self.lc_apps = res
            self._render_lc_apps()
            self.log(f"{len(res)} apps disponibles para el launcher")

        self.run_bg(work, done, "Leyendo apps…")

    # --- estado, instalación y acciones
    def lc_refresh_status(self):
        if not self.device:
            self.lbl_lc_state.configure(text="Conecta con la tele para ver el estado.")
            return

        def work():
            return launcher.is_installed(self.device), launcher.get_home_holder(self.device)

        def done(res, exc):
            if exc:
                return self.fail(exc)
            installed, holder = res
            if holder == launcher.LAUNCHER_PACKAGE:
                home = "TV Cleaner Home (activo)"
            else:
                home = holder or "desconocida"
            self.lbl_lc_state.configure(
                text=f"Launcher: {'instalado' if installed else 'NO instalado'}\nPantalla de inicio actual: {home}"
            )

        self.run_bg(work, done, "Leyendo estado…")

    def on_lc_install(self):
        if not self._need_device():
            return
        default = self.base / launcher.APK_NAME
        path = str(default) if default.is_file() else filedialog.askopenfilename(
            title="Elige tvcleaner-home.apk", filetypes=[("APK", "*.apk")]
        )
        if not path:
            return
        if not messagebox.askyesno("Instalar launcher", f"Se instalará en la tele:\n{path}\n\n¿Continuar?"):
            return

        def done(res, exc):
            if exc:
                return self.fail(exc)
            ok, out, hint = res
            self.log(f"Instalar launcher: {out}")
            if ok:
                messagebox.showinfo("Instalado", "Launcher instalado. Ahora puedes enviarle tu diseño y usarlo como inicio.")
                self.lc_refresh_status()
                self.lc_load_apps()
            else:
                messagebox.showerror("No se pudo instalar", (hint + "\n\n" if hint else "") + out)

        self.run_bg(lambda: launcher.install(self.device, path), done, "Instalando launcher…")

    def on_lc_set_home(self):
        if not self._need_device():
            return
        if not messagebox.askyesno(
            "Usar como pantalla de inicio",
            "TV Cleaner Home pasará a ser la pantalla de inicio.\n\n"
            "Puedes volver al launcher original con «Volver al original». Si la tele no lo acepta, "
            "se deja todo como estaba.\n\n¿Continuar?",
        ):
            return

        def done(res, exc):
            if exc:
                return self.fail(exc)
            self.log(f"TV Cleaner Home es ahora la pantalla de inicio (antes: {res or 'desconocida'})")
            self.lc_refresh_status()

        self.run_bg(lambda: launcher.set_as_home(self.device, self.cfg), done, "Activando launcher…")

    def on_lc_restore_home(self):
        if not self._need_device():
            return

        def done(res, exc):
            if exc:
                return self.fail(exc)
            self.log(f"Pantalla de inicio restaurada: {res or 'original'}")
            self.lc_refresh_status()

        self.run_bg(lambda: launcher.restore_home(self.device, self.cfg), done, "Restaurando inicio…")

    def on_lc_open(self):
        if not self._need_device():
            return

        def done(res, exc):
            if exc:
                return self.fail(exc)
            self.log("Launcher abierto en la tele (para volver: botón Inicio del mando)")

        self.run_bg(lambda: launcher.open_launcher(self.device), done, "Abriendo launcher…")

    def on_lc_push(self):
        if not self._need_device():
            return
        if hasattr(self, "_ensure_weather"):
            self._ensure_weather()
        config = launcher_config.validate_config(self.lc)
        self.cfg.data["launcher"] = config

        def done(res, exc):
            if exc:
                return self.fail(exc)
            self.cfg.save()
            self.log("Diseño enviado a la tele")
            messagebox.showinfo("Enviado", "El launcher de la tele ya usa tu diseño.")

        self.run_bg(lambda: launcher.push_config(self.device, config), done, "Enviando diseño…")

    def on_lc_reset(self):
        if not messagebox.askyesno("Restablecer", "¿Volver al diseño por defecto? (No se envía a la tele hasta que pulses «Enviar».)"):
            return
        self.cfg.data["launcher"] = launcher_config.validate_config(None)
        self.cfg.save()
        self._reload_launcher_ui()
