# IntELiMon plot location export tool
# Copyright (C) 2026 New Mexico Consortium (NMC CAFES)
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.
"""
IntELiMon plot location export tool

Reads one Shapefile / KML / KMZ of plot points in any datum/projection,
reprojects to EPSG:3857 (Web Mercator) and writes a CSV with exactly three
columns:

    site  - 5-character site code typed by the user
    plot  - 4-character plot identifier taken from a chosen attribute column
    geom  - WKT 2D point, "POINT (x y)" in EPSG:3857 (Z is always dropped)

Rules
- Point features only. Any polygon/line feature rejects the file.
  (A MultiPoint holding a single point is accepted as that point.)
- Every plot value must be exactly 4 characters; otherwise the export stops
  and the offending rows are listed.

Build to .exe: see README.md (PyInstaller).
"""
import os
import sys
import queue
import tempfile
import threading
import warnings
import zipfile
from pathlib import Path

APP_NAME = "IntELiMon plot location export tool"
APP_VERSION = "0.3"

# IntELiMon DST "Aurora Glass" palette (from app/styles/main.scss)
IMN_BG = "#0b1120"        # page background
IMN_BODY = "#0f1730"      # body behind cards
IMN_PANEL = "#18213f"     # card ("frosted glass", flattened for Tk)
IMN_FIELD = "#111933"     # input fields
IMN_LOG = "#0d1428"       # log / footer band
IMN_BORDER = "#2e3a5f"
IMN_BTN = "#25304f"
IMN_BTN_HOVER = "#2f3b60"
IMN_TEXT = "#eef3ff"
IMN_DIM = "#9ea6ba"       # rgba(238,243,255,.62) over the panel
IMN_ACCENT = "#8ff0e2"    # mint
IMN_ACCENT_HOVER = "#b4f6ec"
IMN_ERR = "#ff9b8a"


