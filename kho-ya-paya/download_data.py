"""Fetch the Claude Impact Lab Mumbai-2026 CSVs into ./data."""
from pathlib import Path
from urllib.request import urlopen

BASE = ("https://raw.githubusercontent.com/SumeetGDoshi/claude-impact-labs-data/"
        "main/claude-impact-lab-mumbai-2026/data")
FILES = [
    "Synthetic_Missing_Persons_2500.csv",
    "CCTV_Locations.csv",
    "Chokepoints_Parking.csv",
    "Police_Stations.csv",
    "Zone_Boundaries.csv",
]

if __name__ == "__main__":
    out = Path(__file__).resolve().parent / "data"
    out.mkdir(exist_ok=True)
    for f in FILES:
        data = urlopen(f"{BASE}/{f}").read()
        (out / f).write_bytes(data)
        print(f"downloaded {f} ({len(data):,} bytes)")
