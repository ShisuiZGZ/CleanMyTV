"""Pestañas del nuevo inicio: Inicio (fondo, tiempo, barra), Arte (fotos y salvapantallas) y Películas."""
import os
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from . import art, launcher, launcher_config, movies, theme, weather

ART_QUERIES = {
    "Paisajes": "landscape",
    "Mar y barcos": "seascape",
    "Impresionismo": "impressionism",
    "Estampas japonesas": "japanese print",
    "Flores y jardines": "flowers garden",
    "Ciudades": "city street",
    "Montañas": "mountains",
}


def _open_folder(path):
    try:
        if os.name == "nt":
            os.startfile(str(path))  # noqa: S606 - carpeta propia del programa
        elif sys.platform == "darwin":
            os.system(f'open "{path}"')  # noqa: S605
        else:
            os.system(f'xdg-open "{path}"')  # noqa: S605
    except OSError:
        pass


class MediaTabsMixin:
    def _build_media_tabs(self):
        self._home_loading = False
        self._tab_home()
        self._tab_art()
        self._tab_movies()

    # ------------------------------------------------------------------ INICIO
    def _tab_home(self):
        tab = self.tab_home = ttk.Frame(self.nb, padding=12)
        self.nb.add(tab, text="Inicio")
        lc = self.lc
        wp, we = lc["wallpaper"], lc["weather"]

        left = ttk.Frame(tab)
        left.pack(side="left", fill="y", anchor="n")
        right = ttk.Frame(tab)
        right.pack(side="left", fill="both", expand=True, padx=(14, 0))

        # --- fondo
        bg = ttk.LabelFrame(left, text="Fondo de pantalla", padding=10)
        bg.pack(fill="x")
        self.v_wp_mode = tk.StringVar(value=wp["mode"])
        ttk.Radiobutton(bg, text="Fotos de arte (pestaña Arte)", value="photos", variable=self.v_wp_mode).grid(row=0, column=0, columnspan=3, sticky="w")
        ttk.Radiobutton(bg, text="Degradado del tema", value="theme", variable=self.v_wp_mode).grid(row=1, column=0, columnspan=3, sticky="w")
        self.v_wp_interval = tk.StringVar(value=str(wp["interval"]))
        ttk.Label(bg, text="Cambiar de foto cada (s):").grid(row=2, column=0, sticky="w", pady=(8, 0))
        ttk.Spinbox(bg, from_=10, to=3600, textvariable=self.v_wp_interval, width=6).grid(row=2, column=1, sticky="w", padx=6, pady=(8, 0))
        self.v_wp_dim = tk.IntVar(value=wp["dim"])
        ttk.Label(bg, text="Oscurecer la foto (%):").grid(row=3, column=0, sticky="w", pady=(6, 0))
        ttk.Scale(bg, from_=0, to=80, variable=self.v_wp_dim, command=lambda _v: self._home_changed(), length=170).grid(row=3, column=1, columnspan=2, sticky="w", padx=6, pady=(6, 0))
        ttk.Label(bg, text="Más oscuro = se lee mejor el reloj.", style="Muted.TLabel").grid(row=4, column=0, columnspan=3, sticky="w", pady=(4, 0))

        # --- tiempo
        wf = ttk.LabelFrame(left, text="Tiempo junto al reloj", padding=10)
        wf.pack(fill="x", pady=10)
        self.v_we_enabled = tk.BooleanVar(value=we["enabled"])
        self.v_we_city = tk.StringVar(value=we["city"])
        self.v_we_unit = tk.StringVar(value=we["unit"])
        ttk.Checkbutton(wf, text="Mostrar el tiempo", variable=self.v_we_enabled).grid(row=0, column=0, columnspan=3, sticky="w")
        ttk.Label(wf, text="Ciudad:").grid(row=1, column=0, sticky="w", pady=(6, 0))
        ttk.Entry(wf, textvariable=self.v_we_city, width=20).grid(row=1, column=1, sticky="w", padx=6, pady=(6, 0))
        ttk.Button(wf, text="Buscar", command=self.on_find_city).grid(row=1, column=2, pady=(6, 0))
        self.lbl_we = ttk.Label(wf, text="", style="Muted.TLabel", wraplength=300, justify="left")
        self.lbl_we.grid(row=2, column=0, columnspan=3, sticky="w", pady=(4, 0))
        ttk.Radiobutton(wf, text="°C", value="c", variable=self.v_we_unit).grid(row=3, column=0, sticky="w")
        ttk.Radiobutton(wf, text="°F", value="f", variable=self.v_we_unit).grid(row=3, column=1, sticky="w")
        ttk.Button(wf, text="Probar internet de la tele", command=self.on_check_net).grid(row=4, column=0, columnspan=3, sticky="w", pady=(8, 0))
        ttk.Button(wf, text="Reparar internet del launcher", command=self.on_repair_net).grid(row=5, column=0, columnspan=3, sticky="w", pady=(4, 0))
        self._refresh_weather_label()

        # --- otros
        of = ttk.LabelFrame(left, text="Otros", padding=10)
        of.pack(fill="x")
        self.v_recents = tk.BooleanVar(value=lc["recents"])
        ttk.Checkbutton(of, text="Fila «Usadas recientemente»", variable=self.v_recents).pack(anchor="w")
        ttk.Label(of, text="Si la tele no da permiso, se enseñan tus favoritas.", style="Muted.TLabel").pack(anchor="w")

        for var in (self.v_wp_mode, self.v_wp_interval, self.v_we_enabled, self.v_we_city, self.v_we_unit, self.v_recents):
            var.trace_add("write", self._home_changed)

        # --- favoritas (se editan en la pestaña Launcher)
        df = ttk.LabelFrame(right, text="Fila de abajo", padding=10)
        df.pack(fill="x")
        ttk.Label(
            df,
            text=("El inicio muestra solo el dock de cristal: tus apps favoritas, «Noche de cine», «Todas las apps» y «Ajustes».\n\n"
                  "Las favoritas se eligen en la pestaña Launcher, en la fila «Favoritas» (añade, quita y ordena las apps)."),
            justify="left", wraplength=520,
        ).pack(anchor="w")
        ttk.Button(df, text="Ir a Launcher", command=lambda: self.nb.select(self.tab_launcher)).pack(anchor="w", pady=(10, 0))

        # --- música
        mf = ttk.LabelFrame(right, text="Música (solo Spotify)", padding=10)
        mf.pack(fill="x", pady=(10, 0))
        mu = lc["music"]
        self._music_labels = {"off": "No mostrar nada", "home": "Solo en el inicio", "auto": "Aviso al cambiar de canción (sobre cualquier app)", "always": "Barra fija mientras suena (sobre cualquier app)"}
        self.v_mu_mode = tk.StringVar(value=self._music_labels[mu["mode"]])
        ttk.Combobox(mf, textvariable=self.v_mu_mode, values=list(self._music_labels.values()), state="readonly", width=48).pack(anchor="w")
        row = ttk.Frame(mf)
        row.pack(anchor="w", pady=(6, 0))
        ttk.Label(row, text="Segundos del aviso:").pack(side="left")
        self.v_mu_secs = tk.StringVar(value=str(mu["seconds"]))
        ttk.Entry(row, textvariable=self.v_mu_secs, width=5).pack(side="left", padx=6)
        ttk.Button(mf, text="Dar permiso para leer la música", command=self.on_music_perm).pack(anchor="w", pady=(8, 0))
        ttk.Label(mf, text="Hace falta una vez. Después, al sonar algo en Spotify aparece la tarjeta.", style="Muted.TLabel", wraplength=520, justify="left").pack(anchor="w", pady=(4, 0))
        for var in (self.v_mu_mode, self.v_mu_secs):
            var.trace_add("write", self._home_changed)

        # --- si la tele se bloquea
        sf = ttk.LabelFrame(right, text="Si la tele se bloquea al encenderla", padding=10)
        sf.pack(fill="x", pady=(10, 0))
        ttk.Button(sf, text="Modo seguro (apagar lo de segundo plano)", command=self.on_safe_mode).pack(anchor="w")
        ttk.Button(sf, text="Guardar informe de la tele", command=self.on_collect_log).pack(anchor="w", pady=(6, 0))
        ttk.Label(sf, text="El informe se guarda en la carpeta «informes». Pásamelo para ver qué falla.", style="Muted.TLabel", wraplength=520, justify="left").pack(anchor="w", pady=(4, 0))

        act = ttk.Frame(right)
        act.pack(fill="x", pady=(10, 0))
        ttk.Button(act, text="Enviar a la tele", style="Accent.TButton" if theme.DARK else "TButton", command=self.on_lc_push).pack(side="left")
        ttk.Button(act, text="Abrir en la tele (probar)", command=self.on_lc_open).pack(side="left", padx=6)

    def _home_changed(self, *_):
        if self._home_loading:
            return
        lc = self.lc
        lc["wallpaper"]["mode"] = self.v_wp_mode.get()
        try:
            lc["wallpaper"]["interval"] = max(10, min(3600, int(self.v_wp_interval.get())))
        except ValueError:
            pass
        lc["wallpaper"]["dim"] = int(float(self.v_wp_dim.get()))
        lc["weather"]["enabled"] = self.v_we_enabled.get()
        lc["weather"]["unit"] = self.v_we_unit.get()
        city = self.v_we_city.get().strip()[:60]
        if city != lc["weather"]["city"]:
            lc["weather"]["city"] = city
            lc["weather"]["lat"] = lc["weather"]["lon"] = 0.0  # hay que volver a buscar la ciudad
            self._refresh_weather_label()
        lc["recents"] = self.v_recents.get()
        for key, label in self._music_labels.items():
            if label == self.v_mu_mode.get():
                lc["music"]["mode"] = key
        try:
            lc["music"]["seconds"] = max(3, min(30, int(self.v_mu_secs.get())))
        except ValueError:
            pass
        self.cfg.save()

    def _refresh_weather_label(self):
        w = self.lc["weather"]
        if w["lat"] or w["lon"]:
            self.lbl_we.configure(text=f"Ubicación fijada: {w['city']} ({w['lat']}, {w['lon']})")
        elif w["city"]:
            self.lbl_we.configure(text="Pulsa «Buscar» para fijar la ubicación.")
        else:
            self.lbl_we.configure(text="Escribe tu ciudad y pulsa «Buscar».")

    def _ensure_weather(self):
        """Si el tiempo está activado y hay ciudad pero no coordenadas, las busca antes de enviar."""
        w = self.lc["weather"]
        if w["enabled"] and w["city"] and not (w["lat"] or w["lon"]):
            try:
                w.update(weather.geocode(w["city"]))
                self._refresh_weather_label()
            except Exception as exc:  # noqa: BLE001
                self.log(f"No pude localizar la ciudad del tiempo: {exc}")
        if w["enabled"] and (w["lat"] or w["lon"]):
            try:
                w.update(weather.fetch_now(w["lat"], w["lon"], w["unit"]))
            except Exception as exc:  # noqa: BLE001
                self.log(f"No pude pedir el tiempo desde el PC: {exc}")

    def on_check_net(self):
        if not self._need_device():
            return

        def done(res, exc):
            if exc:
                return self.fail(exc)
            self.log("Prueba de red de la tele:\n" + res)
            messagebox.showinfo("Internet de la tele", res)

        self.run_bg(lambda: weather.check_tv_network(self.device), done, "Probando la red de la tele…")

    def on_music_perm(self):
        if not self._need_device():
            return

        def done(res, exc):
            if exc:
                return self.fail(exc)
            self.log("Permiso de música: " + (res.out.strip() or "ok"))
            messagebox.showinfo("Música", "Permiso enviado. Pon algo en Spotify y mira si aparece la tarjeta en el inicio.\n\n"
                                "Si no aparece, reinicia la tele una vez.")

        self.run_bg(lambda: launcher.allow_music(self.device), done, "Dando permiso…")

    def on_safe_mode(self):
        if not self._need_device():
            return
        if not messagebox.askyesno("Modo seguro", "Se apagan: el salvapantallas de arte, el lector de música y la página de mensajes de la tele.\nEl inicio sigue funcionando. ¿Seguir?"):
            return

        def work():
            safe = launcher.safe_mode(self.device, launcher_config.validate_config(self.lc))
            launcher.push_config(self.device, safe)
            return safe

        def done(res, exc):
            if exc:
                return self.fail(exc)
            self.lc.clear()
            self.lc.update(res)
            self.cfg.data["launcher"] = res
            self.cfg.save()
            self._reload_home_ui()
            self._refresh_tvweb()
            messagebox.showinfo("Modo seguro", "Hecho. Apaga y enciende la tele unas veces para ver si ya no se bloquea.")

        self.run_bg(work, done, "Activando modo seguro…")

    def on_collect_log(self):
        if not self._need_device():
            return
        import time as _t
        folder = self.base / "informes"
        folder.mkdir(exist_ok=True)
        dest = folder / f"tele-{_t.strftime('%Y%m%d-%H%M%S')}.txt"

        def done(res, exc):
            if exc:
                return self.fail(exc)
            self.log(f"Informe guardado: {dest}")
            messagebox.showinfo("Informe", f"Guardado en:\n{dest}\n\nSi la tele se acaba de bloquear y reiniciar, hazlo ahora: es cuando más información tiene.")
            try:
                os.startfile(str(folder))  # type: ignore[attr-defined]
            except Exception:  # noqa: BLE001
                pass

        self.run_bg(lambda: launcher.collect_log(self.device, dest), done, "Leyendo el informe de la tele…")

    def on_repair_net(self):
        if not self._need_device():
            return
        reboot = messagebox.askyesno(
            "Reparar internet",
            "Si el launcher se actualizó encima de una versión antigua, Android a veces no le da internet hasta reiniciar la tele.\n\n"
            "¿Reinicio la tele ahora? (tarda un minuto; luego se reconecta sola)",
        )

        def work():
            msg = weather.repair_internet(self.device)
            if reboot:
                self.device.shell("reboot")
                msg += "\nTele reiniciándose…"
            return msg

        def done(res, exc):
            if exc:
                return self.fail(exc)
            self.log(res)
            messagebox.showinfo("Reparar internet", res)

        self.run_bg(work, done, "Reparando…")

    def on_find_city(self):
        city = self.v_we_city.get().strip()

        def done(res, exc):
            if exc:
                return self.fail(exc)
            w = self.lc["weather"]
            w.update(res)
            self._home_loading = True
            self.v_we_city.set(res["city"])
            self._home_loading = False
            self.cfg.save()
            self._refresh_weather_label()
            self.log(f"Ubicación del tiempo: {res['city']}")

        self.run_bg(lambda: weather.geocode(city), done, "Buscando ciudad…")

    def _reload_home_ui(self):
        lc = self.lc
        self._home_loading = True
        self.v_wp_mode.set(lc["wallpaper"]["mode"])
        self.v_wp_interval.set(str(lc["wallpaper"]["interval"]))
        self.v_wp_dim.set(lc["wallpaper"]["dim"])
        self.v_we_enabled.set(lc["weather"]["enabled"])
        self.v_we_city.set(lc["weather"]["city"])
        self.v_we_unit.set(lc["weather"]["unit"])
        self.v_recents.set(lc["recents"])
        self.v_mu_mode.set(self._music_labels[lc["music"]["mode"]])
        self.v_mu_secs.set(str(lc["music"]["seconds"]))
        self._home_loading = False
        self._refresh_weather_label()
        self._reload_media_ui()

    # ------------------------------------------------------------------ ARTE
    def _tab_art(self):
        tab = self.tab_art = ttk.Frame(self.nb, padding=12)
        self.nb.add(tab, text="Arte")
        lc = self.lc

        left = ttk.Frame(tab)
        left.pack(side="left", fill="both", expand=True)
        right = ttk.Frame(tab)
        right.pack(side="left", fill="y", padx=(14, 0))

        ttk.Label(left, text="Tus fotos de arte", style="Muted.TLabel").pack(anchor="w")
        frame, self.tree_art = self._make_tree(left, [("file", "Archivo"), ("title", "Título"), ("artist", "Autor")], [170, 220, 140], height=12)
        frame.pack(fill="both", expand=True)
        self.tree_art.bind("<<TreeviewSelect>>", self._art_preview)
        row = ttk.Frame(left)
        row.pack(fill="x", pady=6)
        ttk.Button(row, text="Añadir fotos…", command=self.on_art_add).pack(side="left")
        ttk.Button(row, text="Quitar seleccionadas", command=self.on_art_remove).pack(side="left", padx=6)
        ttk.Button(row, text="Abrir carpeta", command=lambda: _open_folder(art.art_dir(self.base))).pack(side="left")
        self.lbl_art_count = ttk.Label(row, text="", style="Muted.TLabel")
        self.lbl_art_count.pack(side="right")

        self.lbl_art_prev = ttk.Label(left, text="Elige una foto para verla aquí.", style="Muted.TLabel", anchor="center")
        self.lbl_art_prev.pack(fill="x", pady=(4, 0))

        # --- panel derecho
        pub = ttk.LabelFrame(right, text="Arte de dominio público", padding=10)
        pub.pack(fill="x")
        self.v_art_query = tk.StringVar(value=list(ART_QUERIES)[0])
        self.v_art_count = tk.StringVar(value="12")
        ttk.Label(pub, text="Tema:").grid(row=0, column=0, sticky="w")
        ttk.Combobox(pub, textvariable=self.v_art_query, values=list(ART_QUERIES), state="readonly", width=20).grid(row=0, column=1, sticky="w", padx=6)
        ttk.Label(pub, text="Cuántas:").grid(row=1, column=0, sticky="w", pady=(6, 0))
        ttk.Spinbox(pub, from_=4, to=40, textvariable=self.v_art_count, width=5).grid(row=1, column=1, sticky="w", padx=6, pady=(6, 0))
        ttk.Button(pub, text="Descargar a mi PC", command=self.on_art_download).grid(row=2, column=0, columnspan=2, sticky="we", pady=(8, 0))
        ttk.Label(pub, text="Obras de dominio público del\nArt Institute of Chicago.", style="Muted.TLabel", justify="left").grid(row=3, column=0, columnspan=2, sticky="w", pady=(6, 0))

        sv = ttk.LabelFrame(right, text="Salvapantallas", padding=10)
        sv.pack(fill="x", pady=10)
        self.v_art_interval = tk.StringVar(value=str(lc["art"]["interval"]))
        self.v_art_caption = tk.BooleanVar(value=lc["art"]["show_caption"])
        ttk.Label(sv, text="Cambiar de obra cada (s):").grid(row=0, column=0, sticky="w")
        ttk.Spinbox(sv, from_=10, to=3600, textvariable=self.v_art_interval, width=6).grid(row=0, column=1, padx=6)
        ttk.Checkbutton(sv, text="Mostrar título y autor", variable=self.v_art_caption).grid(row=1, column=0, columnspan=2, sticky="w", pady=(6, 0))
        for var in (self.v_art_interval, self.v_art_caption):
            var.trace_add("write", self._art_settings_changed)

        act = ttk.LabelFrame(right, text="En la tele", padding=10)
        act.pack(fill="x")
        ttk.Button(act, text="Enviar fotos y ajustes", style="Accent.TButton" if theme.DARK else "TButton", command=self.on_art_send).pack(fill="x")
        ttk.Button(act, text="Vista previa del reposo", command=self.on_art_preview_tv).pack(fill="x", pady=(6, 0))
        r2 = ttk.Frame(act)
        r2.pack(fill="x", pady=(6, 0))
        ttk.Button(r2, text="Activar salvapantallas", command=lambda: self.on_art_screensaver(True)).pack(side="left", fill="x", expand=True)
        ttk.Button(r2, text="Quitar", command=lambda: self.on_art_screensaver(False)).pack(side="left", padx=(6, 0))
        ttk.Label(
            act,
            text="El inicio de TV Cleaner ya pasa las fotos solo cuando\nla tele lleva un rato sin usarse. «Activar salvapantallas»\nlo pone también como salvapantallas del sistema (en\nalgunas Sony puede ignorarlo).",
            style="Muted.TLabel", justify="left",
        ).pack(anchor="w", pady=(8, 0))
        self._render_art()

    def _art_settings_changed(self, *_):
        a = self.lc["art"]
        try:
            a["interval"] = max(10, min(3600, int(self.v_art_interval.get())))
        except ValueError:
            pass
        a["show_caption"] = self.v_art_caption.get()
        self.cfg.save()

    def _render_art(self):
        t = self.tree_art
        t.delete(*t.get_children())
        items = art.list_art(self.base)
        for it in items:
            t.insert("", "end", iid=it["file"], values=(it["file"], it["title"], it["artist"]))
        self.lbl_art_count.configure(text=f"{len(items)} foto(s)")

    def _art_preview(self, _event=None):
        sel = self.tree_art.selection()
        if not sel:
            return
        try:
            from PIL import Image, ImageTk

            with Image.open(art.art_dir(self.base) / sel[0]) as im:
                im.thumbnail((520, 190))
                self._art_img = ImageTk.PhotoImage(im.copy())
            self.lbl_art_prev.configure(image=self._art_img, text="")
        except Exception:  # noqa: BLE001 - Pillow es opcional
            self.lbl_art_prev.configure(image="", text=f"{sel[0]}  (instala Pillow para ver miniaturas: pip install Pillow)")

    def on_art_add(self):
        paths = filedialog.askopenfilenames(
            title="Elige tus fotos", filetypes=[("Imágenes", "*.jpg *.jpeg *.png *.webp"), ("Todos", "*.*")]
        )
        if not paths:
            return
        added, skipped = art.add_photos(self.base, paths)
        self._render_art()
        self.log(f"Arte: {len(added)} foto(s) añadida(s)")
        if skipped:
            messagebox.showinfo("Algunas no se añadieron", "Se ignoraron (tipo no válido o más de 12 MB):\n" + "\n".join(skipped[:10]))

    def on_art_remove(self):
        sel = self.tree_art.selection()
        if not sel:
            return
        if not messagebox.askyesno("Quitar fotos", f"¿Quitar {len(sel)} foto(s) de la carpeta del programa?"):
            return
        for name in sel:
            art.remove_photo(self.base, name)
        self._render_art()

    def on_art_download(self):
        query = ART_QUERIES.get(self.v_art_query.get(), "landscape")
        try:
            n = max(4, min(40, int(self.v_art_count.get())))
        except ValueError:
            n = 12
        if not messagebox.askyesno(
            "Descargar arte público",
            f"Se descargarán hasta {n} obras de dominio público desde artic.edu (Art Institute of Chicago o Metropolitan Museum). ¿Continuar?",
        ):
            return

        def work():
            return art.download_art(
                self.base, query, n, progress=lambda i, total: self.q.put(("status", f"Descargando arte… {i}/{total}"))
            )

        def done(res, exc):
            if exc:
                return self.fail(exc)
            names, source = res
            self._render_art()
            self.log(f"Arte público ({source}): {len(names)} obra(s) nueva(s)")
            messagebox.showinfo("Listo", f"{len(names)} obra(s) nueva(s) ({source}). Pulsa «Enviar fotos y ajustes» para llevarlas a la tele.")

        self.run_bg(work, done, "Descargando arte…")

    def on_art_send(self):
        if not self._need_device():
            return
        self._ensure_weather()
        config = launcher_config.validate_config(self.lc)
        self.cfg.data["launcher"] = config
        installed_msg = []

        def work():
            n = art.push_art(self.device, self.base, progress=lambda i, t: self.q.put(("status", f"Enviando fotos… {i}/{t}")))
            if launcher.is_installed(self.device):
                launcher.push_config(self.device, config)
            else:
                installed_msg.append("El launcher no está instalado: las fotos están en la tele, pero instálalo (pestaña Launcher) para verlas.")
            return n

        def done(res, exc):
            if exc:
                return self.fail(exc)
            self.cfg.save()
            self.log(f"Arte: {res} foto(s) enviada(s)")
            messagebox.showinfo("Enviado", f"{res} foto(s) en la tele." + ("\n\n" + installed_msg[0] if installed_msg else ""))

        self.run_bg(work, done, "Enviando fotos…")

    def on_art_preview_tv(self):
        if not self._need_device():
            return
        self.run_bg(lambda: art.start_screensaver_preview(self.device), lambda r, e: self.fail(e) if e else None, "Abriendo vista previa…")

    def on_art_screensaver(self, enable):
        if not self._need_device():
            return
        if enable and not launcher.is_installed(self.device):
            messagebox.showinfo("Falta el launcher", "Instala TV Cleaner Home primero (pestaña Launcher).")
            return

        def done(res, exc):
            if exc:
                return self.fail(exc)
            self.log("Salvapantallas de arte " + ("activado" if enable else "desactivado"))
            messagebox.showinfo("Hecho", "Salvapantallas de arte activado." if enable else "Salvapantallas desactivado.")

        self.run_bg(lambda: art.set_screensaver(self.device, enable), done, "Cambiando salvapantallas…")

    # ------------------------------------------------------------------ PELÍCULAS
    def _tab_movies(self):
        tab = self.tab_movies = ttk.Frame(self.nb, padding=12)
        self.nb.add(tab, text="Películas")
        lc = self.lc

        left = ttk.Frame(tab)
        left.pack(side="left", fill="y", anchor="n")
        right = ttk.Frame(tab)
        right.pack(side="left", fill="both", expand=True, padx=(14, 0), anchor="n")

        who = ttk.LabelFrame(left, text="Vosotros", padding=10)
        who.pack(fill="x")
        self.v_player1 = tk.StringVar(value=lc["players"][0])
        self.v_player2 = tk.StringVar(value=lc["players"][1])
        ttk.Label(who, text="Persona 1:").grid(row=0, column=0, sticky="w")
        ttk.Entry(who, textvariable=self.v_player1, width=16).grid(row=0, column=1, padx=6)
        ttk.Label(who, text="Persona 2:").grid(row=1, column=0, sticky="w", pady=(6, 0))
        ttk.Entry(who, textvariable=self.v_player2, width=16).grid(row=1, column=1, padx=6, pady=(6, 0))

        pf = ttk.LabelFrame(left, text="Plataformas que tenéis", padding=10)
        pf.pack(fill="x", pady=10)
        chosen = set(lc["movies"]["platforms"])
        self.v_platforms = {}
        for i, name in enumerate(launcher_config.PLATFORM_CHOICES):
            var = tk.BooleanVar(value=name in chosen)
            self.v_platforms[name] = var
            ttk.Checkbutton(pf, text=name, variable=var).grid(row=i // 2, column=i % 2, sticky="w", padx=(0, 14), pady=1)
            var.trace_add("write", self._movies_changed)
        ttk.Label(pf, text="Sin marcar ninguna: salen películas de cualquier plataforma.", style="Muted.TLabel").grid(
            row=(len(launcher_config.PLATFORM_CHOICES) + 1) // 2, column=0, columnspan=2, sticky="w", pady=(6, 0)
        )
        for var in (self.v_player1, self.v_player2):
            var.trace_add("write", self._movies_changed)

        # --- TMDB
        tm = ttk.LabelFrame(right, text="Catálogo desde TMDB (gratis)", padding=10)
        tm.pack(fill="x")
        self.v_tmdb = tk.StringVar(value=self.cfg.data.get("tmdb_key", ""))
        ttk.Label(tm, text="Clave de API:").grid(row=0, column=0, sticky="w")
        ttk.Entry(tm, textvariable=self.v_tmdb, width=36, show="•").grid(row=0, column=1, padx=6)
        self.v_tmdb.trace_add("write", self._tmdb_key_changed)
        ttk.Label(
            tm,
            text="1) Crea una cuenta gratis en themoviedb.org\n2) Ajustes → API → pide una clave (tipo «Developer»)\n3) Pega aquí la «Clave de API». Se guarda solo en tu PC (config.json).",
            style="Muted.TLabel", justify="left", wraplength=520,
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(6, 0))
        self.lbl_catalog = ttk.Label(tm, text="", justify="left")
        self.lbl_catalog.grid(row=2, column=0, columnspan=2, sticky="w", pady=(10, 0))
        btns = ttk.Frame(tm)
        btns.grid(row=3, column=0, columnspan=2, sticky="w", pady=(10, 0))
        ttk.Button(btns, text="Actualizar catálogo", command=self.on_movies_sync).pack(side="left")
        ttk.Button(btns, text="Enviar a la tele", style="Accent.TButton" if theme.DARK else "TButton", command=self.on_movies_send).pack(side="left", padx=6)
        ttk.Button(btns, text="Volver a la lista básica", command=self.on_movies_clear).pack(side="left")

        info = ttk.LabelFrame(right, text="Cómo funciona", padding=10)
        info.pack(fill="x", pady=10)
        ttk.Label(
            info,
            text=(
                "• Inicio de la tele → «Noche de cine».\n"
                "• Preguntas por turnos: cada uno responde en secreto y se buscan las pelis que más gustan a los dos.\n"
                "• Deslizar: uno elige «me apetece» o «paso» y el otro solo ve las que gustaron. Las coincidencias ganan.\n"
                "• Historial: lo visto y descartado no vuelve a salir.\n"
                "Sin clave de TMDB funciona con una lista básica de unas 150 películas, sin pósters."
            ),
            justify="left", wraplength=560,
        ).pack(anchor="w")
        ttk.Label(
            right,
            text="Los datos de películas y los pósters los proporciona TMDB. Este producto usa la API de TMDB pero no está respaldado ni certificado por TMDB.",
            style="Muted.TLabel", wraplength=560, justify="left",
        ).pack(anchor="w")
        self._refresh_catalog_label()

    def _movies_changed(self, *_):
        if self._home_loading:
            return
        lc = self.lc
        lc["players"] = [self.v_player1.get().strip()[:16] or "Yo", self.v_player2.get().strip()[:16] or "Pareja"]
        lc["movies"]["platforms"] = [n for n, v in self.v_platforms.items() if v.get()]
        self.cfg.save()

    def _tmdb_key_changed(self, *_):
        self.cfg.data["tmdb_key"] = self.v_tmdb.get().strip()
        self.cfg.save()

    def _refresh_catalog_label(self):
        cat = movies.load_catalog(self.base)
        offline = len(movies.load_offline())
        if cat:
            posters = sum(1 for m in cat if m.get("poster"))
            self.lbl_catalog.configure(text=f"Catálogo en tu PC: {len(cat)} películas ({posters} con póster).")
        else:
            self.lbl_catalog.configure(text=f"Aún no hay catálogo de TMDB. La tele usa la lista básica ({offline} películas).")

    def _reload_media_ui(self):
        lc = self.lc
        self._home_loading = True
        self.v_player1.set(lc["players"][0])
        self.v_player2.set(lc["players"][1])
        for name, var in self.v_platforms.items():
            var.set(name in lc["movies"]["platforms"])
        self.v_art_interval.set(str(lc["art"]["interval"]))
        self.v_art_caption.set(lc["art"]["show_caption"])
        self._home_loading = False

    def on_movies_sync(self):
        key = self.v_tmdb.get().strip()
        if not movies.valid_key(key):
            messagebox.showinfo("Falta la clave", "Pega tu clave de API de TMDB (mira las instrucciones de esta pestaña).")
            return
        platforms = list(self.lc["movies"]["platforms"])
        region = self.lc["movies"]["region"]

        def work():
            def prog(i, n, label="Descargando catálogo"):
                self.q.put(("status", f"{label}… {i}/{n}"))

            found = movies.sync_catalog(key, platforms, region, progress=prog)
            movies.download_posters(self.base, found, progress=lambda i, n: prog(i, n, "Descargando pósters"))
            movies.save_catalog(self.base, found)
            return len(found)

        def done(res, exc):
            if exc:
                return self.fail(exc)
            self._refresh_catalog_label()
            self.log(f"Catálogo de TMDB: {res} películas")
            messagebox.showinfo("Catálogo listo", f"{res} películas. Pulsa «Enviar a la tele» para llevarlas.")

        self.run_bg(work, done, "Descargando catálogo…")

    def on_movies_send(self):
        if not self._need_device():
            return
        self._ensure_weather()
        config = launcher_config.validate_config(self.lc)
        self.cfg.data["launcher"] = config

        def work():
            n = movies.push_catalog(self.device, self.base, progress=lambda i, t: self.q.put(("status", f"Enviando pósters… {i}/{t}")))
            if launcher.is_installed(self.device):
                launcher.push_config(self.device, config)
            return n

        def done(res, exc):
            if exc:
                return self.fail(exc)
            self.cfg.save()
            self.log(f"Películas: {res} enviadas a la tele")
            messagebox.showinfo("Enviado", f"{res} películas en la tele.")

        self.run_bg(work, done, "Enviando catálogo…")

    def on_movies_clear(self):
        if not self._need_device():
            return

        def done(res, exc):
            if exc:
                return self.fail(exc)
            self.log("Catálogo de la tele borrado: usa la lista básica")
            messagebox.showinfo("Hecho", "La tele vuelve a usar la lista básica integrada.")

        self.run_bg(lambda: movies.clear_catalog(self.device), done, "Borrando catálogo…")
