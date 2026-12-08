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
"""CI smoke test for the frozen IntELiMon .exe.

Writes NAD27 test points (St. Paul Island AK, Los Alamos NM), runs the .exe in
CLI mode and checks the EPSG:3857 output against values verified during
development. St. Paul only comes out right when the bundled NADCON grids load
(it is off by ~178 m without them), so this also proves the grids are inside.
"""
import csv
import subprocess
import sys
from pathlib import Path

import geopandas as gpd
from shapely.geometry import Point

EXE = Path(sys.argv[1]).resolve()
work = Path("smoke")
work.mkdir(exist_ok=True)
gpd.GeoDataFrame(
    {"PLOT": ["0001", "0002"]},
    geometry=[Point(-170.3, 57.15), Point(-106.3, 35.88)],
    crs="EPSG:4267",
).to_file(work / "smoke.shp")

EXPECTED = {
    "0001": (-18957971.936, 7790641.348),   # St. Paul Island, AK (NAD27)
    "0002": (-11833326.712, 4284125.246),   # Los Alamos, NM (NAD27)
}

r = subprocess.run([str(EXE), str(work / "smoke.shp"), str(work / "out"),
                    "SMOKE", "PLOT"], timeout=300)
if r.returncode != 0:
    sys.exit(f"exe exited with {r.returncode}")

rows = list(csv.DictReader(open(work / "out" / "SMOKE_plot_locations.csv")))
assert [k for k in rows[0]] == ["site", "plot", "geom"], rows[0]
for row in rows:
    x, y = map(float, row["geom"][len("POINT ("):-1].split())
    ex, ey = EXPECTED[row["plot"]]
    err = max(abs(x - ex), abs(y - ey))
    print(f"{row['site']} {row['plot']} {row['geom']}  error={err:.3f} m")
    if err > 0.01:
        sys.exit(f"plot {row['plot']} is off by {err:.3f} m: datum grids "
                 "probably missing from the build")
print("Smoke test passed")
