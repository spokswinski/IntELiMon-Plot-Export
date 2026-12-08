# IntELiMon plot location export tool

A small Windows program for IntELiMon field crews and analysts. It takes a
Shapefile, KML or KMZ of plot points **in any datum or projection**, reprojects
them to **EPSG:3857 (Web Mercator)** and writes a three-column CSV of
`site`, `plot` and `geom` (WKT point).

![IntELiMon plot location export tool after an export](docs/screenshot.png)

**Current version:** 0.3 · **Platform:** 64-bit Windows 10 / 11 · **License:** [GPL-3.0](LICENSE)

---

## Download and install

The compiled program is a single file, `IntELiMonPlotExport.exe`. It needs **no
Python, no installer and no admin rights**, and it works fully offline.

1. Go to the **[latest release](https://github.com/spokswinski/IntELiMon-Plot-Export/releases/latest)**
   and download **`IntELiMonPlotExport.exe`** (about 75 MB) from the *Assets* list.
2. Move it wherever you like, for example your Desktop or `C:\Tools\IntELiMon\`.
3. Optional: right-click it → **Show more options → Send to → Desktop (create shortcut)**.
4. Double-click to run. The first launch takes 5–15 seconds while it unpacks; later launches are faster.

**If Windows blocks it the first time.** The .exe isn't code-signed yet, so you may see:
- **"Windows protected your PC" (SmartScreen):** click **More info → Run anyway**. You only need to do this once per PC.
- **Opened from an email or browser download and it won't start:** right-click the .exe → **Properties** → tick **Unblock** → **OK**.
- **Antivirus quarantines it:** single-file Python apps sometimes trigger false positives. Ask IT to allow-list the file. You can check it's the genuine file by comparing its SHA-256 with the `.sha256` file on the release page:
  `certutil -hashfile IntELiMonPlotExport.exe SHA256`

**Requirements:** 64-bit Windows 10 or 11, and about 400 MB free in your temp folder (the program unpacks there while running and cleans up when it closes).

**Updating:** download the new release and replace the old .exe.
**Uninstalling:** delete the .exe. It doesn't write to the registry or install anything.

---

## How to use it

Work top to bottom through the four numbered boxes, then click **Export plot locations**.

| Step | What to do |
|---|---|
| **1. Input file** | Click **Browse…** and pick one `.shp`, `.kml` or `.kmz` of plot points. Underneath, the tool shows the file's coordinate system, number of features and geometry type. For a shapefile, keep its `.dbf`, `.shx` and `.prj` files in the same folder. |
| **2. Output folder** | This is filled in with the input file's folder. Click **Browse…** to choose somewhere else. |
| **3. Site code** | Type the **5-character** site code (e.g. `VALLE`). The counter under the box turns red until you have exactly 5 characters. |
| **4. Plot ID column** | Choose the attribute column that holds the **4-character** plot IDs. A column with "plot" in its name (or `Name` in a KML) is picked automatically. The preview underneath shows the first few values and warns, in red, if any aren't 4 characters. |
| **Export** | Click **Export plot locations**. The log shows each step, and a message confirms where the file was saved. |

### What you get

A file named **`<SITE>_plot_locations.csv`** (e.g. `VALLE_plot_locations.csv`) in the output folder. If one already exists, you'll be asked before it's replaced.

```csv
site,plot,geom
VALLE,0001,POINT (-11836509.815 4282320.413)
VALLE,0002,POINT (-11836342.453 4282435.393)
```

| Column | Content |
|---|---|
| `site` | The 5-character site code you typed |
| `plot` | The 4-character plot ID from the column you chose |
| `geom` | The plot location as a 2D WKT point in EPSG:3857, in metres to 3 decimal places. Elevation (Z) is always dropped. |

### When the export stops

The tool checks the data before writing anything and explains any problem:

| Message | What to do |
|---|---|
| Site code must be exactly 5 characters | Fix the site code. |
| *N* plot value(s) aren't exactly 4 characters (rows listed) | Fix those rows, or pick a different column. Numbers aren't zero-padded, so store IDs as **text** like `0001` rather than numbers like `1`. Blank IDs also count as invalid. |
| This file has non-point feature(s) | Only points can be exported. Convert polygons or lines to points (e.g. plot centres) first. A MultiPoint holding a single point is accepted. |
| This shapefile has no .prj file | The coordinate system is unknown. Put the `.prj` back next to the `.shp`, or re-export the layer from your GIS. |
| Some points fall outside Web Mercator's valid range | A point is beyond about ±85° latitude. This usually means the coordinates are bad. |

**Warnings you can override:** if the file's datum has no accurate shift to WGS 84 (rare; e.g. WGS 66 or an obscure local datum), the tool warns you before exporting and lets you cancel. Duplicate plot IDs are noted in the log but don't stop the export.

### Datum accuracy

The program includes the NOAA and NRCan datum-shift grids for **CONUS and Alaska**, so older data is shifted accurately:

- **NAD83, NAD83(HARN), NAD83(2011):** accurate to about 1–2 m.
- **NAD27:** accurate to a few metres, including Alaska and the St. George, St. Paul and St. Lawrence Island datums. Without the grids, NAD27 in Alaska would be off by 2–30 m and the island datums by up to about 180 m.
- **WGS 84 and all its GPS realizations:** pass straight through. KML and KMZ files are always WGS 84.
- **WGS 72:** gets its published shift.

EPSG:3857 is defined on WGS 84, so about 1–2 m of NAD83/WGS 84 difference is inherent in the output. That's fine for mapping and navigating to plots, but it isn't survey-grade.

### Command line (optional)

The same .exe can run without the window, for scripting:

```
IntELiMonPlotExport.exe <input.shp|.kml|.kmz> <output folder> <SITE> <plot column>
```

It exits with code 0 on success and 1 if the export stops. Because it's a windowed program it doesn't print to the console; check the CSV, or use `start /wait` and `%ERRORLEVEL%` in a batch file.

---

## For developers

### Run from source
Requires Python 3.11–3.13.
```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python intelimon_plot_export.py
```

### Build the .exe
- **Locally:** double-click **`build_exe.bat`** on Windows. It builds in an isolated `.venv` with the pinned libraries and writes `dist\IntELiMonPlotExport.exe`. See [INSTALL.md](INSTALL.md) for details.
- **On GitHub:** the [Build Windows exe](.github/workflows/build-release.yml) workflow builds the .exe on a Windows runner for every push to `main`; download it from the run's artifacts.
  - Before uploading, it runs the .exe on NAD27 test points in Alaska and New Mexico. It fails if the output is off by more than 1 cm from verified values, which catches missing datum grids.
  - **To publish a release**, create one on GitHub (*Releases → Draft a new release*, new tag such as `v0.3.1`, **Publish release**), or push a version tag. The workflow builds and tests the .exe and attaches it, with its checksum, to the release within about 3 minutes.

### Project layout
| Path | Contents |
|---|---|
| `intelimon_plot_export.py` | The whole program: core reprojection logic plus the Tkinter GUI |
| `assets/` | Logos, the aurora header image, the icon and fonts (IntELiMon DST "Aurora Glass" branding) |
| `proj_grids/` | 63 datum-shift grids (about 11 MB), re-downloadable with `fetch_grids.py` |
| `build_exe.bat`, `version_info.txt`, `requirements.txt` | Windows build script, .exe version resource, and the pinned library versions |
| `.github/` | CI build, smoke test and release workflow |

---

## License

Copyright © 2026 New Mexico Consortium (NMC CAFES).

This program is free software: you can redistribute it and/or modify it under
the terms of the **GNU General Public License** as published by the Free
Software Foundation, either version 3 of the License, or (at your option) any
later version. It is distributed WITHOUT ANY WARRANTY; see [LICENSE](LICENSE)
for the full text. The license covers both the source code and the compiled
`IntELiMonPlotExport.exe`.

**Third-party material bundled with the program** keeps its own terms:
- **Fonts:** Sora and Inter, under the SIL Open Font License 1.1 (`assets/fonts/OFL-*.txt`).
- **Datum grids:** NOAA grids are US Government public domain; NRCan grids are under the Open Government Licence – Canada. Both come from [OSGeo PROJ-data](https://github.com/OSGeo/PROJ-data).
- **Libraries:** GeoPandas, pandas, NumPy, Shapely, pyproj/PROJ, pyogrio/GDAL and PyInstaller under their own open-source licenses. These are compatible with distribution under the GPL; the PyInstaller bootloader is covered by its GPL exception.
- **Logos:** the IntELiMon, NMC CAFES, USGS, USFWS, USFS, BIA, NPS and SERDP/ESTCP logos belong to their owners and are **not** licensed under the GPL. If you redistribute a modified version, remove or replace them unless you have permission to use them.