def resource_path(name: str) -> Path:
    """File next to the script, or inside the PyInstaller bundle."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / name


# --- Make PROJ / GDAL data findable when frozen by PyInstaller ---------------
def _fix_frozen_data_paths():
    if not getattr(sys, "frozen", False):
        return
    base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    proj = base / "pyproj" / "proj_dir" / "share" / "proj"
    gdal = base / "pyogrio" / "gdal_data"
    if proj.exists():
        os.environ.setdefault("PROJ_DATA", str(proj))
        os.environ.setdefault("PROJ_LIB", str(proj))
    if gdal.exists():
        os.environ.setdefault("GDAL_DATA", str(gdal))


_fix_frozen_data_paths()
warnings.filterwarnings("ignore", message="Best transformation is not available")

import pandas as pd  # noqa: E402
import geopandas as gpd  # noqa: E402
import pyogrio  # noqa: E402
import shapely  # noqa: E402
from pyproj import CRS  # noqa: E402
from pyproj import datadir as _proj_datadir  # noqa: E402
from pyproj.aoi import AreaOfInterest  # noqa: E402
from pyproj.transformer import TransformerGroup  # noqa: E402

# Bundled datum-shift grids (NADCON for NAD27 in CONUS + Alaska, Alaska
# island datums, Canadian NTv2 for the border). Fetched by fetch_grids.py.
GRID_DIR = resource_path("proj_grids")
if GRID_DIR.is_dir():
    _proj_datadir.append_data_dir(str(GRID_DIR))

TARGET_CRS = CRS.from_epsg(3857)
WGS84 = CRS.from_epsg(4326)
SUPPORTED = (".shp", ".kml", ".kmz")
SITE_LEN = 5
PLOT_LEN = 4
PRECISION = 3  # decimal places in metres (mm)


class ExportError(Exception):
    """Problem the user can fix; message is shown as-is."""


# ============================================================================
# Core logic (no GUI dependency)
# ============================================================================
class _Source:
    """Context manager: resolves KMZ to a temporary KML."""

    def __init__(self, path):
        self.path = Path(path)
        self._tmp = None

    def __enter__(self) -> Path:
        if self.path.suffix.lower() != ".kmz":
            return self.path
        self._tmp = tempfile.TemporaryDirectory()
        with zipfile.ZipFile(self.path) as z:
            kmls = [n for n in z.namelist() if n.lower().endswith(".kml")]
            if not kmls:
                raise ExportError("No .kml file found inside the KMZ.")
            name = "doc.kml" if "doc.kml" in kmls else kmls[0]
            z.extract(name, self._tmp.name)
            return Path(self._tmp.name) / name

    def __exit__(self, *exc):
        if self._tmp:
            self._tmp.cleanup()


def load_layer(path) -> gpd.GeoDataFrame:
    """Read every layer of the file into one GeoDataFrame with a known CRS."""
    path = Path(path)
    if not path.exists():
        raise ExportError(f"File not found: {path}")
    if path.suffix.lower() not in SUPPORTED:
        raise ExportError(f"Unsupported file type: {path.suffix}")
    is_kml = path.suffix.lower() in (".kml", ".kmz")
    with _Source(path) as src:
        frames = []
        for lname in [row[0] for row in pyogrio.list_layers(src)]:
            g = gpd.read_file(src, layer=lname, engine="pyogrio")
            if g.empty:
                continue
            if g.crs is None:
                if is_kml:
                    g = g.set_crs(WGS84)  # KML is WGS84 by spec
                else:
                    raise ExportError(
                        "This shapefile has no .prj file, so its coordinate "
                        "system is unknown. Add the .prj and try again.")
            frames.append(g)
    if not frames:
        raise ExportError("The file has no features.")
    crs = frames[0].crs
    frames = [f if f.crs == crs else f.to_crs(crs) for f in frames]
    return gpd.GeoDataFrame(pd.concat(frames, ignore_index=True), crs=crs)


def attribute_columns(gdf) -> list:
    return [c for c in gdf.columns if c != gdf.geometry.name]


def _plot_text(v):
    """Attribute value -> string. 12.0 (float from a shapefile) -> '12'."""
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v).strip()


def _row_label(i):
    return f"row {i + 1}"


def build_table(gdf, site: str, plot_col: str) -> pd.DataFrame:
    """Validate and return the site/plot/geom DataFrame."""
    site = (site or "").strip()
    if len(site) != SITE_LEN:
        raise ExportError(f"Site code must be exactly {SITE_LEN} characters "
                          f"(you entered {len(site)}).")
    if plot_col not in gdf.columns:
        raise ExportError(f"Column '{plot_col}' isn't in this file.")

    # ---- geometry: points only ----
    geoms = gdf.geometry.values
    gtypes = shapely.get_type_id(geoms)  # 0 = Point, 4 = MultiPoint
    single_multi = (gtypes == 4) & (shapely.get_num_geometries(geoms) == 1)
    geoms = geoms.copy()
    if single_multi.any():
        geoms[single_multi] = shapely.get_geometry(geoms[single_multi], 0)
        gtypes = shapely.get_type_id(geoms)
    missing = shapely.is_missing(geoms) | shapely.is_empty(geoms)
    if missing.any():
        rows = [_row_label(i) for i in missing.nonzero()[0][:10]]
        raise ExportError("Some features have no geometry: " + ", ".join(rows))
    not_pt = gtypes != 0
    if not_pt.any():
        kinds = sorted(set(shapely.get_type_id(geoms[not_pt]).tolist()))
        names = {1: "LineString", 2: "LinearRing", 3: "Polygon",
                 4: "MultiPoint", 5: "MultiLineString", 6: "MultiPolygon",
                 7: "GeometryCollection"}
        raise ExportError(
            f"This file has {int(not_pt.sum())} non-point feature(s) "
            f"({', '.join(names.get(k, str(k)) for k in kinds)}). "
            "Only point plot locations can be exported.")

    # ---- plot IDs: exactly 4 characters ----
    plots = [_plot_text(v) for v in gdf[plot_col].tolist()]
    bad = [(i, p) for i, p in enumerate(plots)
           if p is None or len(p) != PLOT_LEN]
    if bad:
        shown = "\n".join(
            f"  {_row_label(i)}: {'(blank)' if p is None else repr(p)}"
            for i, p in bad[:15])
        more = f"\n  …and {len(bad) - 15} more" if len(bad) > 15 else ""
        raise ExportError(
            f"{len(bad)} plot value(s) in '{plot_col}' aren't exactly "
            f"{PLOT_LEN} characters:\n{shown}{more}")

    # ---- reproject + 2D WKT ----
    pts = gpd.GeoSeries(geoms, crs=gdf.crs).to_crs(TARGET_CRS).values
    pts = shapely.force_2d(pts)
    xy = shapely.get_coordinates(pts)
    if not pd.DataFrame(xy).map(lambda v: abs(v) < 2.1e7).all().all():
        raise ExportError("Some points fall outside Web Mercator's valid "
                          "range (beyond ±85° latitude).")
    wkt = shapely.to_wkt(pts, rounding_precision=PRECISION, trim=False)

    dupes = pd.Series(plots)[pd.Series(plots).duplicated()].unique().tolist()
    table = pd.DataFrame({"site": site, "plot": plots, "geom": wkt})
    table.attrs["duplicate_plots"] = dupes
    return table


def describe(gdf) -> str:
    crs = gdf.crs
    types = ", ".join(sorted(set(gdf.geom_type.dropna())))
    return (f"Source CRS: {crs.name} (EPSG:{crs.to_epsg() or '?'}) · "
            f"{len(gdf):,} features · {types or 'no geometry'}")


def _wgs84_bounds(gdf):
    """Lon/lat extent of the data (datum shift is irrelevant at this scale)."""
    b = gdf.geometry.to_crs(WGS84).total_bounds
    pad = 0.01
    return AreaOfInterest(max(-180, b[0] - pad), max(-90, b[1] - pad),
                          min(180, b[2] + pad), min(90, b[3] + pad))


def datum_warning(gdf):
    """Message if the best datum shift for where the data sits is unavailable."""
    try:
        tg = TransformerGroup(gdf.crs, TARGET_CRS, always_xy=True,
                              area_of_interest=_wgs84_bounds(gdf))
    except Exception:
        return None
    if tg.transformers and "ballpark" in tg.transformers[0].description.lower():
        return (f"There's no published datum shift from {gdf.crs.name} to "
                "WGS 84, so coordinates would be converted without one. "
                "Results could be off by tens to hundreds of metres.")
    if tg.best_available:
        return None
    grids = sorted({g.short_name for op in tg.unavailable_operations[:1]
                    for g in op.grids if not g.available})
    return (f"The most accurate datum shift from {gdf.crs.name} needs a grid "
            f"file that isn't installed ({', '.join(grids) or 'unknown'}). "
            "A lower-accuracy fallback would be used, which can be off by "
            "tens of metres or more.")


def output_name(site: str) -> str:
    return f"{site.strip()}_plot_locations.csv"


def export(path, out_dir, site, plot_col, log=print) -> Path:
    gdf = load_layer(path)
    log(describe(gdf))
    table = build_table(gdf, site, plot_col)
    w = datum_warning(gdf)
    if w:
        log(w)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / output_name(site)
    table.to_csv(target, index=False, encoding="utf-8")
    if table.attrs.get("duplicate_plots"):
        log("Note: duplicate plot IDs: "
            + ", ".join(table.attrs["duplicate_plots"][:10]))
    log(f"Reprojected {len(table):,} points to EPSG:3857")
    log(f"Saved {target.name}")
    return target


# ============================================================================
# GUI (tkinter) - IntELiMon DST "Aurora Glass" branding
# ============================================================================
SPONSORS = ["sponsor_usgs.png", "sponsor_fws.png", "sponsor_usfs.png",
            "sponsor_bia.png", "sponsor_nps.png", "sponsor_serdp.png"]
FONT_FILES = ["IMNSoraExtraBold.ttf", "IMNSoraSemiBold.ttf",
              "IMNInter.ttf", "IMNInterSemiBold.ttf"]


def asset(name: str) -> Path:
    return resource_path("assets") / name


def _load_private_fonts():
    """Register bundled Sora/Inter for this process only (Windows)."""
    if not sys.platform.startswith("win"):
        return
    try:
        import ctypes
        fr_private = 0x10
        for f in FONT_FILES:
            p = asset("fonts") / f
            if p.exists():
                ctypes.windll.gdi32.AddFontResourceExW(str(p), fr_private, 0)
    except Exception:
        pass


def _dark_title_bar(root):
    """Ask Windows 10/11 for a dark title bar to match the theme."""
    if not sys.platform.startswith("win"):
        return
    try:
        import ctypes
        root.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id())
        val = ctypes.c_int(1)
        for attr in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE (new, old)
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(
                    hwnd, attr, ctypes.byref(val), ctypes.sizeof(val)) == 0:
                break
    except Exception:
        pass


def _spaced(text: str) -> str:
    """Letter-spaced caps, like the DST's .imn-brand-sub (Tk has no tracking)."""
    return " ".join(" " if ch == " " else ch for ch in text.upper())


