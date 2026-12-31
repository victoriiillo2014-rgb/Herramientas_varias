from __future__ import annotations

import io
import json
import os
import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageGrab, ImageOps, ImageTk

# Plugins opcionales incluidos en el paquete portable para formatos modernos.
try:
    from pillow_heif import register_heif_opener
    register_heif_opener()
except ImportError:
    pass

try:
    import pillow_avif  # noqa: F401
except ImportError:
    pass

APP_DIR = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
CONFIG = APP_DIR / "recortadora_config.json"
RATIOS = {
    "Original": None,
    "1:1 · Cuadrado": 1.0,
    "4:5 · Publicación": 4 / 5,
    "1,91:1 · Horizontal": 1.91,
    "9:16 · Historia / Reel": 9 / 16,
    "3:4 · Retrato": 3 / 4,
}
FORMATS = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp", "TIFF": ".tiff"}

def readable_size(n: int) -> str:
    if n < 1024:
        return f"{n} B"
    if n < 1024 * 1024:
        return f"{n / 1024:.1f} KB"
    return f"{n / (1024 * 1024):.2f} MB"

class Recortadora:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Recortadora Convertible")
        # Icono visible también en la ventana Tkinter, además del icono del ejecutable.
        # En el paquete portable se carga desde Internal, incluido como recurso de PyInstaller.
        icon_path = Path(getattr(sys, "_MEIPASS", APP_DIR)) / "recortadora.ico"
        if not icon_path.is_file():
            icon_path = APP_DIR / "recortadora.ico"
        try:
            self.root.iconbitmap(str(icon_path))
        except tk.TclError:
            pass
        self.root.configure(bg="#101b31")
        self.root.minsize(1000, 680)
        try:
            self.root.state("zoomed")
        except tk.TclError:
            self.root.geometry("1400x900")

        self.source_dir = tk.StringVar()
        self.output_dir = tk.StringVar()
        self.ratio_name = tk.StringVar(value="Original")
        self.output_format = tk.StringVar(value="JPEG")
        self.quality = tk.IntVar(value=92)
        self.png_compress = tk.IntVar(value=6)
        self.tiff_compress = tk.StringVar(value="tiff_deflate")
        self.edit_original = tk.BooleanVar(value=False)  # Por defecto, guardar siempre una copia.
        self.filename = tk.StringVar()
        self.zoom = tk.DoubleVar(value=1.0)
        self.grid_enabled = tk.BooleanVar(value=True)
        self.webp_lossless = tk.BooleanVar(value=False)
        self.original_size = 0
        self.drag_mode = None
        self.drag_origin = None
        self.drag_selection = None

        self.image: Image.Image | None = None
        self.image_path: Path | None = None
        self.preview: ImageTk.PhotoImage | None = None
        self.display_scale = 1.0
        self.fit_scale = 1.0
        self.selection = None
        self.drag_start = None
        self.canvas_image = None
        self.canvas_rect = None
        self._load_config()
        self._build_ui()
        self._format_controls()
        for variable in (self.output_format, self.quality, self.png_compress, self.tiff_compress, self.webp_lossless):
            variable.trace_add("write", lambda *_args: self._save_config())
        self.root.bind("<Control-o>", lambda _e: self.open_image())
        self.root.bind("<Control-s>", lambda _e: self.save_image())

    def _load_config(self):
        try:
            data = json.loads(CONFIG.read_text(encoding="utf-8"))
            self.source_dir.set(data.get("source_dir", ""))
            self.output_dir.set(data.get("output_dir", ""))
            self.output_format.set(data.get("output_format", "JPEG"))
            self.quality.set(int(data.get("quality", 92)))
            self.png_compress.set(int(data.get("png_compress", 6)))
            self.tiff_compress.set(data.get("tiff_compress", "tiff_deflate"))
            self.webp_lossless.set(bool(data.get("webp_lossless", False)))
        except (OSError, ValueError, TypeError):
            pass

    def _save_config(self):
        try:
            CONFIG.write_text(json.dumps({
                "source_dir": self.source_dir.get(),
                "output_dir": self.output_dir.get(),
                "output_format": self.output_format.get(),
                "quality": int(self.quality.get()),
                "png_compress": int(self.png_compress.get()),
                "tiff_compress": self.tiff_compress.get(),
                "webp_lossless": bool(self.webp_lossless.get())
            }, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError:
            pass

    def _build_ui(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TFrame", background="#101b31")
        style.configure("Panel.TFrame", background="#172640")
        style.configure("TLabel", background="#101b31", foreground="#eaf2ff", font=("Segoe UI", 10))
        style.configure("Panel.TLabel", background="#172640", foreground="#eaf2ff")
        style.configure("Title.TLabel", font=("Segoe UI", 25, "bold"), foreground="#ffffff")
        style.configure("TButton", font=("Segoe UI", 10), padding=8)
        style.configure("Accent.TButton", font=("Segoe UI", 10, "bold"), padding=10)
        style.configure("TCheckbutton", background="#172640", foreground="#eaf2ff")
        style.configure("TCombobox", padding=5)

        outer = ttk.Frame(self.root, padding=18)
        outer.pack(fill="both", expand=True)
        header = ttk.Frame(outer)
        header.pack(fill="x", pady=(0, 12))
        title_line = ttk.Frame(header)
        title_line.pack(anchor="center")
        ttk.Label(title_line, text="RECORTADORA CONVERTIBLE", style="Title.TLabel").pack(side="left")
        ttk.Label(title_line, text=" by VickIA", style="Title.TLabel").pack(side="left")

        directories_bar = ttk.Frame(outer)
        directories_bar.pack(fill="x", pady=(0, 12))
        ttk.Button(directories_bar, text="Elegir directorios…", command=self.choose_directories).pack(side="right")

        body = ttk.Frame(outer)
        body.pack(fill="both", expand=True)
        viewer = ttk.Frame(body, style="Panel.TFrame", padding=10)
        viewer.pack(side="left", fill="both", expand=True, padx=(0, 12))
        top = ttk.Frame(viewer, style="Panel.TFrame")
        top.pack(fill="x", pady=(0, 8))
        ttk.Button(top, text="Abrir fotografía…", command=self.open_image).pack(side="left")
        ttk.Button(top, text="Pegar", command=self.paste_image).pack(side="left", padx=(6, 0))
        ttk.Button(top, text="Ajustar a ventana", command=self.fit_image).pack(side="left", padx=8)
        ttk.Label(top, text="Zoom", style="Panel.TLabel").pack(side="left", padx=(16, 5))
        ttk.Scale(top, from_=0.25, to=3.0, variable=self.zoom, command=self._zoom_changed, length=160).pack(side="left")
        self.info = ttk.Label(viewer, text="Abre una fotografía para empezar.", style="Panel.TLabel")
        self.info.pack(anchor="w", pady=(0, 8))
        canvas_wrap = ttk.Frame(viewer, style="Panel.TFrame")
        canvas_wrap.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(canvas_wrap, bg="#0b1425", highlightthickness=0, cursor="crosshair")
        sx = ttk.Scrollbar(canvas_wrap, orient="horizontal", command=self.canvas.xview)
        sy = ttk.Scrollbar(canvas_wrap, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(xscrollcommand=sx.set, yscrollcommand=sy.set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        sy.grid(row=0, column=1, sticky="ns")
        sx.grid(row=1, column=0, sticky="ew")
        canvas_wrap.rowconfigure(0, weight=1)
        canvas_wrap.columnconfigure(0, weight=1)
        self.canvas.bind("<ButtonPress-1>", self._drag_start)
        self.canvas.bind("<B1-Motion>", self._drag_move)
        self.canvas.bind("<ButtonRelease-1>", self._drag_end)
        self.canvas.bind("<ButtonPress-2>", self._pan_start)
        self.canvas.bind("<B2-Motion>", self._pan_move)
        self.canvas.bind("<MouseWheel>", self._wheel_zoom)
        self.canvas.bind("<Button-4>", lambda event: self._wheel_zoom_steps(event, 1))
        self.canvas.bind("<Button-5>", lambda event: self._wheel_zoom_steps(event, -1))

        # Panel lateral desplazable: mantiene accesibles todos los ajustes
        # incluso en pantallas pequeñas o con escalado alto de Windows.
        side_shell = ttk.Frame(body, style="Panel.TFrame", width=340)
        side_shell.pack(side="right", fill="y")
        side_shell.pack_propagate(False)
        options_canvas = tk.Canvas(
            side_shell, bg="#172640", highlightthickness=0, width=304, borderwidth=0
        )
        options_scroll = ttk.Scrollbar(
            side_shell, orient="vertical", command=options_canvas.yview
        )
        options_canvas.configure(yscrollcommand=options_scroll.set)
        options_scroll.pack(side="right", fill="y")
        options_canvas.pack(side="left", fill="both", expand=True)
        side = ttk.Frame(options_canvas, style="Panel.TFrame", padding=16)
        side_window = options_canvas.create_window((0, 0), window=side, anchor="nw")

        def _sync_options_scroll(_event=None):
            options_canvas.configure(scrollregion=options_canvas.bbox("all"))

        def _fit_options_width(event):
            options_canvas.itemconfigure(side_window, width=event.width)

        side.bind("<Configure>", _sync_options_scroll)
        options_canvas.bind("<Configure>", _fit_options_width)

        def _options_wheel(event):
            if getattr(event, "delta", 0):
                options_canvas.yview_scroll(-1 if event.delta > 0 else 1, "units")
            elif getattr(event, "num", None) == 4:
                options_canvas.yview_scroll(-1, "units")
            elif getattr(event, "num", None) == 5:
                options_canvas.yview_scroll(1, "units")
            return "break"

        options_canvas.bind("<MouseWheel>", _options_wheel)
        options_canvas.bind("<Button-4>", _options_wheel)
        options_canvas.bind("<Button-5>", _options_wheel)
        side.bind("<MouseWheel>", _options_wheel)
        side.bind("<Button-4>", _options_wheel)
        side.bind("<Button-5>", _options_wheel)
        ttk.Label(side, text="Encuadre", style="Panel.TLabel", font=("Segoe UI", 13, "bold")).pack(anchor="w")
        ttk.Button(side, text="Generar y guardar copia", style="Accent.TButton", command=self.save_image).pack(fill="x", pady=(10, 4))
        ttk.Label(side, text="Por defecto crea una copia; el original se conserva.", style="Panel.TLabel", wraplength=275).pack(anchor="w", pady=(0, 8))
        ttk.Label(side, text="Proporción", style="Panel.TLabel").pack(anchor="w", pady=(8, 4))
        ratio = ttk.Combobox(side, textvariable=self.ratio_name, values=list(RATIOS), state="readonly")
        ratio.pack(fill="x")
        ratio.bind("<<ComboboxSelected>>", lambda _e: self._clear_selection())
        ttk.Checkbutton(side, text="Mostrar cuadrícula", variable=self.grid_enabled, command=self._draw_selection).pack(anchor="w", pady=(8, 2))
        ttk.Label(side, text="Dibuja el recorte; después puedes moverlo desde dentro o cambiar su tamaño desde las esquinas. La proporción se mantiene bloqueada.", style="Panel.TLabel", wraplength=275).pack(anchor="w", pady=(4, 8))
        ttk.Separator(side).pack(fill="x", pady=8)
        ttk.Label(side, text="Salida", style="Panel.TLabel", font=("Segoe UI", 13, "bold")).pack(anchor="w", pady=(4, 0))
        ttk.Checkbutton(side, text="Editar el archivo original (sobrescribir)", variable=self.edit_original).pack(anchor="w", pady=(8, 8))
        ttk.Label(side, text="Formato", style="Panel.TLabel").pack(anchor="w")
        fmt = ttk.Combobox(side, textvariable=self.output_format, values=list(FORMATS), state="readonly")
        fmt.pack(fill="x", pady=(4, 8))
        fmt.bind("<<ComboboxSelected>>", lambda _e: self._format_controls())
        self.quality_frame = ttk.Frame(side, style="Panel.TFrame")
        self.quality_frame.pack(fill="x")
        ttk.Label(self.quality_frame, text="Calidad JPEG / WEBP", style="Panel.TLabel").pack(anchor="w")
        self.quality_scale = ttk.Scale(self.quality_frame, from_=1, to=100, variable=self.quality, command=lambda _v: self._estimate())
        self.quality_scale.pack(fill="x")
        self.quality_value = ttk.Label(self.quality_frame, text="92 / 100", style="Panel.TLabel")
        self.quality_value.pack(anchor="e")
        self.webp_lossless_check = ttk.Checkbutton(self.quality_frame, text="WEBP sin pérdida (lossless)", variable=self.webp_lossless, command=self._estimate)
        self.webp_lossless_check.pack(anchor="w", pady=(4, 0))
        self.png_frame = ttk.Frame(side, style="Panel.TFrame")
        ttk.Label(self.png_frame, text="Compresión PNG (sin pérdida)", style="Panel.TLabel").pack(anchor="w")
        ttk.Spinbox(self.png_frame, from_=0, to=9, textvariable=self.png_compress, width=6, command=self._estimate).pack(anchor="w", pady=4)
        self.tiff_frame = ttk.Frame(side, style="Panel.TFrame")
        ttk.Label(self.tiff_frame, text="Compresión TIFF", style="Panel.TLabel").pack(anchor="w")
        ttk.Combobox(self.tiff_frame, textvariable=self.tiff_compress, values=["tiff_deflate", "tiff_lzw", "raw"], state="readonly").pack(fill="x", pady=4)

        ttk.Separator(side).pack(fill="x", pady=12)
        ttk.Label(side, text="Nombre del archivo", style="Panel.TLabel").pack(anchor="w")
        ttk.Entry(side, textvariable=self.filename).pack(fill="x", pady=(4, 8))
        self.estimate = ttk.Label(side, text="Peso estimado: —", style="Panel.TLabel", font=("Segoe UI", 10, "bold"))
        self.estimate.pack(anchor="w", pady=(4, 12))
        ttk.Label(side, text="Todo el proceso se realiza en este equipo.", style="Panel.TLabel", wraplength=275).pack(anchor="w", pady=(8, 0))

        footer = ttk.Frame(viewer, style="Panel.TFrame")
        footer.pack(side="bottom", fill="x", pady=(5, 0))
        ttk.Label(footer, text="Versión 1.01", style="Panel.TLabel", font=("Segoe UI", 8)).pack(side="left", anchor="sw")

    def _folder_row(self, parent, label, var, command):
        row = ttk.Frame(parent, style="Panel.TFrame")
        row.pack(fill="x", pady=3)
        ttk.Label(row, text=label, style="Panel.TLabel", width=22).pack(side="left")
        ttk.Entry(row, textvariable=var).pack(side="left", fill="x", expand=True, padx=8)
        ttk.Button(row, text="Elegir…", command=command).pack(side="right")

    def choose_directories(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("Elegir directorios")
        dialog.configure(bg="#172640")
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.resizable(False, False)

        source = tk.StringVar(value=self.source_dir.get())
        output = tk.StringVar(value=self.output_dir.get())
        panel = ttk.Frame(dialog, style="Panel.TFrame", padding=18)
        panel.pack(fill="both", expand=True)

        def add_row(label, variable, title):
            row = ttk.Frame(panel, style="Panel.TFrame")
            row.pack(fill="x", pady=6)
            ttk.Label(row, text=label, style="Panel.TLabel", width=22).pack(side="left")
            ttk.Entry(row, textvariable=variable, width=54).pack(side="left", padx=8)
            def browse():
                selected = filedialog.askdirectory(
                    parent=dialog, title=title,
                    initialdir=variable.get() or str(Path.home())
                )
                if selected:
                    variable.set(selected)
            ttk.Button(row, text="Examinar…", command=browse).pack(side="left")

        ttk.Label(panel, text="Selecciona las carpetas que utilizará la aplicación.",
                  style="Panel.TLabel").pack(anchor="w", pady=(0, 8))
        add_row("Carpeta de origen", source, "Carpeta de origen")
        add_row("Carpeta de resultados", output, "Carpeta de resultados")

        actions = ttk.Frame(panel, style="Panel.TFrame")
        actions.pack(fill="x", pady=(12, 0))
        def accept():
            self.source_dir.set(source.get().strip())
            self.output_dir.set(output.get().strip())
            self._save_config()
            dialog.destroy()
        ttk.Button(actions, text="Cancelar", command=dialog.destroy).pack(side="right")
        ttk.Button(actions, text="Guardar", style="Accent.TButton", command=accept).pack(side="right", padx=(0, 8))
        dialog.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - dialog.winfo_reqwidth()) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - dialog.winfo_reqheight()) // 2
        dialog.geometry(f"+{max(0, x)}+{max(0, y)}")


    def open_image(self):
        initial = self.source_dir.get() or str(Path.home())
        p = filedialog.askopenfilename(title="Abrir fotografía", initialdir=initial, filetypes=[("Imágenes", "*.jpg *.jpeg *.png *.webp *.bmp *.gif *.tif *.tiff *.heic *.heif *.avif"), ("Todos los archivos", "*.*")])
        if not p:
            return
        try:
            im = Image.open(p)
            im = ImageOps.exif_transpose(im)
            im.load()
            self.image = im.copy()
            self.image_path = Path(p)
            self.filename.set(self.image_path.stem)
            if not self.source_dir.get():
                self.source_dir.set(str(self.image_path.parent))
            if not self.output_dir.get():
                self.output_dir.set(str(self.image_path.parent / "Resultados"))
            self._save_config()
            fmt = (im.format or self.image_path.suffix.lstrip(".")).upper()
            self.original_size = self.image_path.stat().st_size
            self.info.configure(text=f"{self.image_path.name}  ·  {im.width} × {im.height} px  ·  {fmt}  ·  {readable_size(self.original_size)}")
            self.zoom.set(1.0)
            self.selection = None
            self.root.after(100, self.fit_image)
            self._estimate()
        except Exception as exc:
            messagebox.showerror("No se pudo abrir", f"No se pudo cargar la imagen:\n{exc}")

    def paste_image(self):
        try:
            pasted = ImageGrab.grabclipboard()
            if isinstance(pasted, list):
                files = [Path(item) for item in pasted if isinstance(item, str)]
                if not files:
                    raise ValueError("El portapapeles no contiene una imagen ni archivos de imagen.")
                with Image.open(files[0]) as source:
                    im = ImageOps.exif_transpose(source)
                    im.load()
                    self.image = im.copy()
                self.filename.set(files[0].stem)
            elif isinstance(pasted, Image.Image):
                im = ImageOps.exif_transpose(pasted)
                im.load()
                self.image = im.copy()
                self.filename.set("Imagen pegada")
            else:
                raise ValueError("Copia primero una imagen y vuelve a pulsar «Pegar».")
            self.image_path = None
            if not self.source_dir.get():
                self.source_dir.set(str(Path.home()))
            if not self.output_dir.get():
                self.output_dir.set(str(Path.home() / "Resultados"))
            self.original_size = 0
            self.info.configure(text=f"Imagen pegada  ·  {self.image.width} × {self.image.height} px")
            self.zoom.set(1.0)
            self.selection = None
            self.root.after(100, self.fit_image)
            self._estimate()
        except Exception as exc:
            messagebox.showinfo("No se pudo pegar", str(exc))

    def fit_image(self):
        if self.image is None:
            return
        self.root.update_idletasks()
        w = max(300, self.canvas.winfo_width() - 12)
        h = max(250, self.canvas.winfo_height() - 12)
        self.fit_scale = min(w / self.image.width, h / self.image.height, 1.0)
        self.zoom.set(1.0)
        self.display_scale = self.fit_scale
        self._render()

    def _zoom_changed(self, value):
        # El selector y la rueda comparten la misma actualización de imagen.
        self._apply_zoom(float(value))

    def _apply_zoom(self, value):
        if self.image is None:
            return
        value = max(0.25, min(3.0, float(value)))
        old_scale = max(self.display_scale, 0.0001)
        new_scale = self.fit_scale * value
        factor = new_scale / old_scale
        if self.selection:
            self.selection = tuple(v * factor for v in self.selection)
        self.zoom.set(value)
        self.display_scale = new_scale
        self._render()

    def _wheel_zoom(self, event):
        direction = 1 if event.delta > 0 else -1
        return self._wheel_zoom_steps(event, direction)

    def _wheel_zoom_steps(self, event, direction):
        if self.image is None:
            return "break"
        old_scale = max(self.display_scale, 0.0001)
        canvas_x, canvas_y = self._canvas_xy(event)
        image_x, image_y = canvas_x / old_scale, canvas_y / old_scale
        new_zoom = max(0.25, min(3.0, round(self.zoom.get() + direction * 0.12, 2)))
        if abs(new_zoom - self.zoom.get()) < 0.001:
            return "break"
        self._apply_zoom(new_zoom)
        self.root.update_idletasks()
        new_scale = self.display_scale
        target_x, target_y = image_x * new_scale, image_y * new_scale
        region = self.canvas.cget("scrollregion").split()
        if len(region) == 4:
            total_w = max(1.0, float(region[2]) - float(region[0]))
            total_h = max(1.0, float(region[3]) - float(region[1]))
            self.canvas.xview_moveto(max(0.0, min(1.0, (target_x - event.x) / total_w)))
            self.canvas.yview_moveto(max(0.0, min(1.0, (target_y - event.y) / total_h)))
        return "break"

    def _render(self):
        if self.image is None:
            return
        w = max(1, int(self.image.width * self.display_scale))
        h = max(1, int(self.image.height * self.display_scale))
        view = self.image.resize((w, h), Image.Resampling.LANCZOS)
        self.preview = ImageTk.PhotoImage(view)
        self.canvas.delete("all")
        self.canvas_image = self.canvas.create_image(0, 0, anchor="nw", image=self.preview)
        self.canvas.configure(scrollregion=(0, 0, w, h))
        self.canvas_rect = None
        self._draw_selection()

    def _canvas_xy(self, event):
        return self.canvas.canvasx(event.x), self.canvas.canvasy(event.y)

    def _selected_ratio(self):
        ratio = RATIOS[self.ratio_name.get()]
        if ratio is None and self.image is not None:
            return self.image.width / self.image.height
        return ratio

    def _drag_start(self, event):
        if self.image is None:
            return
        x, y = self._canvas_xy(event)
        bounds_w, bounds_h = self.image.width * self.display_scale, self.image.height * self.display_scale
        if self.selection:
            x0, y0, x1, y1 = self.selection
            corners = {"nw": (x0, y0), "ne": (x1, y0), "sw": (x0, y1), "se": (x1, y1)}
            hit = next((name for name, (cx, cy) in corners.items() if abs(x-cx) <= 13 and abs(y-cy) <= 13), None)
            if hit:
                self.drag_mode, self.drag_corner = "resize", hit
                self.drag_selection, self.drag_start = self.selection, (x, y)
                return
            if x0 <= x <= x1 and y0 <= y <= y1:
                self.drag_mode, self.drag_start, self.drag_selection = "move", (x, y), self.selection
                return
        self.drag_mode = "draw"
        self.drag_start = (x, y)
        self.selection = (x, y, x, y)
        self._draw_selection()

    def _drag_move(self, event):
        if not self.drag_start or self.image is None:
            return
        x, y = self._canvas_xy(event)
        bw, bh = self.image.width * self.display_scale, self.image.height * self.display_scale
        if self.drag_mode == "move":
            x0, y0, x1, y1 = self.drag_selection
            dx = max(-x0, min(bw-x1, x-self.drag_start[0]))
            dy = max(-y0, min(bh-y1, y-self.drag_start[1]))
            self.selection = (x0+dx, y0+dy, x1+dx, y1+dy)
        elif self.drag_mode == "resize":
            x0, y0, x1, y1 = self.drag_selection
            corner = self.drag_corner
            ax, ay = (x1 if "w" in corner else x0), (y1 if "n" in corner else y0)
            sx, sy = (-1 if "w" in corner else 1), (-1 if "n" in corner else 1)
            dx, dy = max(2, (x-ax)*sx), max(2, (y-ay)*sy)
            ratio = self._selected_ratio()
            if ratio:
                if dx / dy > ratio: dy = dx / ratio
                else: dx = dy * ratio
            max_w, max_h = (ax if sx < 0 else bw-ax), (ay if sy < 0 else bh-ay)
            factor = min(1.0, max_w/dx if dx else 1.0, max_h/dy if dy else 1.0)
            dx, dy = dx*factor, dy*factor
            px, py = ax+sx*dx, ay+sy*dy
            self.selection = (min(ax,px), min(ay,py), max(ax,px), max(ay,py))
        else:
            x0, y0 = self.drag_start
            dx, dy = x-x0, y-y0
            ratio = self._selected_ratio()
            if ratio:
                if abs(dx) / max(abs(dy), 0.001) > ratio: dy = abs(dx) / ratio * (1 if dy >= 0 else -1)
                else: dx = abs(dy) * ratio * (1 if dx >= 0 else -1)
            px, py = max(0,min(bw,x0+dx)), max(0,min(bh,y0+dy))
            self.selection = (min(x0,px), min(y0,py), max(x0,px), max(y0,py))
        self._draw_selection()
    def _drag_end(self, _event):
        self.drag_start = None
        self.drag_mode = None
        self.drag_selection = None
        self._estimate()

    def _draw_selection(self):
        self.canvas.delete("crop_grid")
        if self.canvas_rect:
            self.canvas.delete(self.canvas_rect)
            self.canvas_rect = None
        if not self.selection:
            return
        x0, y0, x1, y1 = self.selection
        if self.grid_enabled.get() and x1 > x0 and y1 > y0:
            for fraction in (1 / 3, 2 / 3):
                gx = x0 + (x1 - x0) * fraction
                gy = y0 + (y1 - y0) * fraction
                self.canvas.create_line(gx, y0, gx, y1, fill="#eaf2ff", width=1, dash=(3, 4), tags="crop_grid")
                self.canvas.create_line(x0, gy, x1, gy, fill="#eaf2ff", width=1, dash=(3, 4), tags="crop_grid")
        self.canvas_rect = self.canvas.create_rectangle(x0, y0, x1, y1, outline="#ff786b", width=3, dash=(7, 4))
        for hx, hy in ((x0,y0),(x1,y0),(x0,y1),(x1,y1)):
            self.canvas.create_rectangle(hx-5,hy-5,hx+5,hy+5,fill="#ffffff",outline="#ff786b",width=2,tags="crop_grid")

    def _pan_start(self, event):
        self.canvas.scan_mark(event.x, event.y)

    def _pan_move(self, event):
        self.canvas.scan_dragto(event.x, event.y, gain=1)

    def _clear_selection(self):
        self.selection = None
        self._draw_selection()
        self._estimate()

    def _output_image(self):
        if self.image is None:
            raise ValueError("Primero abre una fotografía.")
        base = self.image
        out = base
        if self.selection:
            x0, y0, x1, y1 = self.selection
            scale_x = base.width / self.image.width
            scale_y = base.height / self.image.height
            box = (
                max(0, min(base.width, round(x0 / self.display_scale * scale_x))),
                max(0, min(base.height, round(y0 / self.display_scale * scale_y))),
                max(0, min(base.width, round(x1 / self.display_scale * scale_x))),
                max(0, min(base.height, round(y1 / self.display_scale * scale_y))),
            )
            if box[2] <= box[0] or box[3] <= box[1]:
                raise ValueError("El área de recorte es demasiado pequeña.")
            out = base.crop(box)
        else:
            out = base.copy()
        fmt = self.output_format.get()
        if fmt == "JPEG" and out.mode not in ("RGB", "L"):
            if out.mode == "RGBA":
                bg = Image.new("RGB", out.size, "white")
                bg.paste(out, mask=out.getchannel("A"))
                out = bg
            else:
                out = out.convert("RGB")
        return out, fmt

    def _encode(self):
        out, fmt = self._output_image()
        buf = io.BytesIO()
        if fmt == "JPEG":
            out.save(buf, "JPEG", quality=int(self.quality.get()), optimize=True)
        elif fmt == "WEBP":
            if self.webp_lossless.get():
                out.save(buf, "WEBP", lossless=True, method=6)
            else:
                out.save(buf, "WEBP", quality=int(self.quality.get()), method=6)
        elif fmt == "PNG":
            out.save(buf, "PNG", compress_level=max(0, min(9, int(self.png_compress.get()))))
        else:
            out.save(buf, "TIFF", compression=self.tiff_compress.get())
        return out, fmt, buf.getvalue()

    def _format_controls(self):
        for frame in (self.quality_frame, self.png_frame, self.tiff_frame):
            frame.pack_forget()
        fmt = self.output_format.get()
        if fmt in ("JPEG", "WEBP"):
            self.quality_frame.pack(fill="x", pady=4)
            self.webp_lossless_check.pack(anchor="w", pady=(4, 0)) if fmt == "WEBP" else self.webp_lossless_check.pack_forget()
        elif fmt == "PNG":
            self.png_frame.pack(fill="x", pady=4)
        else:
            self.tiff_frame.pack(fill="x", pady=4)
        self._estimate()

    def _estimate(self):
        if self.image is None:
            self.estimate.configure(text="Peso estimado: —")
            return
        try:
            _, _, data = self._encode()
            delta = len(data) - self.original_size
            pct = (delta / self.original_size * 100) if self.original_size else 0
            relation = "ahorro" if delta < 0 else "aumento" if delta > 0 else "sin cambio"
            self.estimate.configure(text=f"Original: {readable_size(self.original_size)}\nResultado: {readable_size(len(data))}\n{relation.capitalize()}: {readable_size(abs(delta))} ({abs(pct):.1f}%)")
            self.quality_value.configure(text=f"{int(self.quality.get())} / 100")
        except Exception:
            self.estimate.configure(text="Peso estimado: —")


    def save_image(self):
        if self.image is None:
            messagebox.showinfo("Recortadora Convertible", "Abre primero una fotografía.")
            return
        try:
            _, fmt, data = self._encode()
            if self.edit_original.get():
                if self.image_path is None:
                    messagebox.showwarning("No se puede sobrescribir", "La imagen pegada no tiene un archivo original que se pueda sobrescribir. Desmarca «Editar el archivo original» para guardar una copia.")
                    return
                original_ext = self.image_path.suffix.lower()
                compatible = {
                    "JPEG": {".jpg", ".jpeg"},
                    "PNG": {".png"},
                    "WEBP": {".webp"},
                    "TIFF": {".tif", ".tiff"},
                }
                if original_ext not in compatible[fmt]:
                    expected = ", ".join(sorted(compatible[fmt]))
                    messagebox.showwarning(
                        "Formato distinto",
                        f"Para sobrescribir el original, el formato elegido debe coincidir con su extensión ({original_ext}).\n\n"
                        f"El formato {fmt} utiliza: {expected}. Cambia el formato o desmarca «Editar el archivo original» para guardar una copia."
                    )
                    return
                if not messagebox.askyesno(
                    "Confirmar sobrescritura",
                    f"Vas a sustituir permanentemente el archivo original:\n{self.image_path}\n\n"
                    "Esta acción no se puede deshacer desde Recortadora. ¿Quieres continuar?"
                ):
                    return
                dest = self.image_path
                dest.write_bytes(data)
                message = f"Archivo original actualizado:\n{dest}"
            else:
                fallback_dir = self.image_path.parent / "Resultados" if self.image_path is not None else Path.home() / "Resultados"
                folder = Path(self.output_dir.get().strip()) if self.output_dir.get().strip() else fallback_dir
                folder.mkdir(parents=True, exist_ok=True)
                fallback_name = self.image_path.stem if self.image_path is not None else "Imagen pegada"
                base = self.filename.get().strip() or fallback_name
                base = Path(base).name
                dest = folder / (base + FORMATS[fmt])
                index = 2
                while dest.exists() or (self.image_path is not None and dest.resolve() == self.image_path.resolve()):
                    dest = folder / f"{base}_{index}{FORMATS[fmt]}"
                    index += 1
                dest.write_bytes(data)
                self.output_dir.set(str(folder))
                self._save_config()
                message = f"Copia guardada correctamente:\n{dest}"
            messagebox.showinfo("Recortadora", f"{message}\n\n{readable_size(len(data))}")
        except Exception as exc:
            messagebox.showerror("No se pudo guardar", f"No se pudo guardar la imagen:\n{exc}")

if __name__ == "__main__":
    root = tk.Tk()
    app = Recortadora(root)
    root.mainloop()
