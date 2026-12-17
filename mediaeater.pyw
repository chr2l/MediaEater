"""MediaEater — édition rapide de vidéos, de photos et de fichiers audio : couper, rogner, compresser.

Usage : double-cliquez sur mediaeater.pyw une fois : MediaEater s'ajoute au clic droit de Windows
        (Ouvrir avec ➜ MediaEater, et « Éditer avec MediaEater » via Maj + clic droit).
Raccourcis :
  Espace            lecture / pause (dans la sélection ; avec le son pour un fichier audio)
  ← / →             -1 s / +1 s   (Maj : image par image, Ctrl : 10 s)
  I / O             début / fin de la sélection à la position actuelle
  Début / Fin       aller au début / à la fin de la vidéo ou du son
  R (ou C)          rogner (afficher le cadre)      Échap : annuler le rognage
  Ctrl+R            pivoter de 90° à droite         Ctrl+Maj+R : à gauche
  B                 rogner les bandes noires détectées
  1 … 9             choisir un format de cadre
  Ctrl+S            enregistrer une copie           Ctrl+Maj+S : remplacer l'original
  Ctrl+E            compresser pour envoyer (vidéo)
  Ctrl+O            ouvrir
Mises à jour : au lancement, MediaEater regarde s'il existe une nouvelle version sur GitHub
et propose de l'installer (désactivable dans le menu ⋯).
"""
import os
import re
import array
import atexit
import sys
import math
import tempfile
import time
import queue
import threading
import subprocess
import urllib.request
import tkinter as tk
import tkinter.font as tkfont
from tkinter import filedialog, messagebox

REQUIREMENTS = ["pillow>=10", "imageio-ffmpeg>=0.5"]  # garder en phase avec requirements.txt


def _install_deps():
    """Premier lancement sur un PC sans les modules : installation avec une fenêtre d'attente.
    ffmpeg est fourni par le paquet PyPI imageio-ffmpeg (pas de téléchargement depuis un autre site)."""
    import site
    import importlib
    py = os.path.join(os.path.dirname(sys.executable), "python.exe")
    cmd = [py if os.path.exists(py) else sys.executable, "-m", "pip", "install", "--user",
           "--disable-pip-version-check", "--quiet", *REQUIREMENTS]
    win = tk.Tk()
    win.title("MediaEater")
    win.resizable(False, False)
    tk.Label(win, text="Premier lancement : installation des modules nécessaires…\n"
                       "(Pillow et ffmpeg, une minute environ)", padx=28, pady=22, justify="left").pack()
    win.update_idletasks()
    win.geometry(f"+{(win.winfo_screenwidth() - win.winfo_reqwidth()) // 2}"
                 f"+{(win.winfo_screenheight() - win.winfo_reqheight()) // 3}")
    res = {}

    def run():
        try:
            res["r"] = subprocess.run(cmd, capture_output=True, text=True, errors="replace",
                                      creationflags=0x08000000 if os.name == "nt" else 0)
        except Exception as ex:
            res["err"] = str(ex)

    th = threading.Thread(target=run, daemon=True)
    th.start()

    def wait():
        if th.is_alive():
            win.after(200, wait)
        else:
            win.destroy()

    win.after(200, wait)
    win.mainloop()
    r = res.get("r")
    if r is not None and r.returncode == 0:
        sys.path.append(site.getusersitepackages())
        importlib.invalidate_caches()
        return
    detail = res.get("err") or ((r.stderr or r.stdout).strip()[-1200:] if r is not None else "")
    box = tk.Tk()
    box.withdraw()
    messagebox.showerror("MediaEater", "Impossible d'installer les modules nécessaires (Pillow, imageio-ffmpeg).\n\n"
                         "Vérifiez la connexion Internet, ou lancez dans un terminal :\n"
                         "  python -m pip install --user pillow imageio-ffmpeg\n\n" + detail, parent=box)
    sys.exit(1)


try:
    from PIL import Image, ImageTk, ImageOps, ImageEnhance, ImageSequence, ImageDraw
    import imageio_ffmpeg
except ImportError:
    _install_deps()
    from PIL import Image, ImageTk, ImageOps, ImageEnhance, ImageSequence, ImageDraw
    import imageio_ffmpeg

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
NOWIN = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW
APP_NAME = "MediaEater"
APP_VERSION = "1.1.0"  # à augmenter à chaque changement publié sur main : c'est ce que voit la mise à jour
UPDATE_URL = "https://raw.githubusercontent.com/chr2l/MediaEater/main/mediaeater.pyw"
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff", ".gif"}
VIDEO_EXT = {".mp4", ".mkv", ".mov", ".avi", ".wmv", ".webm", ".m4v", ".mpg", ".mpeg",
             ".ts", ".mts", ".m2ts", ".flv", ".3gp"}
AUDIO_EXT = {".mp3", ".wav", ".flac", ".ogg", ".oga", ".opus", ".m4a", ".aac", ".wma",
             ".aif", ".aiff", ".ac3", ".amr", ".mka"}
MEDIA_EXT = VIDEO_EXT | IMAGE_EXT | AUDIO_EXT
FILETYPES = [("Vidéos, photos et audio", " ".join("*" + e for e in sorted(MEDIA_EXT))),
             ("Tous les fichiers", "*.*")]
FORMATS = [("none", "Aucun", None), ("free", "Libre", None), ("orig", "Original", None),
           ("16:9", "16:9", 16 / 9), ("9:16", "9:16", 9 / 16), ("4:3", "4:3", 4 / 3),
           ("3:4", "3:4", 3 / 4), ("1:1", "1:1", 1.0), ("32:9", "32:9", 32 / 9)]
FORMAT_RATIO = {k: r for k, _l, r in FORMATS}

# Glyphes Segoe Fluent Icons / MDL2
IC_OPEN, IC_CROP, IC_ROTATE, IC_MUTE, IC_MORE = "", "", "", "", ""
IC_SAVE, IC_COPY, IC_PLAY, IC_PAUSE, IC_DOWN = "", "", "", "", ""
IC_CHECK, IC_INFO, IC_SEND, IC_WARN = "", "", "", ""
IC_AUDIO = "\ue8d6"  # note de musique


# ----------------------------------------------------------------- thème Windows
def _hex(rgb):
    return "#%02x%02x%02x" % tuple(rgb)


def _rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, t):
    a, b = _rgb(a), _rgb(b)
    return _hex(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


def read_theme():
    dark, accent = True, None
    try:
        import winreg
        k = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                           r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize")
        dark = winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 0
        k = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                           r"Software\Microsoft\Windows\CurrentVersion\Explorer\Accent")
        pal = winreg.QueryValueEx(k, "AccentPalette")[0]
        cols = [_hex(pal[i * 4:i * 4 + 3]) for i in range(8)]
        accent = cols[1] if dark else cols[4]
    except Exception:
        pass
    if dark:
        t = dict(win="#202020", bar="#2c2c2c", canvas="#1b1b1b", text="#ffffff", sub="#a7a7a7",
                 hover="#3a3a3a", pressed="#333333", selected="#383838", border="#3d3d3d",
                 track="#383838", disabled="#6d6d6d", toast="#2c2c2c", accent=accent or "#4cc2ff")
    else:
        t = dict(win="#f3f3f3", bar="#fbfbfb", canvas="#e9e9e9", text="#1b1b1b", sub="#616161",
                 hover="#ececec", pressed="#e2e2e2", selected="#e8e8e8", border="#e1e1e1",
                 track="#d6d6d6", disabled="#a3a3a3", toast="#ffffff", accent=accent or "#005fb8")
    r, g, b = _rgb(t["accent"])
    t["on_accent"] = "#000000" if (0.299 * r + 0.587 * g + 0.114 * b) > 150 else "#ffffff"
    t["accent_hover"] = mix(t["accent"], t["bar"], 0.12)
    t["accent_press"] = mix(t["accent"], t["bar"], 0.25)
    t["dark"] = dark
    return t


T = read_theme()
F = {}  # polices, créées après Tk()


def init_fonts(root):
    fam = set(tkfont.families(root))
    ui = "Segoe UI Variable Text" if "Segoe UI Variable Text" in fam else "Segoe UI"
    ic = "Segoe Fluent Icons" if "Segoe Fluent Icons" in fam else "Segoe MDL2 Assets"
    F["ui"] = tkfont.Font(root, family=ui, size=10)
    F["ui_b"] = tkfont.Font(root, family=ui, size=10, weight="bold")
    F["small"] = tkfont.Font(root, family=ui, size=9)
    F["time"] = tkfont.Font(root, family=ui, size=11)
    F["icon"] = tkfont.Font(root, family=ic, size=12)
    F["icon_s"] = tkfont.Font(root, family=ic, size=8)
    F["icon_xl"] = tkfont.Font(root, family=ic, size=40)
    F["big"] = tkfont.Font(root, family=ui, size=13)


def rrect(c, x0, y0, x1, y1, r, **kw):
    r = max(0, min(r, (x1 - x0) / 2, (y1 - y0) / 2))
    pts = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1,
           x1 - r, y1, x0 + r, y1, x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]
    return c.create_polygon(pts, smooth=True, **kw)


# ----------------------------------------------------------------- widgets Fluent
class Tooltip:
    def __init__(self, widget, text):
        self.w, self.text, self.tip, self.job = widget, text, None, None
        widget.bind("<Enter>", self._sched, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<ButtonPress>", self._hide, add="+")

    def _sched(self, _e):
        self.job = self.w.after(550, self._show)

    def _show(self):
        if self.tip:
            return
        x = self.w.winfo_rootx()
        y = self.w.winfo_rooty() + self.w.winfo_height() + 6
        self.tip = tk.Toplevel(self.w)
        self.tip.wm_overrideredirect(True)
        self.tip.configure(bg=T["border"])
        tk.Label(self.tip, text=self.text, bg=T["toast"], fg=T["text"], font=F["small"],
                 padx=8, pady=4).pack(padx=1, pady=1)
        self.tip.wm_geometry(f"+{x}+{y}")

    def _hide(self, _e=None):
        if self.job:
            self.w.after_cancel(self.job)
            self.job = None
        if self.tip:
            self.tip.destroy()
            self.tip = None


class FButton(tk.Canvas):
    """Bouton plat arrondi façon Windows 11 (icône Fluent + texte optionnel)."""

    def __init__(self, master, icon=None, text=None, command=None, kind="normal", tip=None,
                 chevron=False, h=34, bg=None):
        bg = bg or master.cget("bg")
        super().__init__(master, height=h, bg=bg, highlightthickness=0, bd=0, cursor="hand2")
        self.icon, self.text, self.command, self.kind, self.chevron = icon, text, command, kind, chevron
        self.h, self.hover, self.down, self.on, self.enabled = h, False, False, False, True
        self.bind("<Enter>", lambda e: self._set(hover=True))
        self.bind("<Leave>", lambda e: self._set(hover=False, down=False))
        self.bind("<ButtonPress-1>", lambda e: self._set(down=True))
        self.bind("<ButtonRelease-1>", self._release)
        if tip:
            Tooltip(self, tip)
        self._layout()

    def _release(self, e):
        fire = self.down and self.hover and self.enabled
        self._set(down=False)
        if fire and self.command:
            self.command()

    def _set(self, **kw):
        for k, v in kw.items():
            setattr(self, k, v)
        self._draw()

    def set_on(self, v):
        self._set(on=bool(v))

    def set_enabled(self, v):
        self.config(cursor="hand2" if v else "arrow")
        self._set(enabled=bool(v))

    def set_text(self, text):
        self.text = text
        self._layout()

    def _layout(self):
        iw = F["icon"].measure(self.icon) if self.icon else 0
        tw = F["ui"].measure(self.text) if self.text else 0
        cw = F["icon_s"].measure(IC_DOWN) + 6 if self.chevron else 0
        gap = 8 if (self.icon and self.text) else 0
        w = 12 + iw + gap + tw + cw + 12
        if self.icon and not self.text and not self.chevron:
            w = max(self.h + 2, iw + 20)
        self.w = w
        self.config(width=w)
        self._draw()

    def _draw(self):
        self.delete("all")
        w, h = self.w, self.h
        fg, icol, fill = T["text"], T["text"], None
        if self.kind == "accent":
            fill = T["accent_press"] if self.down else T["accent_hover"] if self.hover else T["accent"]
            fg = icol = T["on_accent"]
            if not self.enabled:
                fill, fg, icol = T["selected"], T["disabled"], T["disabled"]
        else:
            if self.on:
                fill, icol, fg = T["selected"], T["accent"], T["accent"]
            if self.hover and self.enabled:
                fill = T["pressed"] if self.down else T["hover"]
            if not self.enabled:
                fg = icol = T["disabled"]
        if fill:
            rrect(self, 1, 1, w - 1, h - 1, 6, fill=fill, outline="")
        if self.on and self.kind != "accent":
            self.create_line(w / 2 - 7, h - 2, w / 2 + 7, h - 2, fill=T["accent"], width=3, capstyle="round")
        iw = F["icon"].measure(self.icon) if self.icon else 0
        tw = F["ui"].measure(self.text) if self.text else 0
        cw = F["icon_s"].measure(IC_DOWN) + 6 if self.chevron else 0
        gap = 8 if (self.icon and self.text) else 0
        x = (w - (iw + gap + tw + cw)) / 2
        y = h / 2
        if self.icon:
            self.create_text(x, y + 1, text=self.icon, font=F["icon"], fill=icol, anchor="w")
            x += iw + gap
        if self.text:
            self.create_text(x, y, text=self.text, font=F["ui_b"] if self.kind == "accent" else F["ui"],
                             fill=fg, anchor="w")
            x += tw
        if self.chevron:
            self.create_text(x + 6, y + 1, text=IC_DOWN, font=F["icon_s"], fill=fg, anchor="w")


class FormatItem(tk.Canvas):
    """Ligne du panneau des formats : mini-aperçu du rapport + libellé + raccourci."""

    def __init__(self, master, key, label, ratio, shortcut, command):
        bg = master.cget("bg")
        super().__init__(master, height=36, bg=bg, highlightthickness=0, bd=0, cursor="hand2")
        self.key, self.label, self.ratio, self.shortcut, self.command = key, label, ratio, shortcut, command
        self.on = self.hover = False
        self.bind("<Configure>", lambda e: self._draw())
        self.bind("<Enter>", lambda e: self._set(hover=True))
        self.bind("<Leave>", lambda e: self._set(hover=False))
        self.bind("<ButtonRelease-1>", lambda e: self.command())

    def _set(self, **kw):
        for k, v in kw.items():
            setattr(self, k, v)
        self._draw()

    def set_on(self, v):
        if self.on != bool(v):
            self._set(on=bool(v))

    def _draw(self):
        self.delete("all")
        w, h = self.winfo_width(), 36
        if self.on or self.hover:
            rrect(self, 1, 1, w - 1, h - 1, 6, fill=T["selected"] if self.on else T["hover"], outline="")
        if self.on:
            rrect(self, 3, 11, 6, h - 11, 2, fill=T["accent"], outline="")
        col = T["accent"] if self.on else T["text"]
        cx, cy = 30, h / 2
        if self.key == "none":
            self.create_oval(cx - 8, cy - 8, cx + 8, cy + 8, outline=col, width=1.5)
            self.create_line(cx - 5.5, cy + 5.5, cx + 5.5, cy - 5.5, fill=col, width=1.5)
        elif self.key == "free":
            self.create_rectangle(cx - 11, cy - 7, cx + 11, cy + 7, outline=col, width=1.5, dash=(3, 2))
        elif self.key == "orig":
            self.create_rectangle(cx - 11, cy - 8, cx + 11, cy + 8, outline=col, width=1.5)
            self.create_line(cx - 8, cy + 5, cx - 2, cy - 1, cx + 2, cy + 3, cx + 5, cy, cx + 8, cy + 5,
                             fill=col, width=1.5, joinstyle="round")
        else:
            r = self.ratio
            bw, bh = (24, 24 / r) if r >= 24 / 16 else (16 * r, 16)
            self.create_rectangle(cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2, outline=col, width=1.5)
        self.create_text(56, cy, text=self.label, anchor="w", font=F["ui"], fill=col)
        self.create_text(w - 12, cy, text=self.shortcut, anchor="e", font=F["small"], fill=T["disabled"])


# ----------------------------------------------------------------- intégration Windows (clic droit)
SHELL_VERSION = "4"
LAUNCHER_CS = r"""
using System; using System.Diagnostics; using System.Reflection; using System.Text; using System.Windows.Forms;
[assembly: AssemblyTitle("MediaEater")] [assembly: AssemblyProduct("MediaEater")]
[assembly: AssemblyDescription("MediaEater")] [assembly: AssemblyFileVersion("1.0.0.0")]
static class L {
  [STAThread] static void Main(string[] a) {
    var sb = new StringBuilder("\"@SCRIPT@\"");
    foreach (var x in a) sb.Append(" \"").Append(x.Replace("\"", "")).Append('"');
    try { var p = new ProcessStartInfo(@"@PYW@", sb.ToString()); p.UseShellExecute = false; Process.Start(p); }
    catch (Exception e) { MessageBox.Show("Impossible de lancer MediaEater (Python introuvable ?)\n\n" + e.Message, "MediaEater"); }
  }
}
"""


def _shell_paths():
    here = os.path.dirname(os.path.abspath(__file__))
    pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    if not os.path.exists(pyw):
        pyw = sys.executable
    return here, os.path.abspath(__file__), pyw, os.path.join(here, "MediaEater.exe"), os.path.join(here, "mediaeater.ico")


def _reg_set(path, values):
    import winreg
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, "Software\\Classes\\" + path, 0, winreg.KEY_SET_VALUE) as k:
        for name, val in values.items():
            winreg.SetValueEx(k, name, 0, winreg.REG_SZ, val)