def _round_rect(canvas, x1, y1, x2, y2, r, **kw):
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
           x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return canvas.create_polygon(pts, smooth=True, **kw)


def run_gui():
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk, font as tkfont

    _load_private_fonts()
    root = tk.Tk()
    root.title(APP_NAME)
    root.geometry("680x760")
    root.minsize(600, 720)
    root.configure(bg=IMN_BODY)
    ico = asset("intelimon.ico")
    if ico.exists() and sys.platform.startswith("win"):
        try:
            root.iconbitmap(str(ico))
        except tk.TclError:
            pass
    _dark_title_bar(root)

    # ---------------- fonts ----------------
    fams = set(tkfont.families(root))

    def fnt(family, size, fallback_weight="normal"):
        if family in fams:
            return (family, size)
        base = "Segoe UI" if sys.platform.startswith("win") else "DejaVu Sans"
        return (base, size, fallback_weight)

    F_TITLE = fnt("IMN Sora ExtraBold", 18, "bold")
    F_LABEL = fnt("IMN Sora SemiBold", 10, "bold")
    F_GO = fnt("IMN Sora ExtraBold", 11, "bold")
    F_BODY = fnt("IMN Inter", 10)
    F_BTN = fnt("IMN Inter SemiBold", 10, "bold")
    F_HINT = fnt("IMN Inter", 9)
    F_SUB = fnt("IMN Inter SemiBold", 8, "bold")
    F_MONO = ("Consolas", 10) if sys.platform.startswith("win") \
        else ("DejaVu Sans Mono", 9)

    # ---------------- ttk theme ----------------
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", background=IMN_PANEL, foreground=IMN_TEXT,
                    font=F_BODY, bordercolor=IMN_BORDER,
                    lightcolor=IMN_BORDER, darkcolor=IMN_BORDER,
                    troughcolor=IMN_FIELD, focuscolor=IMN_ACCENT)
    style.configure("TEntry", fieldbackground=IMN_FIELD, foreground=IMN_TEXT,
                    insertcolor=IMN_ACCENT, padding=(8, 6),
                    selectbackground="#2b4a63", selectforeground=IMN_TEXT)
    style.map("TEntry",
              fieldbackground=[("readonly", IMN_FIELD)],
              bordercolor=[("focus", IMN_ACCENT)],
              lightcolor=[("focus", IMN_ACCENT)])
    style.configure("TCombobox", fieldbackground=IMN_FIELD,
                    background=IMN_BTN, foreground=IMN_TEXT,
                    arrowcolor=IMN_TEXT, padding=(8, 5),
                    selectbackground=IMN_FIELD, selectforeground=IMN_TEXT)
    style.map("TCombobox",
              fieldbackground=[("readonly", IMN_FIELD)],
              foreground=[("readonly", IMN_TEXT)],
              background=[("active", IMN_BTN_HOVER), ("readonly", IMN_BTN)],
              bordercolor=[("focus", IMN_ACCENT)],
              selectbackground=[("readonly", IMN_FIELD)],
              selectforeground=[("readonly", IMN_TEXT)])
    root.option_add("*TCombobox*Listbox.background", IMN_FIELD)
    root.option_add("*TCombobox*Listbox.foreground", IMN_TEXT)
    root.option_add("*TCombobox*Listbox.selectBackground", "#244a52")
    root.option_add("*TCombobox*Listbox.selectForeground", IMN_TEXT)
    root.option_add("*TCombobox*Listbox.font", F_BODY)
    style.configure("TButton", background=IMN_BTN, foreground=IMN_TEXT,
                    font=F_BTN, padding=(14, 6), borderwidth=1,
                    bordercolor="#3a4770", lightcolor=IMN_BTN,
                    darkcolor=IMN_BTN, focusthickness=0)
    style.map("TButton",
              background=[("disabled", IMN_PANEL), ("pressed", IMN_BORDER),
                          ("active", IMN_BTN_HOVER)],
              lightcolor=[("active", IMN_BTN_HOVER)],
              darkcolor=[("active", IMN_BTN_HOVER)])
    style.configure("Accent.TButton", background=IMN_ACCENT,
                    foreground=IMN_BG, font=F_GO, padding=(20, 9),
                    bordercolor=IMN_ACCENT, lightcolor=IMN_ACCENT,
                    darkcolor=IMN_ACCENT)
    style.map("Accent.TButton",
              background=[("disabled", "#4f7f7a"), ("pressed", "#6fd8c9"),
                          ("active", IMN_ACCENT_HOVER)],
              foreground=[("disabled", "#1c2a3a")],
              lightcolor=[("active", IMN_ACCENT_HOVER)],
              darkcolor=[("active", IMN_ACCENT_HOVER)],
              bordercolor=[("active", IMN_ACCENT_HOVER)])
    style.configure("Accent.Horizontal.TProgressbar", background=IMN_ACCENT,
                    troughcolor=IMN_PANEL, bordercolor=IMN_BORDER,
                    lightcolor=IMN_ACCENT, darkcolor=IMN_ACCENT, thickness=8)

    images = {}  # keep PhotoImage references alive

    def img(name):
        p = asset(name)
        if name not in images and p.exists():
            try:
                images[name] = tk.PhotoImage(file=str(p))
            except tk.TclError:
                images[name] = None
        return images.get(name)

    # ---------------- header (aurora band) ----------------
    HEADER_H = 96
    header = tk.Canvas(root, height=HEADER_H, bg=IMN_BG, highlightthickness=0)
    header.pack(fill="x")
    if img("header_bg.png"):
        header.create_image(0, 0, image=img("header_bg.png"), anchor="nw")
    x = 20
    if img("intelimon_logo.png"):
        header.create_image(x, HEADER_H // 2, image=img("intelimon_logo.png"),
                            anchor="w")
        x += img("intelimon_logo.png").width() + 14
    header.create_text(x, HEADER_H // 2 - 9, text="IntELiMon", anchor="w",
                       fill=IMN_TEXT, font=F_TITLE)
    header.create_text(x + 1, HEADER_H // 2 + 17,
                       text=_spaced("Plot location export tool"),
                       anchor="w", fill="#aab3c8", font=F_SUB)
    header.create_line(0, HEADER_H - 1, 4000, HEADER_H - 1, fill="#3d4a6b")

    def draw_header_right(_event=None):
        header.delete("right")
        w = header.winfo_width()
        cafes = img("cafes_logo.png")
        right = w - 18
        if cafes:
            pw, ph = cafes.width() + 20, cafes.height() + 12
            top = (HEADER_H - ph) // 2 - 6
            _round_rect(header, right - pw, top, right, top + ph, 10,
                        fill="#f7f9fc", outline="", tags="right")
            header.create_image(right - pw // 2, top + ph // 2, image=cafes,
                                tags="right")
            header.create_text(right, top + ph + 11, text=f"v{APP_VERSION}",
                               anchor="e", fill="#aab3c8", font=F_HINT,
                               tags="right")
        else:
            header.create_text(right, HEADER_H // 2,
                               text=f"NMC CAFES\nv{APP_VERSION}", anchor="e",
                               justify="right", fill="#aab3c8", font=F_HINT,
                               tags="right")
    header.bind("<Configure>", draw_header_right)

    # ---------------- footer (sponsor plate) ----------------
    footer = tk.Canvas(root, height=58, bg=IMN_LOG, highlightthickness=0)
    footer.pack(side="bottom", fill="x")

    def draw_footer(_event=None):
        footer.delete("all")
        w = footer.winfo_width()
        footer.create_line(0, 0, w, 0, fill="#3d4a6b")
        logos = [img(s) for s in SPONSORS if img(s)]
        if not logos:
            return
        gap, padx = 22, 20
        total = sum(i.width() for i in logos) + gap * (len(logos) - 1)
        pw = total + 2 * padx
        x0 = (w - pw) // 2
        _round_rect(footer, x0, 8, x0 + pw, 50, 10, fill="#f7f9fc",
                    outline="")
        cx = x0 + padx
        for i in logos:
            footer.create_image(cx, 29, image=i, anchor="w")
            cx += i.width() + gap
    footer.bind("<Configure>", draw_footer)

    # ---------------- body ----------------
    body = tk.Frame(root, bg=IMN_BODY, padx=18, pady=14)
    body.pack(fill="both", expand=True)
    body.columnconfigure(0, weight=1, uniform="col")
    body.columnconfigure(1, weight=1, uniform="col")

    def card(row, col=0, span=2, padx=(0, 0)):
        c = tk.Frame(body, bg=IMN_PANEL, highlightthickness=1,
                     highlightbackground=IMN_BORDER, highlightcolor=IMN_BORDER,
                     padx=14, pady=10)
        c.grid(row=row, column=col, columnspan=span, sticky="nsew",
               padx=padx, pady=(0, 10))
        c.columnconfigure(0, weight=1)
        return c

    def label(parent, text, row):
        tk.Label(parent, text=text, bg=IMN_PANEL, fg=IMN_TEXT,
                 font=F_LABEL).grid(row=row, column=0, columnspan=2,
                                    sticky="w", pady=(0, 6))

    def hint(parent, row):
        lab = tk.Label(parent, text="", bg=IMN_PANEL, fg=IMN_DIM,
                       font=F_HINT, anchor="w", justify="left")
        lab.grid(row=row, column=0, columnspan=2, sticky="ew", pady=(5, 0))
        return lab

    def set_hint(lab, text, err=False):
        lab.config(text=text, fg=IMN_ERR if err else IMN_DIM)

    state = {"gdf": None}
    in_var, out_var = tk.StringVar(), tk.StringVar()
    site_var, plot_var = tk.StringVar(), tk.StringVar()
    msgs: "queue.Queue[tuple]" = queue.Queue()

    # 1. input
    c1 = card(0)
    label(c1, "1. Input file (.shp, .kml, .kmz)", 0)
    ttk.Entry(c1, textvariable=in_var, state="readonly").grid(
        row=1, column=0, sticky="ew")
    in_info = hint(c1, 2)
    set_hint(in_info, "Choose a shapefile, KML or KMZ of plot points")

    # 2. output
    c2 = card(1)
    label(c2, "2. Output folder", 0)
    ttk.Entry(c2, textvariable=out_var).grid(row=1, column=0, sticky="ew")

    # 3. site code
    c3 = card(2, 0, 1, padx=(0, 6))
    label(c3, f"3. Site code ({SITE_LEN} characters)", 0)
    vcmd = (root.register(lambda p: len(p) <= SITE_LEN), "%P")
    site_entry = ttk.Entry(c3, textvariable=site_var, validate="key",
                           validatecommand=vcmd,
                           font=(F_MONO[0], F_MONO[1] + 1))
    site_entry.grid(row=1, column=0, sticky="ew")
    site_hint = hint(c3, 2)
    set_hint(site_hint, f"0 / {SITE_LEN}")

    # 4. plot column
    c4 = card(2, 1, 1, padx=(6, 0))
    label(c4, "4. Plot ID column", 0)
    plot_combo = ttk.Combobox(c4, textvariable=plot_var, state="readonly",
                              font=F_BODY)
    plot_combo.grid(row=1, column=0, sticky="ew")
    plot_hint = hint(c4, 2)
    set_hint(plot_hint, "Choose an input file first")

    def on_site(*_):
        n = len(site_var.get().strip())
        set_hint(site_hint, f"{n} / {SITE_LEN}", err=n not in (0, SITE_LEN))
    site_var.trace_add("write", on_site)

    def on_plot(*_):
        gdf, col = state["gdf"], plot_var.get()
        if gdf is None or not col:
            return
        vals = [_plot_text(v) for v in gdf[col]]
        sample = [v if v is not None else "(blank)" for v in vals[:3]]
        bad = sum(1 for v in vals if v is None or len(v) != PLOT_LEN)
        text = "Preview: " + ", ".join(sample) + ("…" if len(vals) > 3 else "")
        if bad:
            text += f"  ({bad} not {PLOT_LEN} chars)"
        set_hint(plot_hint, text, err=bool(bad))
    plot_combo.bind("<<ComboboxSelected>>", on_plot)

    def pick_input():
        p = filedialog.askopenfilename(
            title="Choose plot locations file",
            filetypes=[("Plot files", "*.shp *.kml *.kmz"),
                       ("Shapefile", "*.shp"), ("KML / KMZ", "*.kml *.kmz")])
        if not p:
            return
        in_var.set(p)
        state["gdf"] = None
        plot_combo.config(values=[])
        plot_var.set("")
        try:
            root.config(cursor="watch")
            root.update_idletasks()
            gdf = load_layer(p)
        except Exception as e:  # show the problem, keep the app alive
            set_hint(in_info, str(e), err=True)
            set_hint(plot_hint, "Choose an input file first")
            return
        finally:
            root.config(cursor="")
        state["gdf"] = gdf
        set_hint(in_info, describe(gdf))
        cols = attribute_columns(gdf)
        plot_combo.config(values=cols)
        guess = next((c for c in cols if "plot" in c.lower()), None)
        guess = guess or next((c for c in cols if c.lower() == "name"), None)
        if guess:
            plot_var.set(guess)
            on_plot()
        else:
            set_hint(plot_hint, "Choose the column holding plot IDs")
        if not out_var.get():
            out_var.set(str(Path(p).parent))

    ttk.Button(c1, text="Browse…", command=pick_input).grid(
        row=1, column=1, padx=(8, 0))
    ttk.Button(c2, text="Browse…", command=lambda: out_var.set(
        filedialog.askdirectory(title="Export folder") or out_var.get())
    ).grid(row=1, column=1, padx=(8, 0))

    # run row
    r5 = tk.Frame(body, bg=IMN_BODY)
    r5.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(2, 12))
    r5.columnconfigure(1, weight=1)
    run_btn = ttk.Button(r5, text="Export plot locations",
                         style="Accent.TButton", cursor="hand2")
    run_btn.grid(row=0, column=0)
    prog = ttk.Progressbar(r5, mode="determinate", value=0,
                           style="Accent.Horizontal.TProgressbar")
    prog.grid(row=0, column=1, sticky="ew", padx=(14, 0))

    # log
    body.rowconfigure(4, weight=1)
    logbox = tk.Text(body, height=5, state="disabled", wrap="word",
                     font=F_MONO, relief="flat", bg=IMN_LOG, fg="#c3cadb",
                     highlightthickness=1, highlightbackground=IMN_BORDER,
                     highlightcolor=IMN_BORDER, padx=12, pady=8,
                     insertbackground=IMN_ACCENT, selectbackground="#2b4a63")
    logbox.grid(row=4, column=0, columnspan=2, sticky="nsew")
    logbox.tag_configure("ok", foreground=IMN_ACCENT)
    logbox.tag_configure("err", foreground=IMN_ERR)

    def log(text, tag=None):
        msgs.put(("log", (text, tag)))

    def start():
        errs = []
        if state["gdf"] is None:
            errs.append("Choose a valid input file.")
        if not out_var.get().strip():
            errs.append("Choose an output folder.")
        if len(site_var.get().strip()) != SITE_LEN:
            errs.append(f"Enter a {SITE_LEN}-character site code.")
        if not plot_var.get():
            errs.append("Choose the plot ID column.")
        if errs:
            messagebox.showwarning(APP_NAME, "\n".join(errs))
            return
        w = datum_warning(state["gdf"])
        if w and not messagebox.askyesno(
                APP_NAME, w + "\n\nExport anyway?", icon="warning"):
            return
        target = Path(out_var.get().strip()) / output_name(site_var.get())
        if target.exists() and not messagebox.askyesno(
                APP_NAME, f"{target.name} already exists. Replace it?"):
            return
        run_btn.state(["disabled"])
        prog.config(mode="indeterminate")
        prog.start(12)
        logbox.config(state="normal")
        logbox.delete("1.0", "end")
        logbox.config(state="disabled")
        args = (in_var.get(), out_var.get().strip(), site_var.get().strip(),
                plot_var.get())

        def worker():
            try:
                t = export(*args, log=log)
                msgs.put(("done", (True, str(t))))
            except ExportError as e:
                msgs.put(("done", (False, str(e))))
            except Exception as e:
                msgs.put(("done", (False, f"Unexpected error: {e}")))
        threading.Thread(target=worker, daemon=True).start()

    run_btn.config(command=start)

    def write_log(text, tag=None):
        if tag is None and text.startswith("Saved "):
            tag = "ok"
        logbox.config(state="normal")
        logbox.insert("end", text + "\n", tag or ())
        logbox.see("end")
        logbox.config(state="disabled")

    def poll():
        try:
            while True:
                kind, val = msgs.get_nowait()
                if kind == "log":
                    write_log(*val) if isinstance(val, tuple) else write_log(val)
                elif kind == "done":
                    prog.stop()
                    prog.config(mode="determinate", value=100 if val[0] else 0)
                    run_btn.state(["!disabled"])
                    ok, text = val
                    if ok:
                        messagebox.showinfo(APP_NAME, f"Saved:\n{text}")
                    else:
                        write_log(text, "err")
                        messagebox.showerror(APP_NAME, text)
        except queue.Empty:
            pass
        root.after(100, poll)

    poll()
    root.mainloop()


if __name__ == "__main__":
    # CLI: intelimon_plot_export.py INPUT OUTDIR SITE PLOTCOLUMN
    if len(sys.argv) == 5:
        try:
            export(*sys.argv[1:])
        except ExportError as e:
            print(f"Export stopped: {e}")
            sys.exit(1)
    else:
        run_gui()
