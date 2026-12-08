# IntELiMon plot location export tool v0.3: building and installing the single .exe

> **Just want to use the tool?** Download the ready-made `IntELiMonPlotExport.exe` from the
> [latest release](https://github.com/spokswinski/IntELiMon-Plot-Export/releases/latest) and follow the
> install steps in the [README](README.md#download-and-install). This page is for building the .exe yourself.

The result is one file, `IntELiMonPlotExport.exe` (about 100 MB). It runs on any
64-bit Windows 10/11 PC with **no Python or other software installed**. The datum
grids, fonts and logos are all inside it.

You build it once, on a PC that has Python, then hand the .exe out.

---

## Part 1 - Build the .exe (once, on your PC)

1. **Install Python** (skip if `py --version` in a Command Prompt already prints 3.11, 3.12 or 3.13)
   - Download Python 3.12 (64-bit) from https://www.python.org/downloads/windows/
   - In the installer, tick **"Add python.exe to PATH"**, then **Install Now**.
   - Anaconda also works, but python.org Python gives a smaller, cleaner .exe. The script builds in its own isolated `.venv` either way.

2. **Double-click `build_exe.bat`** in this folder.
   - The first run downloads the libraries (about 150 MB) and takes 3–6 minutes.
   - When it finishes, it opens the `dist` folder containing `IntELiMonPlotExport.exe`.

3. **Test it.** Double-click the .exe. The first launch takes 5–15 s while it unpacks; after that it's quicker.

To rebuild after changing the code, run `build_exe.bat` again. The second run is fast.

---

## Part 2 - Install on a computer without Python

There's no installer. The .exe is portable:

1. Copy `IntELiMonPlotExport.exe` to the target PC (USB stick, network share or OneDrive), for example into
   `C:\Users\<name>\Desktop` or `C:\Tools\IntELiMon\`.
2. Optional shortcut: right-click the .exe → **Show more options** → **Send to → Desktop (create shortcut)**.
3. Double-click to run.

**Requirements on the target PC:** 64-bit Windows 10 or 11, and about 400 MB free in the user's temp folder (the .exe unpacks there while running and cleans up on exit). No admin rights, internet connection or other software is needed. It works fully offline in the field.

### If Windows blocks it the first time
The .exe isn't code-signed, so Windows may show warnings:
- **"Windows protected your PC" (SmartScreen):** click **More info → Run anyway**. This only happens once per PC.
- **Downloaded from email or web:** right-click the .exe → **Properties** → tick **Unblock** → **OK**.
- **Antivirus quarantines it:** single-file PyInstaller apps sometimes trigger false positives. Ask IT to allow-list the file, or get the .exe code-signed with an NMC certificate, which stops these warnings for everyone.

---

## Using the tool
1. **Input file:** Browse to a `.shp`, `.kml` or `.kmz` of plot points. Any datum or projection works.
2. **Output folder:** defaults to the input file's folder.
3. **Site code:** exactly 5 characters.
4. **Plot ID column:** pick the attribute holding the 4-character plot IDs.
5. **Export plot locations** writes `<SITE>_plot_locations.csv` with the columns `site,plot,geom`. `geom` is a WGS 84 / Web Mercator (EPSG:3857) WKT point.

See `README.md` for the validation rules and datum accuracy notes.