def _reg_get(path, name=""):
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Software\\Classes\\" + path) as k:
            return winreg.QueryValueEx(k, name)[0]
    except OSError:
        return None


def _reg_deltree(path):
    import winreg
    full = "Software\\Classes\\" + path
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, full, 0, winreg.KEY_ALL_ACCESS) as k:
            while True:
                try:
                    sub = winreg.EnumKey(k, 0)
                except OSError:
                    break
                _reg_deltree(path + "\\" + sub)
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, full)
    except OSError:
        pass


def _reg_delvalue(path, name):
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Software\\Classes\\" + path, 0, winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k, name)
    except OSError:
        pass


def _shell_notify():
    try:
        import ctypes
        ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)
    except Exception:
        pass


def shell_opted_out():
    """Vrai si l'utilisateur a retiré MediaEater du clic droit : on ne le réinstalle plus tout seul."""
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\MediaEater") as k:
            return winreg.QueryValueEx(k, "SansClicDroit")[0] == "1"
    except OSError:
        return False


def pref_get(name, default=""):
    """Réglage de MediaEater (HKCU\\Software\\MediaEater) ; hors Windows, valeur par défaut."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\MediaEater") as k:
            return winreg.QueryValueEx(k, name)[0]
    except (OSError, ImportError):
        return default


def pref_set(name, value):
    try:
        import winreg
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, r"Software\MediaEater", 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, name, 0, winreg.REG_SZ, value)
    except (OSError, ImportError):
        pass


def set_shell_opt_out(v):
    import winreg
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, r"Software\MediaEater", 0, winreg.KEY_SET_VALUE) as k:
        winreg.SetValueEx(k, "SansClicDroit", 0, winreg.REG_SZ, "1" if v else "0")


def shell_installed():
    here, script, pyw, exe, ico = _shell_paths()
    return (_reg_get("MediaEater.Fichier", "MediaEaterVersion") == SHELL_VERSION
            and _reg_get("MediaEater.Fichier", "MediaEaterScript") == script
            and os.path.exists(exe))


def install_shell():
    """Ajoute MediaEater au clic droit (Ouvrir avec + menu classique). HKCU uniquement, sans admin."""
    here, script, pyw, exe, ico = _shell_paths()
    csc = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), r"Microsoft.NET\Framework64\v4.0.30319\csc.exe")
    if os.path.exists(csc):  # lanceur : nom + icône propres dans Windows
        tmp = tempfile.mkdtemp(prefix="mediaeater_")
        src = os.path.join(tmp, "MediaEater.cs")
        with open(src, "w", encoding="utf-8") as f:
            f.write(LAUNCHER_CS.replace("@SCRIPT@", script.replace("\\", "\\\\")).replace("@PYW@", pyw))
        subprocess.run([csc, "/nologo", "/target:winexe", "/optimize", f"/out:{exe}", f"/win32icon:{ico}",
                        "/reference:System.Windows.Forms.dll", src], capture_output=True, creationflags=NOWIN)
        try:
            os.remove(src)
            os.rmdir(tmp)
        except OSError:
            pass
    if os.path.exists(exe):
        cmd, icon = f'"{exe}" "%1"', f'"{exe}",0'
    else:
        cmd, icon = f'"{pyw}" "{script}" "%1"', ico
    # anciennes versions
    for t in ("video", "image"):
        _reg_deltree(rf"SystemFileAssociations\{t}\shell\DecoupeVideo")
    _reg_deltree("DecoupeVideo.Fichier")
    exts = sorted(MEDIA_EXT)
    for x in exts:
        _reg_delvalue(rf"{x}\OpenWithProgids", "DecoupeVideo.Fichier")
    # menu classique (Maj + clic droit)
    for t in ("video", "image", "audio"):
        _reg_set(rf"SystemFileAssociations\{t}\shell\MediaEater", {"": "Éditer avec MediaEater", "Icon": icon})
        _reg_set(rf"SystemFileAssociations\{t}\shell\MediaEater\command", {"": cmd})
    # Ouvrir avec (visible dans le menu Windows 11)
    _reg_set("MediaEater.Fichier", {"": "MediaEater", "FriendlyTypeName": "MediaEater",
                                    "MediaEaterVersion": SHELL_VERSION, "MediaEaterScript": script})
    _reg_set(r"MediaEater.Fichier\DefaultIcon", {"": icon})
    _reg_set(r"MediaEater.Fichier\shell\open", {"FriendlyAppName": "MediaEater"})
    _reg_set(r"MediaEater.Fichier\shell\open\command", {"": cmd})
    _reg_set(r"Applications\MediaEater.exe", {"FriendlyAppName": "MediaEater"})
    _reg_set(r"Applications\MediaEater.exe\DefaultIcon", {"": icon})
    _reg_set(r"Applications\MediaEater.exe\shell\open\command", {"": cmd})
    for x in exts:
        _reg_set(rf"{x}\OpenWithProgids", {"MediaEater.Fichier": ""})
        _reg_set(r"Applications\MediaEater.exe\SupportedTypes", {x: ""})
    _shell_notify()


def uninstall_shell():
    for t in ("video", "image", "audio"):
        for n in ("MediaEater", "DecoupeVideo"):
            _reg_deltree(rf"SystemFileAssociations\{t}\shell\{n}")
    for n in ("MediaEater", "DecoupeVideo"):
        _reg_deltree(f"{n}.Fichier")
        for x in MEDIA_EXT:
            _reg_delvalue(rf"{x}\OpenWithProgids", f"{n}.Fichier")
    _reg_deltree(r"Applications\MediaEater.exe")
    _shell_notify()


# ----------------------------------------------------------------- ffmpeg
def tfmt(t):
    t = max(0.0, t)
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:04.1f}" if h >= 1 else f"{int(m)}:{s:04.1f}"


def probe(path):
    r = subprocess.run([FFMPEG, "-hide_banner", "-i", path], capture_output=True,
                       text=True, encoding="utf-8", errors="replace", creationflags=NOWIN)
    err = r.stderr
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", err)
    # une pochette d'album (« attached pic ») n'est pas une vraie piste vidéo
    v = next((x for line in err.splitlines() if "attached pic" not in line
              for x in [re.search(r"Stream #.*?Video:.*?, (\d{2,5})x(\d{2,5})[ ,\[]", line)] if x), None)
    a = next((line for line in err.splitlines() if re.search(r"Stream #.*?Audio:", line)), None)
    if not m or not (v or a):
        raise ValueError("Ce fichier ne semble pas être une vidéo ni un fichier audio lisible.")
    dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    kbps = int(br.group(1)) if (br := re.search(r"bitrate:\s*(\d+) kb/s", err)) else 0
    if not v:
        if dur <= 0:
            raise ValueError("Ce fichier audio semble vide.")
        codec = re.search(r"Audio: (\w+)", a)
        hz = re.search(r"(\d+) Hz", a)
        ch = re.search(r"\d+ Hz, ([^,]+)", a)
        return {"duration": dur, "w": 0, "h": 0, "fps": 25.0, "audio": True, "image": False,
                "audio_only": True, "kbps": kbps, "codec": codec.group(1) if codec else "",
                "hz": int(hz.group(1)) if hz else 0, "channels": ch.group(1).strip() if ch else ""}
    w, h = int(v.group(1)), int(v.group(2))
    rot = re.search(r"rotation of (-?\d+(?:\.\d+)?) degrees", err) or \
        re.search(r"rotate\s*:\s*(-?\d+)", err)
    if rot and round(abs(float(rot.group(1)))) % 180 == 90:
        w, h = h, w
    f = re.search(r"(\d+(?:\.\d+)?) fps", err)
    return {"duration": dur, "w": w, "h": h, "fps": (float(f.group(1)) if f else 25.0) or 25.0,
            "audio": a is not None, "image": False, "kbps": kbps}


def rot_filter(rot):
    """Filtres ffmpeg pour pivoter de rot degrés dans le sens des aiguilles d'une montre."""
    return {90: ["transpose=1"], 180: ["hflip", "vflip"], 270: ["transpose=2"]}.get(rot % 360, [])


def grab_frame(path, t, w, h, rot=0):
    vf = ",".join(rot_filter(rot) + [f"scale={w}:{h}"])
    for tt in (t, max(0.0, t - 0.5), max(0.0, t - 2)):
        cmd = [FFMPEG, "-v", "error", "-ss", f"{tt:.3f}", "-i", path, "-frames:v", "1",
               "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
        out = subprocess.run(cmd, capture_output=True, creationflags=NOWIN).stdout
        if len(out) >= w * h * 3:
            return Image.frombytes("RGB", (w, h), out[: w * h * 3])
    return None


BLACK_LIMIT = 24  # niveau (0-255) en dessous duquel un pixel compte comme noir


def detect_borders_video(path, dur, rot=0):
    """Bandes noires d'une vidéo (ffmpeg cropdetect sur 5 moments) : (x, y, w, h) ou None.
    On garde l'union des zones utiles, pour ne pas couper une scène plus large que les autres."""
    box = None
    for i in range(5):
        t = dur * (i + 0.5) / 5
        vf = ",".join(rot_filter(rot) + [f"cropdetect=limit={BLACK_LIMIT}:round=2:reset=0"])
        r = subprocess.run([FFMPEG, "-hide_banner", "-ss", f"{t:.3f}", "-i", path, "-frames:v", "12",
                            "-an", "-vf", vf, "-f", "null", "-"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", creationflags=NOWIN)
        m = re.findall(r"crop=(\d+):(\d+):(\d+):(\d+)", r.stderr)
        if not m:
            continue
        w, h, x, y = map(int, m[-1])
        if w <= 0 or h <= 0:
            continue
        b = (x, y, x + w, y + h)
        box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3]))
    return None if box is None else (box[0], box[1], box[2] - box[0], box[3] - box[1])


def detect_borders_image(img):
    """Bandes noires d'une photo : (x, y, w, h) de la zone utile, ou None."""
    bbox = img.convert("L").point(lambda v: 255 if v > BLACK_LIMIT else 0).getbbox()
    return None if not bbox else (bbox[0], bbox[1], bbox[2] - bbox[0], bbox[3] - bbox[1])


class Player:
    """Lecture (sans le son) à vitesse réelle via ffmpeg -> images RGB."""
    FPS = 25

    def __init__(self, path, t0, w, h, out_q, rot=0):
        self.t0, self.w, self.h, self.q = t0, w, h, out_q
        self.stopped = False
        vf = ",".join(rot_filter(rot) + [f"fps={self.FPS}", f"scale={w}:{h}"])
        cmd = [FFMPEG, "-v", "error", "-re", "-ss", f"{t0:.3f}", "-i", path, "-an",
               "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
        self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                     creationflags=NOWIN, bufsize=w * h * 3)
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        size, i = self.w * self.h * 3, 0
        while not self.stopped:
            buf = self.proc.stdout.read(size)
            if not buf or len(buf) < size:
                break
            self.q.put(("frame", Image.frombytes("RGB", (self.w, self.h), buf), self.t0 + i / self.FPS, self))
            i += 1
        if not self.stopped:
            self.q.put(("eof", None, None, self))

    def stop(self):
        self.stopped = True
        try:
            self.proc.kill()
        except Exception:
            pass


