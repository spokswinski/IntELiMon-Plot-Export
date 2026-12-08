# IntELiMon plot location export tool (v0.3)

Windows desktop tool (.exe) that takes **one** Shapefile, KML or KMZ of plot
points in any datum or projection, reprojects it to **EPSG:3857 (Web Mercator)**
and writes a three-column CSV:

| Column | Content |
|---|---|
| `site` | 5-character site code typed in the tool |
| `plot` | 4-character plot ID from the attribute column you pick |
| `geom` | 2D WKT point in EPSG:3857, e.g. `POINT (-11836509.885 4282320.589)` (Z is always dropped) |

Output file: `<SITE>_plot_locations.csv` in the chosen folder (the tool asks before replacing an existing one).

## Workflow (GUI)
1. **Input file**: Browse to a .shp, .kml or .kmz. The tool shows the source CRS, feature count and geometry type.
2. **Output folder**: defaults to the input file's folder.
3. **Site code**: limited to 5 characters, with a live counter.
4. **Plot ID column**: dropdown of the file's attribute columns. A column containing "plot" (or "Name" in KML) is preselected. A preview shows the first values and flags any that aren't 4 characters.
5. **Export plot locations**.

## Validation rules (the export stops with a clear message)
- Site code must be exactly 5 characters.
- Every plot value must be exactly 4 characters. Blank values count as invalid. The error lists the offending rows. Values aren't padded, so `1` stays `1` and fails; store IDs as text like `0001`.
- Points only. Polygons and lines reject the file. A MultiPoint holding a single point is accepted.
- A shapefile without a `.prj` is rejected, because its datum is unknown. KML/KMZ are always WGS84 by spec.
- Points beyond about ±85° latitude are rejected because they're invalid in Web Mercator.

Not blocking: duplicate plot IDs are noted in the log.

## Datum accuracy (CONUS and Alaska)
The tool bundles 63 datum-shift grids (about 11 MB) in `proj_grids/`:
- **NADCON grids:** NAD27 to NAD83 for CONUS, Alaska, and the St. George, St. Paul and St. Lawrence Island datums.
- **HARN/HPGN grids:** every state's HARN grid.
- **Canadian NTv2 grids:** PROJ prefers these near the border.

A dense test sweep (935 points across CONUS and Alaska, including the Aleutians west of 180°) found the best available datum shift everywhere for NAD27, NAD83, NAD83(HARN) and NAD83(2011).
Expected accuracy is about 1–2 m for NAD83 variants and a few metres for NAD27. Without the grids, NAD27 in Alaska is off by 2–30 m and island datums by up to about 180 m.

WGS datums: WGS 84 and all its GPS realizations (G730 through G2296) pass straight through. WGS 72 and WGS 72BE get their published shifts (8–20 m).

The tool shows a warning before export and lets you cancel in two cases:
- A file's datum lacks its best grid (rare outside the US).
- No published shift exists at all and PROJ would apply none (e.g. WGS 66, obscure local datums).
Note: EPSG:3857 is WGS84-based, so ~1–2 m of NAD83/WGS84 ambiguity is inherent to the output. It's fine for navigating to plots but isn't survey-grade.

## Branding
The window uses the IntELiMon DST's "Aurora Glass" look:
- **Colors:** navy background, aurora header band, mint `#8ff0e2` accent.
- **Fonts:** Sora headings and Inter body text.
- **Logos:** the IntELiMon hex logo, the NMC CAFES logo, and the DST's sponsor plate (USGS, FWS, USFS, BIA, NPS, SERDP/ESTCP).

Everything lives in `assets/`:
| File | Use |
|---|---|
| `intelimon_logo.png`, `cafes_logo.png`, `sponsor_*.png` | Pre-sized logos (Tk can't resample smoothly) |
| `header_bg.png` | Pre-rendered aurora gradient for the header |
| `intelimon.ico` | Window and .exe icon |
| `fonts/IMN*.ttf` | Static Sora/Inter instances (SIL OFL, licences included). Loaded privately at runtime, nothing is installed |

If an asset is missing the app still runs, falling back to Segoe UI and text labels. Tk limitations vs. the DST: cards have square corners and no blur.

## Run from source
```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python intelimon_plot_export.py                                # GUI
python intelimon_plot_export.py in.shp C:\out VALLE PLOT_ID    # CLI
```

## Build the .exe (on Windows)
Double-click **`build_exe.bat`**. It creates an isolated `.venv`, installs the pinned libraries and builds a **single-file** `dist\IntELiMonPlotExport.exe` (about 100 MB, no Python needed to run it). See **INSTALL.md** for step-by-step build and deployment instructions.

## Tested
- [x] UTM NAD83 shapefile → correct 3857 coordinates, Z dropped
- [x] KML with a single-point MultiPoint → accepted
- [x] Plot IDs not 4 characters → export stops and lists the rows
- [x] Polygon file → rejected; bad site code → rejected; missing file → clear error
- [x] Branded GUI (v0.3) opens, loads a file, fills the column dropdown and preview, exports (Linux/Tk)
- [x] NAD27 in NM, WA, ME, FL Keys, Fairbanks, Juneau, Utqiagvik, Adak, Attu, St. Paul Island: grid-based shift, no warning
- [x] NAD27 UTM 6N and NAD83 Alaska Albers convert cleanly
- [x] Single-file PyInstaller build (Linux) runs with an empty environment; NAD27 Alaska/NM output identical to the script, so bundled grids load
- [ ] Single-file .exe on a clean Windows machine
