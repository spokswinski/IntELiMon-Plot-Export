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
Download the datum-shift grids the IntELiMon plot export tool bundles.
Run once before building the .exe:  python fetch_grids.py
Files land in ./proj_grids (about 11 MB total). Source: OSGeo PROJ-data.
"""
import sys
import urllib.request
from pathlib import Path

BASE = "https://raw.githubusercontent.com/OSGeo/PROJ-data/master/"
# NADCON (NAD27->NAD83) for CONUS, Alaska and Alaska islands; all state
# HARN/HPGN grids; Canadian grids PROJ prefers near the border.
GRIDS = [
    "us_noaa/us_noaa_FL.tif",
    "us_noaa/us_noaa_MD.tif",
    "us_noaa/us_noaa_TN.tif",
    "us_noaa/us_noaa_WI.tif",
    "us_noaa/us_noaa_WO.tif",
    "us_noaa/us_noaa_alaska.tif",
    "us_noaa/us_noaa_alhpgn.tif",
    "us_noaa/us_noaa_arhpgn.tif",
    "us_noaa/us_noaa_azhpgn.tif",
    "us_noaa/us_noaa_cnhpgn.tif",
    "us_noaa/us_noaa_cohpgn.tif",
    "us_noaa/us_noaa_conus.tif",
    "us_noaa/us_noaa_cshpgn.tif",
    "us_noaa/us_noaa_emhpgn.tif",
    "us_noaa/us_noaa_eshpgn.tif",
    "us_noaa/us_noaa_ethpgn.tif",
    "us_noaa/us_noaa_flhpgn.tif",
    "us_noaa/us_noaa_gahpgn.tif",
    "us_noaa/us_noaa_guhpgn.tif",
    "us_noaa/us_noaa_hihpgn.tif",
    "us_noaa/us_noaa_iahpgn.tif",
    "us_noaa/us_noaa_ilhpgn.tif",
    "us_noaa/us_noaa_inhpgn.tif",
    "us_noaa/us_noaa_kshpgn.tif",
    "us_noaa/us_noaa_kyhpgn.tif",
    "us_noaa/us_noaa_lahpgn.tif",
    "us_noaa/us_noaa_mdhpgn.tif",
    "us_noaa/us_noaa_mehpgn.tif",
    "us_noaa/us_noaa_mihpgn.tif",
    "us_noaa/us_noaa_mnhpgn.tif",
    "us_noaa/us_noaa_mohpgn.tif",
    "us_noaa/us_noaa_mshpgn.tif",
    "us_noaa/us_noaa_nadcon5_nad27_nad83_1986_conus.tif",
    "us_noaa/us_noaa_nbhpgn.tif",
    "us_noaa/us_noaa_nchpgn.tif",
    "us_noaa/us_noaa_ndhpgn.tif",
    "us_noaa/us_noaa_nehpgn.tif",
    "us_noaa/us_noaa_njhpgn.tif",
    "us_noaa/us_noaa_nmhpgn.tif",
    "us_noaa/us_noaa_nvhpgn.tif",
    "us_noaa/us_noaa_nyhpgn.tif",
    "us_noaa/us_noaa_ohhpgn.tif",
    "us_noaa/us_noaa_okhpgn.tif",
    "us_noaa/us_noaa_pahpgn.tif",
    "us_noaa/us_noaa_pvhpgn.tif",
    "us_noaa/us_noaa_schpgn.tif",
    "us_noaa/us_noaa_sdhpgn.tif",
    "us_noaa/us_noaa_stgeorge.tif",
    "us_noaa/us_noaa_stlrnc.tif",
    "us_noaa/us_noaa_stpaul.tif",
    "us_noaa/us_noaa_tnhpgn.tif",
    "us_noaa/us_noaa_uthpgn.tif",
    "us_noaa/us_noaa_vahpgn.tif",
    "us_noaa/us_noaa_wihpgn.tif",
    "us_noaa/us_noaa_wmhpgn.tif",
    "us_noaa/us_noaa_wohpgn.tif",
    "us_noaa/us_noaa_wshpgn.tif",
    "us_noaa/us_noaa_wthpgn.tif",
    "us_noaa/us_noaa_wvhpgn.tif",
    "us_noaa/us_noaa_wyhpgn.tif",
    "ca_nrc/ca_nrc_NA27SCRS.tif",
    "ca_nrc/ca_nrc_NA83SCRS.tif",
    "ca_nrc/ca_nrc_ntv2_0.tif",
]

out = Path(__file__).resolve().parent / "proj_grids"
out.mkdir(exist_ok=True)
failed = 0
for g in GRIDS:
    dest = out / Path(g).name
    if dest.exists() and dest.stat().st_size > 1000:
        print(f"have  {dest.name}")
        continue
    try:
        urllib.request.urlretrieve(BASE + g, dest)
        print(f"got   {dest.name} ({dest.stat().st_size // 1024} KB)")
    except Exception as e:
        failed += 1
        print(f"FAIL  {dest.name}: {e}")
sys.exit(1 if failed else 0)