# ----------------------------------------------------------------- audio
def audio_peaks(path, dur, n=2000):
    """Enveloppe du son : (jusqu'à n valeurs entre 0 et 1, durée réelle décodée en secondes).
    La durée annoncée par ffmpeg n'est qu'une estimation pour certains MP3 : on la corrige ici."""
    rate = int(min(8000, max(100, 3_000_000 / max(dur, 1))))  # ~3 millions d'échantillons au plus
    out = subprocess.run([FFMPEG, "-v", "error", "-i", path, "-map", "0:a:0", "-ac", "1", "-ar", str(rate),
                          "-f", "s16le", "-acodec", "pcm_s16le", "-"], capture_output=True,
                         creationflags=NOWIN).stdout
    data = array.array("h")
    data.frombytes(out[: len(out) // 2 * 2])
    if sys.byteorder == "big":
        data.byteswap()
    if not data:
        return [], 0.0
    real = len(data) / rate
    n = min(n, len(data))
    step = len(data) / n
    peaks = []
    for i in range(n):
        seg = data[int(i * step): max(int((i + 1) * step), int(i * step) + 1)]
        peaks.append(max(max(seg), -min(seg)) / 32768)
    top = max(peaks) or 1.0
    return [p / top for p in peaks], real


def wave_image(peaks, w, h, fg, bg):
    """Forme d'onde (miroir haut / bas) dessinée dans une image w × h."""
    img = Image.new("RGB", (max(1, w), max(1, h)), bg)
    if not peaks:
        return img
    d, n, mid = ImageDraw.Draw(img), len(peaks), (h - 1) / 2
    for x in range(w):
        i0 = x * n // w
        p = max(peaks[i0:max(i0 + 1, (x + 1) * n // w)])
        half = max(0.5, p * (h / 2 - 1))
        d.line([(x, mid - half), (x, mid + half)], fill=fg)
    return img


def prepare_wav(path):
    """Copie WAV temporaire du son, pour l'écouter avec le lecteur intégré de Windows (MCI)."""
    fd, wav = tempfile.mkstemp(prefix="mediaeater_", suffix=".wav")
    os.close(fd)
    r = subprocess.run([FFMPEG, "-y", "-v", "error", "-i", path, "-map", "0:a:0", "-ac", "2", "-ar", "44100",
                        "-c:a", "pcm_s16le", wav], capture_output=True, creationflags=NOWIN)
    if r.returncode != 0 or os.path.getsize(wav) <= 44:
        try:
            os.remove(wav)
        except OSError:
            pass
        return None
    return wav


def _mci(cmd):
    import ctypes
    winmm = ctypes.windll.winmm
    err = winmm.mciSendStringW(cmd, None, 0, None)
    if err:
        buf = ctypes.create_unicode_buffer(256)
        winmm.mciGetErrorStringW(err, buf, 256)
        raise RuntimeError(buf.value or f"erreur MCI {err}")


class AudioPlayer:
    """Lecture d'un fichier audio, avec le son sous Windows (MCI, sans dépendance).
    La position affichée suit l'horloge ; sans WAV prêt (ou hors Windows), la lecture est muette."""
    _count = 0

    def __init__(self, wav, t0, until, dur, out_q):
        self.t0, self.q, self.stopped, self.alias, self.error = t0, out_q, False, None, None
        self.end = dur if until is None else min(until, dur)
        if wav and os.name == "nt" and self.end - t0 > 0.02:
            AudioPlayer._count += 1
            alias = f"mediaeater{AudioPlayer._count}"
            try:
                _mci(f'open "{wav}" type waveaudio alias {alias}')
                self.alias = alias
                _mci(f"set {alias} time format milliseconds")
                to = f" to {int(self.end * 1000)}" if until is not None and until < dur - 0.05 else ""
                _mci(f"play {alias} from {int(t0 * 1000)}{to}")
            except Exception as ex:
                self.error = str(ex)
                self._close()
        self.start = time.perf_counter()
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        while not self.stopped:
            t = self.t0 + time.perf_counter() - self.start
            if t >= self.end:
                self.q.put(("frame", None, self.end, self))
                self.q.put(("eof", None, None, self))
                return
            self.q.put(("frame", None, t, self))
            time.sleep(0.03)

    def _close(self):
        if self.alias:
            alias, self.alias = self.alias, None
            for cmd in (f"stop {alias}", f"close {alias}"):
                try:
                    _mci(cmd)
                except Exception:
                    pass

    def stop(self):
        self.stopped = True
        self._close()


def replace_file(src, dst):
    for _ in range(20):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            time.sleep(0.15)
    os.replace(src, dst)


def copy_name(path, ext):
    folder, name = os.path.split(os.path.splitext(path)[0])
    out, n = os.path.join(folder, f"{name}_copie{ext}"), 2
    while os.path.exists(out):
        out, n = os.path.join(folder, f"{name}_copie{n}{ext}"), n + 1
    return out


# ----------------------------------------------------------------- mises à jour
def version_tuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", v)[:3])


def fetch_latest(timeout=8):
    """Lit la dernière version publiée (le script sur la branche main du dépôt GitHub).
    Renvoie (version, contenu) ; le contenu est vérifié avant d'être proposé."""
    req = urllib.request.Request(UPDATE_URL, headers={"User-Agent": f"MediaEater/{APP_VERSION}",
                                                      "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read(5_000_000)
    text = data.decode("utf-8")
    m = re.search(r'^APP_VERSION = "(\d+(?:\.\d+)*)"', text, re.M)
    if not m or "class App" not in text:
        raise ValueError("la version publiée est illisible")
    compile(text, "mediaeater.pyw", "exec")  # fichier complet et valide
    return m.group(1), data


def is_git_checkout():
    return os.path.isdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".git"))


def install_update(data):
    """Remplace mediaeater.pyw par la nouvelle version (écriture à côté puis échange)."""
    script = os.path.abspath(__file__)
    tmp = script + ".maj"
    with open(tmp, "wb") as f:
        f.write(data)
    try:
        replace_file(tmp, script)
    except Exception:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def relaunch(path=None):
    """Relance MediaEater (nouvelle version), avec le fichier ouvert s'il y en a un."""
    pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    if not os.path.exists(pyw):
        pyw = sys.executable
    subprocess.Popen([pyw, os.path.abspath(__file__)] + ([path] if path else []))


# ----------------------------------------------------------------- application
class App:
    MARGIN = 28
    TPAD = 16  # marge horizontale de la frise

    def __init__(self, root, path=None):
        self.root = root
        self.path = self.info = self.photo = None
        self.pos = self.a = self.b = 0.0
        self.crop = None
        self.crop_on = False
        self.fmt = "none"
        self.tk_full = self.tk_dim = self._dim_src = None
        self.mute = False
        self.precise = tk.BooleanVar(value=False)
        self.player = None
        self.play_until = None
        self.q = queue.Queue()
        self.img = None
        self._dim = (None, None)
        self.disp = (0, 0, 1, 1, 1.0)
        self._seek_req = None
        self._seek_evt = threading.Event()
        self._drag = None
        self._tdrag = None
        self.thumbs = []
        self._strip = None
        self.toast = None
        self._toast_id = 0
        self.exporting = False
        self.cdialog = None  # fenêtre Compresser ouverte
        self.rot = 0  # rotation demandée (0, 90, 180, 270, sens horaire)
        self.borders = None  # zone utile hors bandes noires (x, y, w, h), si détectée
        self.wave = None  # forme d'onde d'un fichier audio (liste de pics entre 0 et 1)
        self.wav = None  # copie WAV temporaire pour écouter un fichier audio (Windows)
        self.wav_failed = False
        self._pending_play = None  # lecture demandée avant que le son soit prêt
        self._load_id = 0
        self.tk_wave = None
        self.update_avail = None  # (version, contenu) d'une nouvelle version trouvée
        self.checking = False
        self.auto_update = tk.BooleanVar(value=pref_get("SansMaj", "0") != "1")
        atexit.register(self._drop_wav)

        root.title(APP_NAME)
        root.configure(bg=T["win"])
        root.geometry("1120x760")
        root.minsize(860, 600)
        self._build()
        self._bind_keys()
        threading.Thread(target=self._seek_worker, daemon=True).start()
        root.after(15, self._poll)
        self._set_mode(None)
        if path:
            root.after(60, lambda: self.load(path))

    # ------------------------------------------------------------ interface
    def _build(self):
        bar = tk.Frame(self.root, bg=T["bar"], height=52)
        bar.pack(fill="x")
        bar.pack_propagate(False)
        tk.Frame(self.root, bg=T["border"], height=1).pack(fill="x")
        inner = tk.Frame(bar, bg=T["bar"])
        inner.pack(fill="both", expand=True, padx=8, pady=9)

        self.btn_open = FButton(inner, IC_OPEN, "Ouvrir", tip="Ctrl+O", command=self.open_dialog)
        self.btn_open.pack(side="left")
        self.btn_rot = FButton(inner, IC_ROTATE, "Pivoter", tip="Pivoter de 90° à droite  (Ctrl+R, Ctrl+Maj+R : à gauche)",
                               command=lambda: self.rotate(90))
        self.btn_mute = FButton(inner, IC_MUTE, "Sans le son", tip="Retirer la piste audio", command=self.toggle_mute)

        self.btn_more = FButton(inner, IC_MORE, tip="Plus d'options", command=self._more_menu)
        self.btn_more.pack(side="right")
        self.btn_copy = FButton(inner, IC_COPY, "Enregistrer une copie", kind="accent",
                                tip="Ctrl+S", command=lambda: self.save(False))
        self.btn_copy.pack(side="right", padx=(6, 6))
        self.btn_over = FButton(inner, IC_SAVE, "Remplacer l'original", tip="Ctrl+Maj+S",
                                command=lambda: self.save(True))
        self.btn_over.pack(side="right")
        self.btn_comp = FButton(inner, IC_SEND, "Compresser", tip="Compresser pour envoyer  (Ctrl+E)",
                                command=self.compress_dialog)
        self.sep2 = tk.Frame(inner, bg=T["border"], width=1, height=22)

        # zone centrale : aperçu + panneau des formats
        self.mid = tk.Frame(self.root, bg=T["canvas"])
        self.mid.pack(fill="both", expand=True)
        self.side = tk.Frame(self.mid, bg=T["bar"], width=184)
        self.side.pack_propagate(False)
        self.sidesep = tk.Frame(self.mid, bg=T["border"], width=1)
        tk.Label(self.side, text="Rogner", bg=T["bar"], fg=T["text"], font=F["ui_b"]).pack(
            anchor="w", padx=18, pady=(16, 8))
        self.fmt_items = {}
        for i, (key, label, r) in enumerate(FORMATS):
            it = FormatItem(self.side, key, label, r, str(i + 1), command=lambda k=key: self.set_format(k))
            it.pack(fill="x", padx=8, pady=1)
            self.fmt_items[key] = it
        self.lbl_cropinfo = tk.Label(self.side, text="", bg=T["bar"], fg=T["sub"], font=F["small"],
                                     justify="left", anchor="w", wraplength=150)
        self.lbl_cropinfo.pack(fill="x", padx=18, pady=(12, 0))
        self.btn_borders = FButton(self.side, IC_CROP, "Bandes noires", bg=T["bar"],
                                   tip="Rogner les bandes noires détectées  (B)", command=self.apply_borders)

        self.canvas = tk.Canvas(self.mid, bg=T["canvas"], highlightthickness=0)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.tk_region = tk.PhotoImage(master=self.root)
        self.canvas.bind("<Configure>", lambda e: self._on_resize())
        self.canvas.bind("<ButtonPress-1>", self._c_press)
        self.canvas.bind("<B1-Motion>", self._c_drag)
        self.canvas.bind("<ButtonRelease-1>", self._c_release)
        self.canvas.bind("<Motion>", self._c_hover)

        # panneau vidéo
        self.bottom = tk.Frame(self.root, bg=T["bar"])
        self.bsep = tk.Frame(self.root, bg=T["border"], height=1)
        row = tk.Frame(self.bottom, bg=T["bar"])
        row.pack(fill="x", padx=12, pady=10)
        self.btn_play = FButton(row, IC_PLAY, tip="Lecture / pause  (Espace)", h=44, command=self.toggle_play)
        self.btn_play.pack(side="left", padx=(0, 6))
        info = tk.Frame(row, bg=T["bar"])
        info.pack(side="right", padx=(10, 0))
        self.lbl_time = tk.Label(info, text="", bg=T["bar"], fg=T["text"], font=F["time"], anchor="e")
        self.lbl_time.pack(fill="x")
        self.lbl_sel = tk.Label(info, text="", bg=T["bar"], fg=T["sub"], font=F["small"], anchor="e")
        self.lbl_sel.pack(fill="x")
        self.trim = tk.Canvas(row, height=64, bg=T["bar"], highlightthickness=0, cursor="hand2")
        self.trim.pack(side="left", fill="x", expand=True)
        self.trim.bind("<Configure>", lambda e: (setattr(self, "_strip", None), self._draw_trim()))
        self.trim.bind("<ButtonPress-1>", self._t_press)
        self.trim.bind("<B1-Motion>", self._t_drag)
        self.trim.bind("<ButtonRelease-1>", lambda e: setattr(self, "_tdrag", None))

    def _set_mode(self, kind):
        """kind : None (rien d'ouvert), 'video', 'image' ou 'audio'."""
        for w in (self.bottom, self.bsep, self.btn_rot, self.btn_mute, self.btn_comp, self.sep2, self.side, self.sidesep):
            w.pack_forget()
        if kind in ("video", "image"):
            self.btn_rot.pack(side="left", padx=(4, 0))
            self.side.pack(side="right", fill="y", before=self.canvas)
            self.sidesep.pack(side="right", fill="y", before=self.canvas)
        if kind in ("video", "audio"):
            self.bottom.pack(fill="x", side="bottom", before=self.mid)
            self.bsep.pack(fill="x", side="bottom", before=self.mid)
        if kind == "video":
            self.btn_mute.pack(side="left", padx=(4, 0))
            self.sep2.pack(side="right", padx=8)
            self.btn_comp.pack(side="right")
        for b in (self.btn_over, self.btn_copy):
            b.set_enabled(kind is not None)

    def _bind_keys(self):
        r = self.root

        def k(fn):
            def h(e):
                fn()
                return "break"
            return h

        fstep = lambda: 1.0 / (self.info["fps"] if self.info else 25)
        r.bind("<space>", k(self.toggle_play))
        r.bind("<Left>", k(lambda: self.seek(self.pos - 1)))
        r.bind("<Right>", k(lambda: self.seek(self.pos + 1)))
        r.bind("<Shift-Left>", k(lambda: self.seek(self.pos - fstep())))
        r.bind("<Shift-Right>", k(lambda: self.seek(self.pos + fstep())))
        r.bind("<Control-Left>", k(lambda: self.seek(self.pos - 10)))
        r.bind("<Control-Right>", k(lambda: self.seek(self.pos + 10)))
        r.bind("<Home>", k(lambda: self.seek(0)))
        r.bind("<End>", k(lambda: self.seek(self.info["duration"] if self.info else 0)))
        for key in "iI":
            r.bind(key, k(self.set_a))
        for key in "oO":
            r.bind(key, k(self.set_b))
        for key in "bB":
            r.bind(key, k(self.apply_borders))
        for key in "rRcC":
            r.bind(key, k(self.toggle_crop))
        for i, (fk, _l, _r) in enumerate(FORMATS):
            r.bind(str(i + 1), k(lambda fk=fk: self.set_format(fk)))
        r.bind("<Escape>", k(lambda: self.set_format("none")))

        def rot_key(e):
            self.rotate(-90 if e.state & 0x0001 else 90)  # Maj : à gauche
            return "break"
        r.bind("<Control-r>", rot_key)
        r.bind("<Control-R>", rot_key)
        # Verr. Maj donne aussi des majuscules : seule la touche Maj décide de « Remplacer l'original »
        for key in "oO":
            r.bind(f"<Control-{key}>", k(self.open_dialog))
        for key in "eE":
            r.bind(f"<Control-{key}>", k(self.compress_dialog))

        def save_key(e):
            self.save(bool(e.state & 0x0001))  # 0x0001 = Maj
            return "break"
        r.bind("<Control-s>", save_key)
        r.bind("<Control-S>", save_key)

    # ------------------------------------------------------------ menus
    def _popup(self, menu, btn):
        menu.tk_popup(btn.winfo_rootx(), btn.winfo_rooty() + btn.winfo_height() + 2)

    def _menu(self):
        return tk.Menu(self.root, tearoff=0, bg=T["toast"], fg=T["text"], activebackground=T["hover"],
                       activeforeground=T["text"], selectcolor=T["accent"], font=F["ui"], bd=0)

    def _more_menu(self):
        m = self._menu()
        m.add_command(label="Ouvrir…    Ctrl+O", command=self.open_dialog)
        m.add_separator()
        if not self._is_audio():
            m.add_checkbutton(label="Coupe vidéo précise (ré-encodage, plus lent)", variable=self.precise)
            m.add_separator()
        m.add_command(label="Raccourcis clavier", command=lambda: messagebox.showinfo(
            APP_NAME, __doc__.split("Raccourcis :")[1].split("Mises à jour :")[0]))
        m.add_separator()
        if self.update_avail:
            m.add_command(label=f"Mettre à jour vers la version {self.update_avail[0]}", command=self.apply_update)
        else:
            m.add_command(label=f"Rechercher les mises à jour  (version {APP_VERSION})",
                          command=lambda: self.check_updates(auto=False))
        m.add_checkbutton(label="Vérifier les mises à jour au lancement", variable=self.auto_update,
                          command=lambda: pref_set("SansMaj", "0" if self.auto_update.get() else "1"))
        m.add_separator()
        if os.name == "nt":
            if shell_installed():
                m.add_command(label="Retirer MediaEater du clic droit Windows", command=self._uninstall)
            else:
                m.add_command(label="Ajouter MediaEater au clic droit Windows", command=self._install)
        self._popup(m, self.btn_more)

    def on_drop(self, files):
        ok = [f for f in files if os.path.splitext(f)[1].lower() in MEDIA_EXT]
        if not ok:
            self.show_toast("Format non pris en charge", icon=IC_INFO)
        elif self.exporting:
            self.show_toast("Attendez la fin de l'enregistrement en cours", icon=IC_INFO)
        elif self.cdialog is not None and self.cdialog.winfo_exists():
            self.cdialog.lift()
            self.show_toast("Fermez d'abord la fenêtre Compresser", icon=IC_INFO)
        else:
            self.load(ok[0])
            self.root.lift()

    # ------------------------------------------------------------ mises à jour
    def check_updates(self, auto=True):
        """Cherche une nouvelle version en arrière-plan (auto : au lancement, en silence si rien)."""
        if self.checking:
            return
        self.checking = True
        if not auto:
            self.show_toast("Recherche des mises à jour…", icon=IC_INFO, ms=0)

        def work():
            try:
                self.q.put(("update", fetch_latest(), None, auto))
            except Exception as ex:
                self.q.put(("update", None, str(ex), auto))

        threading.Thread(target=work, daemon=True).start()

    def _update_checked(self, found, err, auto):
        self.checking = False
        if not found:
            if not auto:
                self.show_toast(f"Impossible de vérifier les mises à jour : {err}", icon=IC_WARN, ms=7000)
            return
        ver, data = found
        if version_tuple(ver) <= version_tuple(APP_VERSION):
            if not auto:
                self.show_toast(f"MediaEater est à jour (version {APP_VERSION})", ms=4000)
            return
        self.update_avail = (ver, data)
        if auto and pref_get("MajIgnoree") == ver:
            return  # déjà refusée : reste proposée dans le menu ⋯
        if self.exporting:
            self.show_toast(f"Nouvelle version {ver} disponible", icon=IC_INFO, ms=10000,
                            action=("Mettre à jour", self.apply_update))
            return
        if not auto:
            self.hide_toast()
        if messagebox.askyesno(APP_NAME, f"Une nouvelle version de MediaEater est disponible : {ver}\n"
                                         f"(vous avez la version {APP_VERSION}).\n\n"
                                         "Mettre à jour maintenant ? MediaEater redémarre et rouvre le fichier en cours ; "
                                         "la sélection et le cadre non enregistrés sont perdus."):
            self.apply_update()
        else:
            pref_set("MajIgnoree", ver)
            self.show_toast("Mise à jour possible plus tard : menu ⋯", icon=IC_INFO, ms=5000)

    def apply_update(self):
        if not self.update_avail:
            return
        if self.exporting:
            self.show_toast("Attendez la fin de l'enregistrement en cours", icon=IC_INFO)
            return
        ver, data = self.update_avail
        if is_git_checkout():
            messagebox.showinfo(APP_NAME, f"Version {ver} disponible.\n\nCe dossier est un dépôt git : "
                                          "mettez-le à jour avec « git pull », puis relancez MediaEater.")
            return
        self.stop()
        try:
            install_update(data)
        except Exception as ex:
            messagebox.showerror(APP_NAME, f"La mise à jour a échoué (l'ancienne version est gardée) :\n{ex}")
            return
        try:
            relaunch(self.path)
        except Exception as ex:
            messagebox.showinfo(APP_NAME, f"MediaEater est passé à la version {ver}.\n"
                                          f"Relancez-le pour l'utiliser.\n\n({ex})")
        self.root.destroy()

    def _uninstall(self):
        if messagebox.askyesno(APP_NAME, "Retirer MediaEater du clic droit de Windows ?\n\n"
                                         "(Pour le remettre : menu ⋯ ➜ Ajouter MediaEater au clic droit.)"):
            try:
                uninstall_shell()
                set_shell_opt_out(True)
            except Exception as ex:
                messagebox.showerror(APP_NAME, f"Impossible de retirer MediaEater du clic droit :\n{ex}")
                return
            self.show_toast("MediaEater retiré du clic droit", icon=IC_INFO)

    def _install(self):
        try:
            set_shell_opt_out(False)
            install_shell()
        except Exception as ex:
            messagebox.showerror(APP_NAME, f"Impossible d'ajouter MediaEater au clic droit :\n{ex}")
            return
        self.show_toast("MediaEater ajouté au clic droit : Ouvrir avec ➜ MediaEater")

    # ------------------------------------------------------------ chargement
    def open_dialog(self):
        if self.exporting:
            self.show_toast("Attendez la fin de l'enregistrement en cours", icon=IC_INFO)
            return
        p = filedialog.askopenfilename(title="Ouvrir une vidéo, une photo ou un fichier audio", filetypes=FILETYPES,
                                       initialdir=os.path.dirname(self.path) if self.path else None)
        if p:
            self.load(p)

    def load(self, path):
        self.stop()
        is_img = os.path.splitext(path)[1].lower() in IMAGE_EXT
        try:
            if is_img:
                photo = ImageOps.exif_transpose(Image.open(path))
                photo.load()
                info = {"duration": 0.0, "w": photo.width, "h": photo.height, "fps": 25.0,
                        "audio": False, "image": True}
            else:
                photo, info = None, probe(path)
        except Exception as ex:
            messagebox.showerror(APP_NAME, f"{os.path.basename(path)}\n\n{ex}")
            return
        self._drop_wav()
        self._load_id += 1
        self.wave, self.wav_failed, self.tk_wave = None, False, None
        self.path, self.info, self.photo = path, info, photo
        self.a, self.b, self.pos = 0.0, info["duration"], 0.0
        self.crop, self.crop_on, self.img, self.fmt = None, False, None, "none"
        self.rot = 0
        self.tk_full = self.tk_dim = self._dim_src = None
        self.thumbs, self._strip = [], None
        self._update_side()
        self.root.title(f"{os.path.basename(path)} — {APP_NAME}")
        audio = info.get("audio_only", False)
        self._set_mode("image" if is_img else "audio" if audio else "video")
        self.root.update_idletasks()
        self._compute_disp()
        if is_img:
            self._show_photo()
        elif audio:
            threading.Thread(target=self._audio_worker, args=(path, info, self._load_id), daemon=True).start()
            self._refresh()
            self._redraw()
        else:
            threading.Thread(target=self._thumbs_worker, args=(path, info, 0), daemon=True).start()
            self._refresh()
            self.seek(0)
        self._start_detect()

    # ------------------------------------------------------------ bandes noires
    def _start_detect(self):
        self.borders = None
        self.btn_borders.pack_forget()
        if self._is_audio():
            return
        key, info = (self.path, self.rot), self.info
        photo = self.photo

        def work():
            try:
                box = detect_borders_image(photo) if info["image"] else \
                    detect_borders_video(key[0], info["duration"], key[1])
            except Exception:
                box = None
            self.q.put(("borders", box, None, key))

        threading.Thread(target=work, daemon=True).start()

    def _borders_found(self, box):
        W, H = self.info["w"], self.info["h"]
        if not box:
            return
        x, y, w, h = box
        if w < 16 or h < 16 or (w * h) / (W * H) > 0.99 or max(x, y, W - x - w, H - y - h) < 4:
            return  # rien de notable à retirer
        self.borders = box
        self.btn_borders.pack(anchor="w", padx=12, pady=(10, 0))
        self.show_toast(f"Bandes noires détectées — zone utile {w} × {h}", icon=IC_CROP, ms=7000,
                        action=("Rogner", self.apply_borders))

    def apply_borders(self):
        if not self.info or not self.borders:
            return
        self.hide_toast()
        self.fmt, self.crop_on = "free", True
        self._set_crop(*self.borders, refresh=False)
        self._update_side()
        self._update_crop()

    def _snap(self, v, edges):
        """Aimante une coordonnée (pixels de la source) aux bords des bandes noires."""
        tol = 10 / self.disp[4]  # 10 pixels à l'écran
        best = min(edges, key=lambda e: abs(e - v), default=None)
        return best if best is not None and abs(best - v) <= tol else v

    # ------------------------------------------------------------ audio
    def _is_audio(self):
        return bool(self.info and self.info.get("audio_only"))

    def _audio_worker(self, path, info, load_id):
        """Forme d'onde d'abord (affichage), puis copie WAV pour l'écoute sous Windows."""
        key = (path, load_id)
        try:
            peaks, real = audio_peaks(path, info["duration"])
        except Exception:
            peaks, real = [], 0.0
        self.q.put(("wave", peaks, real, key))
        if os.name == "nt":
            try:
                wav = prepare_wav(path)
            except Exception:
                wav = None
            self.q.put(("wav", wav, None, key))

    def _wave_ready(self, peaks, real):
        self.wave, self._strip = peaks, None
        old = self.info["duration"]
        if real > 0.1 and abs(real - old) > 0.3:  # durée estimée par ffmpeg : on prend la vraie
            self.stop()
            self.info = dict(self.info, duration=real)
            if self.b >= old - 0.01 or self.b > real:
                self.b = real
            self.a = max(0.0, min(self.a, self.b - 0.1))
            self.pos = min(self.pos, real)
        self._refresh()
        self._redraw()

    def _wav_ready(self, wav, key):
        if key != (self.path, self._load_id):  # fichier changé entre-temps : copie inutile
            if wav:
                try:
                    os.remove(wav)
                except OSError:
                    pass
            return
        self.wav, self.wav_failed = wav, wav is None
        pending, self._pending_play = self._pending_play, None
        if pending:
            self.hide_toast()
            self.play_from(*pending)

    def _drop_wav(self):
        """Ferme la lecture et supprime la copie WAV temporaire."""
        if isinstance(self.player, AudioPlayer):
            self.player.stop()
        wav, self.wav = self.wav, None
        if wav:
            try:
                os.remove(wav)
            except OSError:
                pass

    def _draw_audio_view(self):
        """Aperçu d'un fichier audio : icône, nom, caractéristiques et forme d'onde."""
        c, i = self.canvas, self.info
        cw, ch = c.winfo_width(), c.winfo_height()
        details = [os.path.splitext(self.path)[1].lstrip(".").upper()]
        if i.get("kbps"):
            details.append(f"{i['kbps']} kb/s")
        if i.get("hz"):
            details.append(f"{i['hz'] / 1000:g} kHz".replace(".", ","))
        if i.get("channels"):
            details.append({"stereo": "stéréo"}.get(i["channels"], i["channels"]))
        details.append(tfmt(i["duration"]))
        y = max(40, ch * 0.2)
        c.create_text(cw / 2, y, text=IC_AUDIO, font=F["icon_xl"], fill=T["accent"])
        c.create_text(cw / 2, y + 56, text=os.path.basename(self.path), font=F["big"], fill=T["text"])
        c.create_text(cw / 2, y + 82, text=" · ".join(details), font=F["small"], fill=T["sub"])
        top = y + 112
        w, h = int(cw - 4 * self.MARGIN), int(min(160, ch - top - 90))
        if w < 40 or h < 30:
            return
        if self.wave is None:
            c.create_text(cw / 2, top + h / 2, text="Analyse du son…", font=F["small"], fill=T["sub"])
            return
        self.tk_wave = ImageTk.PhotoImage(wave_image(self.wave, w, h, T["accent"], T["canvas"]))
        c.create_image((cw - w) // 2, top, anchor="nw", image=self.tk_wave)

    def _thumbs_worker(self, path, info, rot):
        h = 40
        w = max(24, min(160, round(h * info["w"] / info["h"])))
        n, out = 14, []
        for i in range(n):
            if self.path != path or self.rot != rot:
                return
            img = grab_frame(path, info["duration"] * (i + 0.5) / n, w, h, rot)
            if img:
                out.append(img)
        self.q.put(("thumbs", out, None, (path, rot)))

    # ------------------------------------------------------------ rotation
    SWAP_FMT = {"16:9": "9:16", "9:16": "16:9", "4:3": "3:4", "3:4": "4:3", "32:9": "free"}

    def rotate(self, deg):
        """Pivote de 90° (deg = 90 : à droite, -90 : à gauche). Le cadre de rognage suit l'image."""
        if not self.info or self.exporting or self._is_audio():
            return
        was_playing = self.player is not None
        self.stop()
        W, H = self.info["w"], self.info["h"]
        if self.info["image"]:
            self.photo = self.photo.transpose(Image.Transpose.ROTATE_270 if deg > 0 else Image.Transpose.ROTATE_90)
        self.rot = (self.rot + deg) % 360
        self.info = dict(self.info, w=H, h=W)
        if self.crop:
            x, y, w, h = self.crop
            self.crop = (H - y - h, x, h, w) if deg > 0 else (y, W - x - w, h, w)
        if self.fmt in self.SWAP_FMT:
            self.fmt = self.SWAP_FMT[self.fmt]
            self._update_side()
        self.tk_full = self.tk_dim = self._dim_src = None
        self._compute_disp()
        if self.info["image"]:
            self._show_photo()
        else:
            self.thumbs, self._strip = [], None
            threading.Thread(target=self._thumbs_worker, args=(self.path, self.info, self.rot), daemon=True).start()
            if was_playing:
                self.play_from(self.pos, self.b if self.a <= self.pos < self.b else None)
            else:
                self.seek(self.pos)
        self.show_toast(f"Pivoté — {self.info['w']} × {self.info['h']}" if self.rot else "Orientation d'origine",
                        icon=IC_ROTATE, ms=2000)
        self._start_detect()

    # ------------------------------------------------------------ affichage
    def _compute_disp(self):
        if not self.info or self._is_audio():
            return
        cw, ch = max(self.canvas.winfo_width(), 80), max(self.canvas.winfo_height(), 80)
        vw, vh = self.info["w"], self.info["h"]
        m = self.MARGIN
        s = min((cw - 2 * m) / vw, (ch - 2 * m) / vh)
        if self.info["image"]:
            s = min(s, 1.0) if vw > 200 else s
        dw, dh = max(2, int(vw * s) // 2 * 2), max(2, int(vh * s) // 2 * 2)
        self.disp = ((cw - dw) // 2, (ch - dh) // 2, dw, dh, dw / vw)

    def _on_resize(self):
        if not self.info or self._is_audio():
            self._redraw()
            return
        old = self.disp[2:4]
        self._compute_disp()
        if self.disp[2:4] != old:
            if self.info["image"]:
                self._show_photo()
                return
            if self.img is not None:  # aperçu provisoire pendant le recalcul
                self._set_image(self.img.resize(self.disp[2:4]))
            if self.player:
                self.play_from(self.pos, self.play_until)
            else:
                self.seek(self.pos)
            return
        self._redraw()

    def _show_photo(self):
        _, _, dw, dh, _ = self.disp
        img = self.photo.convert("RGB").resize((dw, dh), Image.LANCZOS)
        self.img = img
        self._ensure_dim()  # calculé d'avance : le premier tracé de cadre reste fluide
        self._set_image(img)

    def _set_image(self, img):
        self.img = img
        self.tk_full = ImageTk.PhotoImage(img)
        self._redraw()

    def _ensure_dim(self):
        """Version grisée de l'image (zone hors du cadre)."""
        if self._dim_src is not self.img:
            grey = ImageEnhance.Brightness(ImageEnhance.Color(self.img).enhance(0.12)).enhance(0.40)
            self.tk_dim = ImageTk.PhotoImage(grey)
            self._dim_src = self.img

    def _redraw(self):
        """Reconstruit les calques : image (grisée si rognage) + zone nette + cadre + notification."""
        c = self.canvas
        c.delete("all")
        cw, ch = c.winfo_width(), c.winfo_height()
        if not self.info:
            c.create_text(cw / 2, ch / 2 - 36, text=IC_CROP, font=F["icon_xl"], fill=T["sub"])
            c.create_text(cw / 2, ch / 2 + 24, text="Ouvrez une vidéo, une photo ou un fichier audio", font=F["big"], fill=T["text"])
            c.create_text(cw / 2, ch / 2 + 50, text="Glissez un fichier ici, cliquez, ou clic droit sur un fichier ➜ Ouvrir avec ➜ MediaEater",
                          font=F["small"], fill=T["sub"])
            self._draw_overlay()
            return
        if self._is_audio():
            self._draw_audio_view()
            self._draw_overlay()
            return
        if self.tk_full is None:
            self._draw_overlay()
            return
        ox, oy = self.disp[:2]
        c.create_image(ox, oy, anchor="nw", image=self.tk_full, tags="base")
        c.create_image(ox, oy, anchor="nw", image=self.tk_region, tags="region", state="hidden")
        self._update_crop()

    def _update_crop(self):
        """Mise à jour légère (pendant le réglage du cadre) : aucune image n'est recalculée."""
        c = self.canvas
        if not c.find_withtag("base"):
            self._draw_overlay()
            return
        ox, oy, dw, dh, s = self.disp
        if self.crop_on and self.crop:
            self._ensure_dim()
            c.itemconfig("base", image=self.tk_dim)
            x, y, w, h = self.crop
            bx0, by0 = max(0, round(x * s)), max(0, round(y * s))
            bx1, by1 = min(dw, round((x + w) * s)), min(dh, round((y + h) * s))
            if bx1 > bx0 and by1 > by0:
                self.tk_region.blank()
                self.tk_region.configure(width=bx1 - bx0, height=by1 - by0)
                self.root.tk.call(str(self.tk_region), "copy", str(self.tk_full),
                                  "-from", bx0, by0, bx1, by1, "-to", 0, 0)
                c.coords("region", ox + bx0, oy + by0)
                c.itemconfig("region", state="normal")
        else:
            c.itemconfig("base", image=self.tk_full)
            c.itemconfig("region", state="hidden")
        self._draw_overlay()

    def _draw_overlay(self):
        self.canvas.delete("ov")
        if self.info and self.crop_on and self.crop:
            self._draw_frame()
        self._draw_toast()
        self._update_side_info()

    def _frame_rect(self):
        ox, oy, dw, dh, s = self.disp
        x, y, w, h = self.crop
        return ox + x * s, oy + y * s, ox + (x + w) * s, oy + (y + h) * s

    def _draw_frame(self):
        c = self.canvas
        X0, Y0, X1, Y1 = self._frame_rect()
        white, tg = "#ffffff", "ov"
        if self._drag:  # grille des tiers pendant le réglage
            for i in (1, 2):
                xx = X0 + (X1 - X0) * i / 3
                yy = Y0 + (Y1 - Y0) * i / 3
                c.create_line(xx, Y0, xx, Y1, fill="#cfcfcf", width=1, tags=tg)
                c.create_line(X0, yy, X1, yy, fill="#cfcfcf", width=1, tags=tg)
        c.create_rectangle(X0, Y0, X1, Y1, outline=white, width=1, tags=tg)
        L, W = min(22, (X1 - X0) / 3, (Y1 - Y0) / 3), 4
        o = W / 2
        for (cx, cy, sx, sy) in ((X0, Y0, 1, 1), (X1, Y0, -1, 1), (X0, Y1, 1, -1), (X1, Y1, -1, -1)):
            c.create_line(cx - o * sx, cy + L * sy, cx - o * sx, cy - o * sy, cx + L * sx, cy - o * sy,
                          fill=white, width=W, capstyle="round", joinstyle="round", tags=tg)
        mx, my, M = (X0 + X1) / 2, (Y0 + Y1) / 2, min(14, (X1 - X0) / 6, (Y1 - Y0) / 6)
        c.create_line(mx - M, Y0 - o, mx + M, Y0 - o, fill=white, width=W, capstyle="round", tags=tg)
        c.create_line(mx - M, Y1 + o, mx + M, Y1 + o, fill=white, width=W, capstyle="round", tags=tg)
        c.create_line(X0 - o, my - M, X0 - o, my + M, fill=white, width=W, capstyle="round", tags=tg)
        c.create_line(X1 + o, my - M, X1 + o, my + M, fill=white, width=W, capstyle="round", tags=tg)
        txt = f"{self.crop[2]} × {self.crop[3]}"
        tw = F["small"].measure(txt) + 16
        ly = Y0 - 30 if Y0 - 30 > 2 else Y0 + 10
        rrect(c, X0, ly, X0 + tw, ly + 22, 6, fill="#1f1f1f", outline="", tags=tg)
        c.create_text(X0 + 8, ly + 11, text=txt, anchor="w", fill=white, font=F["small"], tags=tg)

    # ------------------------------------------------------------ toast
    def show_toast(self, text, link=None, progress=None, ms=4500, icon=IC_CHECK, action=None):
        """link : fichier à montrer dans l'Explorateur ; action : (libellé, fonction)."""
        self._toast_id += 1
        self.toast = {"text": text, "link": link, "progress": progress, "icon": icon, "action": action}
        if ms:
            tid = self._toast_id
            self.root.after(ms, lambda: self._toast_id == tid and self.hide_toast())
        self._draw_overlay()

    def hide_toast(self):
        self.toast = None
        self._draw_overlay()

    def _draw_toast(self):
        if not self.toast:
            return
        c = self.canvas
        t = self.toast
        cw, ch = c.winfo_width(), c.winfo_height()
        link = t["action"][0] if t.get("action") else ("Ouvrir le dossier" if t["link"] else "")
        w = 16 + 22 + F["ui"].measure(t["text"]) + (24 + F["ui"].measure(link) if link else 0) + 16
        h = 46 if t["progress"] is None else 54
        x0, y0 = (cw - w) / 2, ch - h - 18
        rrect(c, x0 - 1, y0 - 1, x0 + w + 1, y0 + h + 1, 9, fill=T["border"], outline="", tags="ov")
        rrect(c, x0, y0, x0 + w, y0 + h, 8, fill=T["toast"], outline="", tags="ov")
        c.create_text(x0 + 16, y0 + 23, text=t["icon"], font=F["icon"], fill=T["accent"], anchor="w", tags="ov")
        c.create_text(x0 + 16 + 22, y0 + 23, text=t["text"], font=F["ui"], fill=T["text"], anchor="w", tags="ov")
        if link:
            lx = x0 + w - 16 - F["ui"].measure(link)
            c.create_text(lx, y0 + 23, text=link, font=F["ui"], fill=T["accent"], anchor="w", tags=("ov", "toastlink"))
        if t["progress"] is not None:
            px0, px1, py = x0 + 16, x0 + w - 16, y0 + h - 12
            c.create_line(px0, py, px1, py, fill=T["track"], width=3, capstyle="round", tags="ov")
            c.create_line(px0, py, px0 + (px1 - px0) * t["progress"], py, fill=T["accent"], width=3, capstyle="round", tags="ov")

    # ------------------------------------------------------------ frise vidéo
    def _tx(self, t):
        W, d = self.trim.winfo_width(), (self.info["duration"] or 1)
        return self.TPAD + (W - 2 * self.TPAD) * t / d

    def _draw_trim(self):
        c = self.trim
        c.delete("all")
        if not self.info or self.info["image"]:
            return
        W = c.winfo_width()
        y0, y1, P = 12, 52, self.TPAD
        tw = max(1, W - 2 * P)
        xa, xb, xp = self._tx(self.a), self._tx(self.b), self._tx(self.pos)
        if self.thumbs or (self._is_audio() and self.wave):
            if self._strip is None or self._strip[0].width != tw:
                if self._is_audio():
                    strip = wave_image(self.wave, tw, y1 - y0, T["accent"], T["track"])
                else:
                    th = self.thumbs[0]
                    n = max(1, math.ceil(tw / th.width))
                    strip = Image.new("RGB", (tw, y1 - y0), T["track"])
                    for i in range(n):
                        strip.paste(self.thumbs[min(len(self.thumbs) - 1, i * len(self.thumbs) // n)], (i * th.width, 0))
                self._strip = (strip, ImageEnhance.Brightness(strip).enhance(0.35))
            strip, dim = self._strip
            comp = dim.copy()
            a0, b0 = int(xa - P), int(xb - P)
            if b0 > a0:
                comp.paste(strip.crop((a0, 0, b0, strip.height)), (a0, 0))
            self.tkstrip = ImageTk.PhotoImage(comp)
            c.create_image(P, y0, anchor="nw", image=self.tkstrip)
        else:
            rrect(c, P, y0, W - P, y1, 6, fill=T["track"], outline="")
            c.create_rectangle(xa, y0, xb, y1, fill=mix(T["track"], T["accent"], 0.35), outline="")
        acc, on = T["accent"], T["on_accent"]
        c.create_line(xa, y0 - 1, xb, y0 - 1, fill=acc, width=3)
        c.create_line(xa, y1 + 1, xb, y1 + 1, fill=acc, width=3)
        rrect(c, xa - 12, y0 - 3, xa + 1, y1 + 3, 5, fill=acc, outline="")
        rrect(c, xb - 1, y0 - 3, xb + 12, y1 + 3, 5, fill=acc, outline="")
        for gx in (xa - 5.5, xb + 5.5):
            c.create_line(gx, y0 + 13, gx, y1 - 13, fill=on, width=2, capstyle="round")
        c.create_line(xp, y0 - 8, xp, y1 + 8, fill=T["text"], width=2)
        c.create_oval(xp - 5, y0 - 13, xp + 5, y0 - 3, fill=T["text"], outline="")

    def _t_press(self, e):
        if not self.info or self.info["image"]:
            return
        xa, xb = self._tx(self.a), self._tx(self.b)
        if xa - 16 <= e.x <= xa + 3:
            self._tdrag = "a"
        elif xb - 3 <= e.x <= xb + 16:
            self._tdrag = "b"
        else:
            self._tdrag = "pos"
        self._t_drag(e)

    def _t_drag(self, e):
        if not self._tdrag or not self.info:
            return
        W = self.trim.winfo_width()
        t = min(max((e.x - self.TPAD) / max(1, W - 2 * self.TPAD), 0), 1) * self.info["duration"]
        if self._tdrag == "a":
            self.a = t = min(t, self.b - 0.1)
            self.a = t = max(0.0, t)
        elif self._tdrag == "b":
            self.b = t = max(t, self.a + 0.1)
            self.b = t = min(self.info["duration"], t)
        self.seek(t)

    def _refresh(self):
        if self.info and not self.info["image"]:
            self.lbl_time.config(text=f"{tfmt(self.pos)} / {tfmt(self.info['duration'])}")
            self.lbl_sel.config(text=f"Sélection {tfmt(self.b - self.a)}  ({tfmt(self.a)} → {tfmt(self.b)})")
        self._draw_trim()

    # ------------------------------------------------------------ lecture / navigation
    def seek(self, t):
        if not self.info or self.info["image"]:
            return
        was_playing = self.player is not None
        self.stop()
        t = min(max(0.0, t), self.info["duration"])
        self.pos = t
        self._refresh()
        if was_playing:
            self.play_from(t, self.b if self.a <= t < self.b else None)
            return
        if self._is_audio():
            return
        _, _, dw, dh, _ = self.disp
        self._seek_req = (self.path, t, dw, dh, self.rot)
        self._seek_evt.set()

    def _seek_worker(self):
        while True:
            self._seek_evt.wait()
            self._seek_evt.clear()
            req = self._seek_req
            if not req:
                continue
            img = grab_frame(*req)
            if img is not None and req is self._seek_req:
                self.q.put(("still", img, req[1], None))

    def _poll(self):
        latest = None
        try:
            while True:
                kind, img, t, src = self.q.get_nowait()
                if kind == "still" and self.player is None:
                    latest = (img, t)
                elif kind == "frame" and src is self.player:
                    latest = (img, t)
                    if self.play_until is not None and t >= self.play_until:
                        self.stop()
                        break
                elif kind == "eof" and src is self.player:
                    self.stop()
                elif kind == "thumbs" and src == (self.path, self.rot):
                    self.thumbs, self._strip = img, None
                    self._draw_trim()
                elif kind == "progress":
                    self.show_toast("Enregistrement…", progress=img, ms=0, icon=IC_SAVE)
                elif kind == "done":
                    self._video_done(*img)
                elif kind == "cprog":
                    self.show_toast(img[0], progress=img[1], ms=0, icon=IC_SEND,
                                    action=("Annuler", self._cancel_compress))
                elif kind == "cdone":
                    self._compress_done(*img)
                elif kind == "borders" and src == (self.path, self.rot):
                    self._borders_found(img)
                elif kind == "wave" and src == (self.path, self._load_id):
                    self._wave_ready(img, t)
                elif kind == "wav":
                    self._wav_ready(img, src)
                elif kind == "update":
                    self._update_checked(img, t, src)
                elif kind == "drop":
                    self.on_drop(img)
        except queue.Empty:
            pass
        if latest:
            self.pos = latest[1]
            if latest[0] is not None:  # None : lecture audio, seule la position avance
                self._set_image(latest[0])
            self._refresh()
        self.root.after(15, self._poll)

    def play_from(self, t, until=None):
        if not self.info or self.info["image"]:
            return
        self.stop()
        if self._is_audio():
            if os.name == "nt" and not self.wav and not self.wav_failed:
                self._pending_play = (t, until)  # le son est encore en préparation
                self.show_toast("Préparation du son…", icon=IC_AUDIO, ms=0)
                return
            self.play_until = until
            self.player = AudioPlayer(self.wav, t, until, self.info["duration"], self.q)
            if self.player.error:
                self.show_toast("Lecture sans le son : " + self.player.error, icon=IC_WARN, ms=6000)
            elif os.name == "nt" and self.wav_failed:
                self.show_toast("Lecture sans le son : ce fichier n'a pas pu être préparé pour l'écoute",
                                icon=IC_WARN, ms=6000)
        else:
            _, _, dw, dh, _ = self.disp
            self.play_until = until
            self.player = Player(self.path, t, dw, dh, self.q, self.rot)
        self.btn_play.icon = IC_PAUSE
        self.btn_play._draw()

    def stop(self):
        if self.player:
            self.player.stop()
            self.player = None
        self.play_until = None
        if self._pending_play:
            self._pending_play = None
            self.hide_toast()
        self.btn_play.icon = IC_PLAY
        self.btn_play._draw()

    def toggle_play(self):
        if not self.info or self.info["image"]:
            return
        if self.player or self._pending_play:
            self.stop()
            return
        t = self.pos if self.a <= self.pos < self.b - 0.05 else self.a
        self.play_from(t, self.b)

    def set_a(self):
        if self.info and not self.info["image"]:
            self.a = min(self.pos, self.b - 0.1)
            self._refresh()

    def set_b(self):
        if self.info and not self.info["image"]:
            self.b = max(self.pos, self.a + 0.1)
            self._refresh()

    def toggle_mute(self):
        self.mute = not self.mute
        self.btn_mute.set_on(self.mute)

    # ------------------------------------------------------------ rognage
    def _ratio(self):
        if self.fmt == "orig" and self.info:
            return self.info["w"] / self.info["h"]
        return FORMAT_RATIO.get(self.fmt)

    def toggle_crop(self):
        if self.info and not self._is_audio():
            self.set_format("none" if self.crop_on else "free")

    def set_format(self, key):
        if not self.info or self._is_audio():
            return
        self.fmt = key
        vw, vh = self.info["w"], self.info["h"]
        if key == "none":
            self.crop_on, self.crop = False, None
            self.canvas.config(cursor="")
        else:
            self.crop_on = True
            r = self._ratio()
            if r is None:
                if not self.crop:
                    self._set_crop(0, 0, vw, vh, refresh=False)
            else:
                if self.crop:
                    cx, cy = self.crop[0] + self.crop[2] / 2, self.crop[1] + self.crop[3] / 2
                else:
                    cx, cy = vw / 2, vh / 2
                w, h = (vh * r, vh) if vw / vh > r else (vw, vw / r)
                self._set_crop(cx - w / 2, cy - h / 2, w, h, refresh=False)
        self._update_side()
        self._update_crop()

    def _update_side(self):
        for k, it in self.fmt_items.items():
            it.set_on(k == self.fmt)

    def _update_side_info(self):
        if not self.info:
            txt = ""
        elif self.crop_on and self.crop:
            txt = f"Cadre : {self.crop[2]} × {self.crop[3]}\nTirez les coins, glissez l'intérieur pour déplacer."
        else:
            txt = f"Image entière : {self.info['w']} × {self.info['h']}\nOu tracez un cadre sur l'image."
        if self.lbl_cropinfo.cget("text") != txt:
            self.lbl_cropinfo.config(text=txt)

    def _set_crop(self, x, y, w, h, refresh=True):
        vw, vh = self.info["w"], self.info["h"]
        step = 1 if self.info["image"] else 2
        w, h = min(w, vw), min(h, vh)
        x, y = min(max(x, 0), vw - w), min(max(y, 0), vh - h)
        x, y = int(round(x)) // step * step, int(round(y)) // step * step
        w = min(int(round(w)), vw - x) // step * step
        h = min(int(round(h)), vh - y) // step * step
        if w >= 16 and h >= 16:
            self.crop = (x, y, w, h)
        if refresh:
            self._update_crop()

    def _effective_crop(self):
        if not (self.crop_on and self.crop):
            return None
        x, y, w, h = self.crop
        if x <= 1 and y <= 1 and w >= self.info["w"] - 2 and h >= self.info["h"] - 2:
            return None
        return self.crop

    def _to_video(self, ex, ey):
        ox, oy, dw, dh, s = self.disp
        return min(max(ex - ox, 0), dw) / s, min(max(ey - oy, 0), dh) / s

    def _hit(self, ex, ey):
        if not (self.crop_on and self.crop):
            return None
        X0, Y0, X1, Y1 = self._frame_rect()
        tol = 12
        nl, nr, nt, nb = abs(ex - X0) <= tol, abs(ex - X1) <= tol, abs(ey - Y0) <= tol, abs(ey - Y1) <= tol
        for m, ok in (("tl", nt and nl), ("tr", nt and nr), ("bl", nb and nl), ("br", nb and nr)):
            if ok:
                return m
        if nl and Y0 < ey < Y1:
            return "l"
        if nr and Y0 < ey < Y1:
            return "r"
        if nt and X0 < ex < X1:
            return "t"
        if nb and X0 < ex < X1:
            return "b"
        if X0 < ex < X1 and Y0 < ey < Y1:
            return "move"
        return None

    CURSORS = {"tl": "size_nw_se", "br": "size_nw_se", "tr": "size_ne_sw", "bl": "size_ne_sw",
               "l": "size_we", "r": "size_we", "t": "size_ns", "b": "size_ns", "move": "fleur"}

    def _c_hover(self, e):
        if not self.info:
            self.canvas.config(cursor="hand2")
        elif self.crop_on and not self._is_audio():
            self.canvas.config(cursor=self.CURSORS.get(self._hit(e.x, e.y), "crosshair"))
        else:
            self.canvas.config(cursor="")

    def _c_press(self, e):
        if "toastlink" in [t for i in self.canvas.find_overlapping(e.x - 1, e.y - 1, e.x + 1, e.y + 1)
                           for t in self.canvas.gettags(i)]:
            if self.toast and self.toast.get("action"):
                self.toast["action"][1]()
            elif self.toast and self.toast["link"]:
                subprocess.Popen(["explorer", "/select,", os.path.normpath(self.toast["link"])])
            return
        if not self.info:
            self.open_dialog()
            return
        if self._is_audio():
            return
        if not self.crop_on:  # tracer directement un cadre sur l'image
            self.fmt, self.crop_on, self.crop = "free", True, None
            self._update_side()
        px, py = self._to_video(e.x, e.y)
        mode = self._hit(e.x, e.y) or "new"
        self._drag = {"mode": mode, "start": self.crop, "origin": (px, py)}

    def _c_drag(self, e):
        d = self._drag
        if not d:
            return
        px, py = self._to_video(e.x, e.y)
        ox, oy = d["origin"]
        b = self.borders
        xs, ys = ((b[0], b[0] + b[2]), (b[1], b[1] + b[3])) if b else ((), ())
        if d["mode"] == "move":
            x, y, w, h = d["start"]
            nx, ny = x + px - ox, y + py - oy
            sx, sx2 = self._snap(nx, xs), self._snap(nx + w, xs)
            sy, sy2 = self._snap(ny, ys), self._snap(ny + h, ys)
            nx = sx if sx != nx else (sx2 - w if sx2 != nx + w else nx)
            ny = sy if sy != ny else (sy2 - h if sy2 != ny + h else ny)
            self._set_crop(nx, ny, w, h)
            return
        px, py = self._snap(px, xs), self._snap(py, ys)
        if d["mode"] == "new":
            if abs(px - ox) < 4 and abs(py - oy) < 4:
                return
            m = ("t" if py < oy else "b") + ("l" if px < ox else "r")
            self._resize((ox, oy, 0, 0), m, px, py)
        else:
            self._resize(d["start"], d["mode"], px, py)

    def _c_release(self, _e):
        if self._drag:
            self._drag = None
            if self.crop_on and not self.crop:  # simple clic sans cadre : on annule
                self.set_format("none")
            else:
                self._update_crop()

    def _resize(self, sc, mode, px, py):
        vw, vh, MIN = self.info["w"], self.info["h"], 16
        x, y, w, h = sc
        l, t, r, b = x, y, x + w, y + h
        if "l" in mode:
            l = min(px, r - MIN)
        if "r" in mode:
            r = max(px, l + MIN)
        if "t" in mode:
            t = min(py, b - MIN)
        if "b" in mode:
            b = max(py, t + MIN)
        rat = self._ratio()
        if not rat:
            self._set_crop(l, t, r - l, b - t)
            return
        W, H = r - l, b - t
        if mode in ("l", "r"):
            H = W / rat
            if H > vh:
                H, W = vh, vh * rat
            if mode == "l":
                l = r - W
            self._set_crop(l, (t + b) / 2 - H / 2, W, H)
            return
        if mode in ("t", "b"):
            W = H * rat
            if W > vw:
                W, H = vw, vw / rat
            if mode == "t":
                t = b - H
            self._set_crop((l + r) / 2 - W / 2, t, W, H)
            return
        if W / H > rat:
            W = H * rat
        else:
            H = W / rat
        ax = r if "l" in mode else l
        ay = b if "t" in mode else t
        aw = ax if "l" in mode else vw - ax
        ah = ay if "t" in mode else vh - ay
        if W > aw:
            W, H = aw, aw / rat
        if H > ah:
            W, H = ah * rat, ah
        self._set_crop(ax - W if "l" in mode else ax, ay - H if "t" in mode else ay, W, H)

    # ------------------------------------------------------------ enregistrement
    def save(self, overwrite):
        if not self.info or self.exporting:
            return
        self.stop()
        crop = self._effective_crop()
        full = self.a <= 0.01 and self.b >= self.info["duration"] - 0.01
        if self.info["image"]:
            if not crop and not self.rot:
                self.show_toast("Rien à enregistrer : tracez un cadre ou pivotez l'image", icon=IC_INFO)
                return
        elif self._is_audio():
            if full:
                self.show_toast("Rien à enregistrer : choisissez le début et la fin (touches I et O)", icon=IC_INFO)
                return
        else:
            if full and not crop and not self.mute and not self.rot:
                self.show_toast("Rien à enregistrer : réglez la sélection, le cadre ou la rotation", icon=IC_INFO)
                return
        if overwrite and not messagebox.askyesno(
                APP_NAME, f"Remplacer l'original ?\n\n{os.path.basename(self.path)}\n\n"
                          "Le fichier d'origine sera définitivement modifié.", icon="warning"):
            return
        if self.info["image"]:
            self._save_photo(overwrite, crop)
        elif self._is_audio():
            self._save_audio(overwrite)
        else:
            self._save_video(overwrite, crop)

    def _save_photo(self, overwrite, crop):
        x, y, w, h = crop or (0, 0, self.info["w"], self.info["h"])
        img = self.photo.crop((x, y, x + w, y + h))
        ext = os.path.splitext(self.path)[1]
        final = self.path if overwrite else copy_name(self.path, ext)
        tmp = final + ".tmp"
        fmt = Image.registered_extensions().get(ext.lower(), "PNG")
        if fmt in ("GIF", "WEBP", "PNG"):
            try:
                with Image.open(self.path) as src:
                    animated = getattr(src, "is_animated", False)
                if animated:
                    self._save_animation((x, y, x + w, y + h), tmp, final, fmt)
                    self._saved(final, overwrite)
                    return
            except Exception as ex:
                messagebox.showerror(APP_NAME, f"Échec de l'enregistrement :\n{ex}")
                return
        kw = {}
        if self.photo.info.get("icc_profile"):
            kw["icc_profile"] = self.photo.info["icc_profile"]
        if fmt == "JPEG":
            if img.mode not in ("RGB", "L"):
                img = img.convert("RGB")
            kw.update(quality=95, subsampling=0)
            try:
                exif = self.photo.getexif()
                if exif:
                    exif[0x0112] = 1
                    kw["exif"] = exif.tobytes()
            except Exception:
                pass
        elif fmt == "WEBP":
            kw.update(quality=95)
        try:
            img.save(tmp, format=fmt, **kw)
            replace_file(tmp, final)
        except Exception as ex:
            try:
                os.remove(tmp)
            except OSError:
                pass
            messagebox.showerror(APP_NAME, f"Échec de l'enregistrement :\n{ex}")
            return
        self._saved(final, overwrite)

    def _save_animation(self, box, tmp, final, fmt):
        """Rogne toutes les images d'une animation (GIF, WebP, PNG animé) en gardant le rythme."""
        frames, durations = [], []
        turn = {90: Image.Transpose.ROTATE_270, 180: Image.Transpose.ROTATE_180,
                270: Image.Transpose.ROTATE_90}.get(self.rot)
        with Image.open(self.path) as src:  # fermé avant d'écrire : Windows verrouille les fichiers ouverts
            for fr in ImageSequence.Iterator(src):
                durations.append(fr.info.get("duration", src.info.get("duration", 100)) or 100)
                fr = fr.convert("RGBA")
                frames.append((fr.transpose(turn) if turn else fr).crop(box))
            loop = src.info.get("loop", 0)
        kw = dict(save_all=True, append_images=frames[1:], duration=durations, loop=loop)
        if fmt == "GIF":
            kw["disposal"] = 2
        elif fmt == "WEBP":
            kw["quality"] = 95
        try:
            frames[0].save(tmp, format=fmt, **kw)
            replace_file(tmp, final)
        except Exception:
            try:
                os.remove(tmp)
            except OSError:
                pass
            raise

    def _save_video(self, overwrite, crop):
        reencode = self.precise.get() or crop is not None or self.rot != 0
        ext = os.path.splitext(self.path)[1]
        if reencode and ext.lower() not in (".mp4", ".mov", ".m4v", ".mkv"):
            ext = ".mp4"
        src = self.path
        final = (os.path.splitext(src)[0] + ext) if overwrite else copy_name(src, ext)
        if overwrite and os.path.normcase(final) != os.path.normcase(src) and os.path.exists(final):
            # ex. video.avi -> video.mp4 alors qu'un video.mp4 existe déjà : on fait une copie
            overwrite, final = False, copy_name(src, ext)
        folder, name = os.path.split(final)
        tmp = os.path.join(folder, f"~{os.path.splitext(name)[0]}.tmp{ext}")
        dur = self.b - self.a

        def build(subs):
            cmd = [FFMPEG, "-y", "-hide_banner", "-v", "error", "-nostats", "-progress", "pipe:1",
                   "-ss", f"{self.a:.3f}", "-i", src, "-t", f"{dur:.3f}", "-map", "0:v:0"]
            cmd += ["-an"] if self.mute else ["-map", "0:a?"]
            if subs:
                cmd += ["-map", "0:s?"]
            if reencode:
                vf = rot_filter(self.rot)
                if crop:
                    x, y, w, h = crop
                    vf.append(f"crop={w}:{h}:{x}:{y}")
                if vf:
                    cmd += ["-vf", ",".join(vf)]
                cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p"]
                if not self.mute:
                    cmd += ["-c:a", "aac", "-b:a", "192k"]
                if subs:
                    cmd += ["-c:s", "copy"]
                if ext.lower() in (".mp4", ".mov", ".m4v"):
                    cmd += ["-movflags", "+faststart"]
            else:
                cmd += ["-c", "copy", "-avoid_negative_ts", "make_zero"]
            return cmd + [tmp]

        # sous-titres gardés si le conteneur ne change pas ; sinon, ou en cas d'échec, sans eux
        same = ext.lower() == os.path.splitext(src)[1].lower()
        cmds = [build(True), build(False)] if same else [build(False)]
        self.exporting = True
        for b in (self.btn_copy, self.btn_over):
            b.set_enabled(False)
        self.show_toast("Enregistrement…", progress=0.0, ms=0, icon=IC_SAVE)
        threading.Thread(target=self._run_ffmpeg, args=(cmds, dur, tmp, final, overwrite, src),
                         daemon=True).start()

    def _save_audio(self, overwrite):
        """Coupe le son sans ré-encodage (même format, pochette et tags gardés si possible)."""
        src = self.path
        ext = os.path.splitext(src)[1]
        final = src if overwrite else copy_name(src, ext)
        folder, name = os.path.split(final)
        tmp = os.path.join(folder, f"~{os.path.splitext(name)[0]}.tmp{ext}")
        dur = self.b - self.a
        head = [FFMPEG, "-y", "-hide_banner", "-v", "error", "-nostats", "-progress", "pipe:1",
                "-ss", f"{self.a:.3f}", "-i", src, "-t", f"{dur:.3f}", "-map_metadata", "0"]
        # FLAC copié tel quel garderait l'ancienne durée dans son en-tête : on le ré-encode, sans perte.
        # Vorbis copié tel quel se cale sur les pages Ogg (jusqu'à 1 s d'écart) : ré-encodage haute qualité.
        acodec = (["-c:a", "flac"] if ext.lower() == ".flac" else
                  ["-c:a", "libvorbis", "-q:a", "7"] if self.info.get("codec") == "vorbis" else [])
        copy = ["-c", "copy"] + acodec + ["-avoid_negative_ts", "make_zero"]
        cmds = [head + ["-map", "0"] + copy + [tmp],                    # avec la pochette
                head + ["-map", "0:a:0"] + copy + [tmp],                # sans la pochette
                head + ["-map", "0:a:0", "-b:a", "256k", tmp]]          # dernier recours : ré-encodage
        self.exporting = True
        for b in (self.btn_copy, self.btn_over):
            b.set_enabled(False)
        self.show_toast("Enregistrement…", progress=0.0, ms=0, icon=IC_SAVE)
        threading.Thread(target=self._run_ffmpeg, args=(cmds, dur, tmp, final, overwrite, src),
                         daemon=True).start()

    def _run_ffmpeg(self, cmds, dur, tmp, final, overwrite, src):
        try:
            for cmd in cmds:
                p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                     encoding="utf-8", errors="replace", creationflags=NOWIN)
                for line in p.stdout:
                    if line.startswith(("out_time_us=", "out_time_ms=")):
                        try:
                            self.q.put(("progress", min(1.0, int(line.split("=")[1]) / 1e6 / dur), None, None))
                        except ValueError:
                            pass
                err = p.stderr.read()
                p.wait()
                ok = p.returncode == 0 and os.path.exists(tmp) and os.path.getsize(tmp) > 0
                if ok:
                    break
            self.q.put(("done", (ok, tmp, final, overwrite, err, src), None, None))
        except Exception as ex:
            self.q.put(("done", (False, tmp, final, overwrite, str(ex), src), None, None))

    def _video_done(self, ok, tmp, final, overwrite, err, src):
        self.exporting = False
        for b in (self.btn_copy, self.btn_over):
            b.set_enabled(True)
        if ok:
            try:
                self._seek_req = None
                replace_file(tmp, final)
                if overwrite and os.path.normcase(final) != os.path.normcase(src):
                    os.remove(src)  # extension changée (ex. .avi -> .mp4)
            except Exception as ex:
                ok, err = False, str(ex)
        if not ok:
            try:
                os.remove(tmp)
            except OSError:
                pass
            self.hide_toast()
            messagebox.showerror(APP_NAME, "L'enregistrement a échoué.\n\n" + (err or "")[-1500:])
            return
        self._saved(final, overwrite)

    def _saved(self, final, overwrite):
        if overwrite:
            self.load(final)
            self.show_toast(f"Original remplacé — {os.path.basename(final)}", link=final)
        else:
            self.show_toast(f"Copie enregistrée — {os.path.basename(final)}", link=final)


# ----------------------------------------------------------------- compression
GOOD_BPP, OK_BPP = 0.05, 0.03          # bits par pixel (équivalent H.264)
CODECS = {"h264": {"label": "H.264", "desc": "lisible partout (Discord, WhatsApp…)", "eff": 1.0},
          "h265": {"label": "H.265", "desc": "≈ 40 % plus efficace, lecture moins universelle", "eff": 1.4}}
SIZES = [10, 20, 25, 50]


def plan_compress(src, dur, crop, target_mb, codec, mute):
    """Choisit résolution / i/s / débit pour tenir dans target_mb en restant lisible."""
    W0, H0 = (crop[2], crop[3]) if crop else (src["w"], src["h"])
    fps0 = min(src["fps"], 60.0)
    eff = CODECS[codec]["eff"]
    target_kbit = target_mb * 8000 * 0.95                 # 1 Mo = 10^6 octets, 5 % de marge
    audio_k = 0 if (mute or not src["audio"]) else 128
    total_k = target_kbit / max(dur, 0.1)
    if audio_k and total_k < 1200:
        audio_k = 96
    if audio_k and total_k < 500:
        audio_k = 64
    video_k = total_k - audio_k
    s0 = min(W0, H0)
    sides = [s0] + [s for s in (1080, 900, 720, 540, 480, 360) if s < s0]
    hi = [s for s in sides if s >= min(720, s0)]
    lo = [s for s in sides if s < min(720, s0)]
    can30 = fps0 > 34
    order = [(s, fps0) for s in hi] + ([(s, 30.0) for s in hi] if can30 else []) + \
            [(s, fps0) for s in lo] + ([(s, 30.0) for s in lo] if can30 else [])

    def dims(side):
        k = side / s0
        return max(2, round(W0 * k / 2) * 2), max(2, round(H0 * k / 2) * 2)

    def load(side, fps):
        # pixels/s "équivalent 30 i/s" : doubler les i/s coûte ~1,5x (images voisines très semblables)
        w, h = dims(side)
        return w * h * 30 * (fps / 30) ** 0.6

    def bpp(side, fps):
        return video_k * 1000 * eff / load(side, fps)

    verdict, pick = "bad", order[-1]
    good = next((c for c in order if c[0] in hi and bpp(*c) >= GOOD_BPP), None)
    ok = next((c for c in order if (c[0] in hi and bpp(*c) >= OK_BPP)
               or (lo and c[0] == lo[0] and bpp(*c) >= GOOD_BPP)), None)
    if good:
        verdict, pick = "good", good
    elif ok:
        verdict, pick = "ok", ok
    w, h = dims(pick[0])
    fps = pick[1]
    # pas la peine de gonfler le débit au-delà du nécessaire ni de la source
    vk = min(video_k, 0.14 * load(*pick) / eff / 1000)
    if src.get("kbps") and not crop:
        vk = min(vk, max(300, src["kbps"] - audio_k))
    vk = max(vk, 50)
    # durée max par fichier pour rester lisible ET fluide : 720p (ou moins si source plus petite) à i/s d'origine
    ref = load(hi[-1], fps0)
    max_dur = target_kbit * 1000 / (GOOD_BPP * ref / eff + audio_k * 1000)
    parts = max(1, math.ceil(dur / max_dur))
    return {"w": w, "h": h, "fps": fps, "fps0": src["fps"], "video_k": int(vk), "audio_k": audio_k,
            "verdict": verdict, "bpp": bpp(*pick), "max_dur": max_dur, "parts": parts, "dur": dur,
            "codec": codec, "target_mb": target_mb}


class CompressDialog:
    def __init__(self, app):
        self.app = app
        a = app
        self.dur = a.b - a.a
        self.crop = a._effective_crop()
        self.size = 20
        self.codec = "h264"
        top = self.top = tk.Toplevel(a.root)
        top.title(f"Compresser — {APP_NAME}")
        top.configure(bg=T["bar"])
        top.resizable(False, False)
        top.transient(a.root)
        a.cdialog = top
        bg = T["bar"]
        body = tk.Frame(top, bg=bg)
        body.pack(fill="both", padx=24, pady=20)
        tk.Label(body, text="Compresser pour envoyer", bg=bg, fg=T["text"], font=F["big"]).pack(anchor="w")
        src = a.info
        what = "la sélection" if (a.a > 0.01 or a.b < src["duration"] - 0.01) else "la vidéo"
        cw, ch = (self.crop[2], self.crop[3]) if self.crop else (src["w"], src["h"])
        tk.Label(body, bg=bg, fg=T["sub"], font=F["small"], justify="left",
                 text=f"Source : {what} · {tfmt(self.dur)} · {cw}×{ch} · {src['fps']:g} i/s"
                      + (" · rognée" if self.crop else "") + (f" · pivotée de {a.rot}°" if a.rot else "") + (" · sans le son" if a.mute else "")
                 ).pack(anchor="w", pady=(2, 14))

        tk.Label(body, text="Taille maximale", bg=bg, fg=T["text"], font=F["ui_b"]).pack(anchor="w")
        row = tk.Frame(body, bg=bg)
        row.pack(anchor="w", pady=(6, 14))
        self.size_btns = {}
        for s in SIZES:
            b = FButton(row, text=f"{s} Mo", command=lambda s=s: self.set_size(s), bg=bg)
            b.pack(side="left", padx=(0, 4))
            self.size_btns[s] = b
        tk.Label(row, text="ou", bg=bg, fg=T["sub"], font=F["small"]).pack(side="left", padx=6)
        self.ent = tk.Entry(row, width=5, bg=T["win"], fg=T["text"], insertbackground=T["text"],
                            relief="flat", font=F["ui"], highlightthickness=1,
                            highlightbackground=T["border"], highlightcolor=T["accent"])
        self.ent.pack(side="left", ipady=4)
        self.ent.bind("<KeyRelease>", self._custom)
        tk.Label(row, text="Mo", bg=bg, fg=T["sub"], font=F["small"]).pack(side="left", padx=4)

        tk.Label(body, text="Format", bg=bg, fg=T["text"], font=F["ui_b"]).pack(anchor="w")
        row2 = tk.Frame(body, bg=bg)
        row2.pack(anchor="w", pady=(6, 14))
        self.codec_btns = {}
        for k, c in CODECS.items():
            b = FButton(row2, text=f"{c['label']} — {c['desc']}", command=lambda k=k: self.set_codec(k), bg=bg)
            b.pack(anchor="w", pady=1)
            self.codec_btns[k] = b

        self.card = tk.Frame(body, bg=T["win"], highlightthickness=1, highlightbackground=T["border"])
        self.card.pack(fill="x")
        self.lbl_icon = tk.Label(self.card, bg=T["win"], font=F["icon"])
        self.lbl_icon.grid(row=0, column=0, rowspan=2, padx=(14, 10), pady=12, sticky="n")
        self.lbl_verdict = tk.Label(self.card, bg=T["win"], fg=T["text"], font=F["ui_b"], anchor="w")
        self.lbl_verdict.grid(row=0, column=1, sticky="w", pady=(12, 0), padx=(0, 14))
        self.lbl_detail = tk.Label(self.card, bg=T["win"], fg=T["sub"], font=F["small"], anchor="w",
                                   justify="left", wraplength=470)
        self.lbl_detail.grid(row=1, column=1, sticky="w", pady=(2, 12), padx=(0, 14))

        btns = tk.Frame(body, bg=bg)
        btns.pack(fill="x", pady=(18, 0))
        self.btn_go = FButton(btns, IC_SEND, "Compresser", kind="accent", command=self.go, bg=bg)
        self.btn_go.pack(side="right")
        self.btn_split = FButton(btns, text="", command=self.go_split, bg=bg)
        FButton(btns, text="Annuler", command=top.destroy, bg=bg).pack(side="left")
        top.bind("<Escape>", lambda e: top.destroy())
        top.bind("<Return>", lambda e: self.go())
        self.set_size(20)
        self.set_codec("h264")
        top.update_idletasks()
        x = a.root.winfo_rootx() + (a.root.winfo_width() - top.winfo_width()) // 2
        y = a.root.winfo_rooty() + (a.root.winfo_height() - top.winfo_height()) // 3
        top.geometry(f"+{max(0, x)}+{max(0, y)}")
        if T["dark"]:
            try:
                import ctypes
                hwnd = ctypes.windll.user32.GetParent(top.winfo_id())
                ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(ctypes.c_int(1)), 4)
            except Exception:
                pass
        top.grab_set()
        top.focus_set()

    def set_size(self, s):
        self.size = s
        for k, b in self.size_btns.items():
            b.set_on(k == s)
        if self.top.focus_get() is not self.ent:
            self.ent.delete(0, "end")
        self.update()

    def _custom(self, _e):
        try:
            v = float(self.ent.get().replace(",", "."))
        except ValueError:
            return
        if v >= 1:
            self.size = v
            for b in self.size_btns.values():
                b.set_on(False)
            self.update()

    def set_codec(self, k):
        self.codec = k
        for kk, b in self.codec_btns.items():
            b.set_on(kk == k)
        self.update()

    def update(self):
        a = self.app
        p = self.plan = plan_compress(a.info, self.dur, self.crop, self.size, self.codec, a.mute)
        res = f"{p['w']}×{p['h']} · {p['fps']:g} i/s · {p['video_k']} kb/s"
        if p["fps"] < p["fps0"] - 1:
            res += f"  (i/s réduits de {p['fps0']:g} à {p['fps']:g})"
        size = f"{self.size:g} Mo"
        if p["verdict"] == "good":
            col, ic, title = "#3fb950" if T["dark"] else "#1a7f37", IC_CHECK, "Qualité préservée"
            detail = f"Résultat : {res}"
        elif p["verdict"] == "ok":
            col, ic, title = "#d29922" if T["dark"] else "#9a6700", IC_INFO, "Qualité correcte"
            detail = (f"Résultat : {res}\nUn peu de flou possible dans les scènes très chargées. "
                      f"Pour une qualité parfaite : max {tfmt(p['max_dur'])} par fichier.")
        else:
            col, ic, title = "#f85149" if T["dark"] else "#cf222e", IC_WARN, f"Trop long pour {size}"
            detail = (f"Pour rester lisible et fluide : {tfmt(p['max_dur'])} max par fichier de {size}.\n"
                      f"➜ Raccourcissez la sélection, ou découpez en {p['parts']} fichiers "
                      f"de ~{tfmt(self.dur / p['parts'])}.\n(Si vous compressez quand même : {res}, image dégradée.)")
        self.lbl_icon.config(text=ic, fg=col)
        self.lbl_verdict.config(text=title, fg=col)
        self.lbl_detail.config(text=detail)
        if p["verdict"] != "good" and p["parts"] > 1:
            self.btn_split.set_text(f"Découper en {p['parts']} fichiers")
            self.btn_split.pack(side="right", padx=(0, 6))
            self.btn_go.set_text("Compresser quand même" if p["verdict"] == "bad" else "Compresser")
            if p["verdict"] == "bad":
                self.btn_go.kind = "normal"
                self.btn_split.kind = "accent"
            else:
                self.btn_go.kind, self.btn_split.kind = "accent", "normal"
        else:
            self.btn_split.pack_forget()
            self.btn_go.set_text("Compresser")
            self.btn_go.kind = "accent"
        self.btn_go._layout()
        self.btn_split._layout()

    def go(self):
        self.top.destroy()
        self.app.start_compress([(self.app.a, self.dur, self.plan)])

    def go_split(self):
        p, n = self.plan, self.plan["parts"]
        part = self.dur / n
        sub = plan_compress(self.app.info, part, self.crop, self.size, self.codec, self.app.mute)
        self.top.destroy()
        self.app.start_compress([(self.app.a + i * part, part, sub) for i in range(n)])


def _unique(path):
    base, ext = os.path.splitext(path)
    out, n = path, 2
    while os.path.exists(out):
        out, n = f"{base} ({n}){ext}", n + 1
    return out


def _compress_methods():
    def compress_dialog(self):
        if not self.info or self.info["image"] or self._is_audio() or self.exporting:
            return
        self.stop()
        if self.b - self.a < 0.5:
            self.show_toast("Sélection trop courte", icon=IC_INFO)
            return
        CompressDialog(self)

    def start_compress(self, jobs):
        base = os.path.splitext(self.path)[0]
        mb = jobs[0][2]["target_mb"]
        outs = []
        for i, (start, dur, plan) in enumerate(jobs):
            name = f"{base}_{mb:g}Mo.mp4" if len(jobs) == 1 else f"{base}_partie{i + 1}.mp4"
            outs.append(_unique(name))
        self.exporting = True
        self._cancel = False
        self._cproc = None
        for b in (self.btn_copy, self.btn_over, self.btn_comp):
            b.set_enabled(False)
        crop = self._effective_crop()
        threading.Thread(target=self._compress_worker, args=(jobs, outs, crop, self.path, self.mute, self.rot),
                         daemon=True).start()

    def _cancel_compress(self):
        self._cancel = True
        if self._cproc:
            try:
                self._cproc.kill()
            except Exception:
                pass

    def _compress_worker(self, jobs, outs, crop, src, mute, rot=0):
        tmpdir = tempfile.mkdtemp(prefix="mediaeater_")
        results, err = [], ""
        n = len(jobs)
        try:
            for i, ((start, dur, p), out) in enumerate(zip(jobs, outs)):
                limit = p["target_mb"] * 1_000_000
                vk = p["video_k"]
                tmp_out = os.path.join(tmpdir, f"part{i}.mp4")
                for attempt in range(3):
                    vf = rot_filter(rot)
                    if crop:
                        vf.append(f"crop={crop[2]}:{crop[3]}:{crop[0]}:{crop[1]}")
                    vf.append(f"scale={p['w']}:{p['h']}:flags=lanczos")
                    if p["fps"] < p["fps0"] - 0.5:
                        vf.append(f"fps={p['fps']:g}")
                    head = [FFMPEG, "-y", "-hide_banner", "-v", "error", "-nostats", "-progress", "pipe:1",
                            "-ss", f"{start:.3f}", "-i", src, "-t", f"{dur:.3f}", "-map", "0:v:0",
                            "-vf", ",".join(vf)]
                    gop = str(int(round(p["fps"] * 4)))
                    if p["codec"] == "h265":
                        venc = ["-c:v", "libx265", "-preset", "medium", "-b:v", f"{vk}k", "-pix_fmt", "yuv420p",
                                "-tag:v", "hvc1", "-x265-params", "log-level=error"]
                    else:
                        venc = ["-c:v", "libx264", "-preset", "slow", "-b:v", f"{vk}k", "-pix_fmt", "yuv420p",
                                "-profile:v", "high", "-g", gop]
                    venc += ["-passlogfile", os.path.join(tmpdir, "pass")]
                    pass1 = head + venc + ["-pass", "1", "-an", "-f", "null", "NUL"]
                    aud = ["-an"] if (mute or not p["audio_k"]) else \
                        ["-map", "0:a:0?", "-c:a", "aac", "-b:a", f"{p['audio_k']}k", "-ac", "2"]
                    pass2 = head + venc + ["-pass", "2"] + aud + ["-movflags", "+faststart", tmp_out]
                    label = f"Compression{f' {i + 1}/{n}' if n > 1 else ''}"
                    for k, cmd in enumerate((pass1, pass2)):
                        step = f"{label} — passe {k + 1}/2" + (" (réessai)" if attempt else "")
                        self._run_step(cmd, dur, tmpdir, step, (i * 2 + k) / (2 * n), 1 / (2 * n))
                    if not os.path.exists(tmp_out):
                        raise RuntimeError("ffmpeg n'a produit aucun fichier.")
                    size = os.path.getsize(tmp_out)
                    if size <= limit:
                        break
                    vk = int(vk * limit / size * 0.96)
                replace_file(tmp_out, out)
                results.append((out, os.path.getsize(out), os.path.getsize(out) <= limit))
        except Exception as ex:
            err = "Annulé" if self._cancel else str(ex)
        finally:
            for f in os.listdir(tmpdir):
                try:
                    os.remove(os.path.join(tmpdir, f))
                except OSError:
                    pass
            try:
                os.rmdir(tmpdir)
            except OSError:
                pass
        self.q.put(("cdone", (results, err), None, None))

    def _run_step(self, cmd, dur, cwd, label, base, span):
        if self._cancel:
            raise RuntimeError("Annulé")
        self.q.put(("cprog", (label + "…", base), None, None))
        p = self._cproc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                           encoding="utf-8", errors="replace", creationflags=NOWIN, cwd=cwd)
        last = 0
        for line in p.stdout:
            if line.startswith(("out_time_us=", "out_time_ms=")):
                try:
                    f = min(1.0, int(line.split("=")[1]) / 1e6 / dur)
                except ValueError:
                    continue
                if time.time() - last > 0.25:
                    last = time.time()
                    self.q.put(("cprog", (f"{label} — {round((base + f * span) * 100)} %", base + f * span),
                                None, None))
        errtxt = p.stderr.read()
        p.wait()
        self._cproc = None
        if self._cancel:
            raise RuntimeError("Annulé")
        if p.returncode != 0:
            raise RuntimeError(errtxt[-1500:] or f"ffmpeg a échoué (code {p.returncode})")

    def _compress_done(self, results, err):
        self.exporting = False
        for b in (self.btn_copy, self.btn_over, self.btn_comp):
            b.set_enabled(True)
        if err:
            if err == "Annulé":
                self.show_toast("Compression annulée", icon=IC_INFO)
            else:
                self.hide_toast()
                messagebox.showerror(APP_NAME, "La compression a échoué.\n\n" + err)
            return
        mo = lambda s: f"{s / 1_000_000:.1f}".replace(".", ",") + " Mo"
        if len(results) == 1:
            out, size, ok = results[0]
            self.show_toast(f"Compressée — {os.path.basename(out)} · {mo(size)}", link=out, ms=8000)
        else:
            biggest = max(s for _o, s, _k in results)
            self.show_toast(f"{len(results)} fichiers compressés · {mo(biggest)} max", link=results[0][0], ms=8000)
        if not all(ok for _o, _s, ok in results):
            messagebox.showwarning(APP_NAME, "Un fichier dépasse légèrement la taille visée malgré les réessais.")

    for fn in (compress_dialog, start_compress, _cancel_compress, _compress_worker, _run_step, _compress_done):
        setattr(App, fn.__name__, fn)


_compress_methods()


def enable_file_drop(root, out_queue):
    """Glisser-déposer de fichiers sur la fenêtre (WM_DROPFILES de Windows, sans dépendance).
    Le rappel Windows ne touche jamais à Tk : les fichiers passent par la file de l'appli."""
    if os.name != "nt":
        return
    import ctypes
    from ctypes import wintypes
    user32, shell32 = ctypes.windll.user32, ctypes.windll.shell32
    LRESULT = ctypes.c_ssize_t
    WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
    user32.CallWindowProcW.argtypes = [ctypes.c_void_p, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.CallWindowProcW.restype = LRESULT
    user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
    user32.SetWindowLongPtrW.restype = ctypes.c_void_p
    user32.GetParent.argtypes = [wintypes.HWND]
    user32.GetParent.restype = wintypes.HWND
    shell32.DragAcceptFiles.argtypes = [wintypes.HWND, wintypes.BOOL]
    shell32.DragQueryFileW.argtypes = [ctypes.c_void_p, wintypes.UINT, ctypes.c_wchar_p, wintypes.UINT]
    shell32.DragQueryFileW.restype = wintypes.UINT
    shell32.DragFinish.argtypes = [ctypes.c_void_p]
    root.update_idletasks()
    hwnd = user32.GetParent(root.winfo_id())
    old = [None]

    def proc(h, msg, wp, lp):
        if msg == 0x0233:  # WM_DROPFILES
            files = []
            for i in range(shell32.DragQueryFileW(wp, 0xFFFFFFFF, None, 0)):
                n = shell32.DragQueryFileW(wp, i, None, 0)
                buf = ctypes.create_unicode_buffer(n + 1)
                shell32.DragQueryFileW(wp, i, buf, n + 1)
                files.append(buf.value)
            shell32.DragFinish(wp)
            if files:
                out_queue.put(("drop", files, None, None))
            return 0
        return user32.CallWindowProcW(old[0], h, msg, wp, lp)

    cb = WNDPROC(proc)
    root._mediaeater_drop = cb  # garder la référence (sinon le rappel serait libéré)
    old[0] = user32.SetWindowLongPtrW(hwnd, -4, ctypes.cast(cb, ctypes.c_void_p))  # GWLP_WNDPROC
    shell32.DragAcceptFiles(hwnd, True)


def main():
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    root = tk.Tk()
    init_fonts(root)
    try:
        root.iconbitmap(default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "mediaeater.ico"))
    except Exception:
        pass
    if os.name == "nt" and T["dark"]:
        try:
            import ctypes
            root.update()
            hwnd = ctypes.windll.user32.GetParent(root.winfo_id())
            val = ctypes.c_int(1)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(val), 4)
        except Exception:
            pass
    app = App(root, sys.argv[1] if len(sys.argv) > 1 else None)
    if app.auto_update.get():
        root.after(1500, app.check_updates)
    try:
        enable_file_drop(root, app.q)
    except Exception:
        pass
    if os.name == "nt":
        try:
            if not shell_opted_out() and not shell_installed():
                install_shell()
                if len(sys.argv) <= 1:
                    root.after(400, lambda: app.show_toast("MediaEater est ajouté au clic droit : Ouvrir avec ➜ MediaEater", ms=7000))
        except Exception as ex:
            msg = f"Clic droit Windows non modifié : {ex}"
            root.after(400, lambda: app.show_toast(msg, icon=IC_WARN, ms=9000))
    root.mainloop()


if __name__ == "__main__":
    main()
