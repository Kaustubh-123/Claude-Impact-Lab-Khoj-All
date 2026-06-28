"""Phase 2 — Map & hotspot module.

Two analytics with direct operational value:
  1. Separation hotspots — where/when reports cluster (last_seen_location + time).
  2. CCTV blind-spots — crowd chokepoints with thin camera coverage nearby.

Note: `last_seen_location` is a named place with no coordinates in the dataset, so
hotspot ranking is name-based. The map plots the geo-located infrastructure layers
(CCTV, chokepoints, police, zones); blind-spot analysis joins chokepoints to cameras.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def haversine_m(lat1, lon1, lat2, lon2) -> np.ndarray:
    """Great-circle distance in metres (vectorised over the second point arrays)."""
    R = 6_371_000.0
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dphi = np.radians(lat2 - lat1)
    dlmb = np.radians(lon2 - lon1)
    a = np.sin(dphi / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dlmb / 2) ** 2
    return 2 * R * np.arcsin(np.sqrt(a))


def hotspot_ranking(cases: pd.DataFrame) -> pd.DataFrame:
    """Rank last-seen locations by report volume + unresolved load."""
    g = cases.groupby("last_seen_location")
    vulnerable = cases["age_band"].isin(["0-12", "71-80", "80+"])
    at_risk = cases["status"].isin(["Pending", "Unresolved"])
    out = pd.DataFrame({
        "reports": g.size(),
        "unresolved": at_risk.groupby(cases["last_seen_location"]).sum(),
        "children_elderly": vulnerable.groupby(cases["last_seen_location"]).sum(),
        "avg_resolution_h": g["resolution_hours"].mean().round(1),
    }).reset_index().sort_values("reports", ascending=False)
    return out


def temporal_pattern(cases: pd.DataFrame) -> pd.DataFrame:
    """Reports by hour of day — feeds staffing decisions."""
    return (cases.groupby("report_hour").size()
            .reindex(range(24), fill_value=0)
            .rename("reports").reset_index())


def cctv_blindspots(geo: dict[str, pd.DataFrame], radius_m: float = 500.0) -> pd.DataFrame:
    """For each chokepoint, count CCTV cameras within `radius_m`; flag thin coverage."""
    cctv = geo["cctv"]
    cam_lat = cctv["latitude"].to_numpy()
    cam_lon = cctv["longitude"].to_numpy()
    rows = []
    for _, cp in geo["chokepoints"].iterrows():
        d = haversine_m(cp["latitude"], cp["longitude"], cam_lat, cam_lon)
        rows.append({
            "location_name": cp["location_name"],
            "category": cp["category"],
            "latitude": cp["latitude"],
            "longitude": cp["longitude"],
            "cameras_within_radius": int((d <= radius_m).sum()),
            "nearest_camera_m": int(d.min()),
        })
    out = pd.DataFrame(rows).sort_values(["cameras_within_radius", "nearest_camera_m"],
                                         ascending=[True, False])
    out["coverage_flag"] = np.where(out["cameras_within_radius"] == 0, "BLIND SPOT",
                             np.where(out["cameras_within_radius"] <= 2, "Low", "OK"))
    return out.reset_index(drop=True)


def map_center(geo: dict[str, pd.DataFrame]) -> tuple[float, float]:
    z = geo["zones"]
    return float(z["centroid_lat"].mean()), float(z["centroid_lng"].mean())


# Curated overrides where fuzzy geocoding lands outside the core mela area.
_GEOCODE_OVERRIDES = {
    "Adgaon Parking": (20.015486, 73.826945),  # use Adgaon Police Station coords
}


def geocode_locations(cases: pd.DataFrame, geo: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Approximate coordinates for each `last_seen_location` so reports can be mapped.

    The dataset gives last-seen places by NAME only, so we fuzzy-match each to the
    nearest named, geocoded landmark (chokepoints + police + zones) and apply a few
    curated overrides. Coordinates are APPROXIMATE — landmark-level, for density
    visualisation, not precise incident locations.
    """
    from rapidfuzz import fuzz, process

    pool, coords = [], {}
    for _, r in geo["chokepoints"].iterrows():
        pool.append(r["location_name"]); coords[r["location_name"]] = (r["latitude"], r["longitude"])
    for _, r in geo["police"].iterrows():
        pool.append(r["station_name"]); coords[r["station_name"]] = (r["latitude"], r["longitude"])
    for _, r in geo["zones"].iterrows():
        pool.append(r["zone_name"]); coords[r["zone_name"]] = (r["centroid_lat"], r["centroid_lng"])

    counts = cases["last_seen_location"].value_counts()
    rows = []
    for loc, n in counts.items():
        if loc in _GEOCODE_OVERRIDES:
            lat, lng = _GEOCODE_OVERRIDES[loc]
        else:
            m = process.extractOne(loc, pool, scorer=fuzz.token_set_ratio)
            lat, lng = coords[m[0]]
        rows.append({"last_seen_location": loc, "reports": int(n),
                     "latitude": lat, "longitude": lng})
    return pd.DataFrame(rows)


def heatmap_points(cases: pd.DataFrame, geo: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """One weighted row per geocoded last-seen location for a density heatmap."""
    gc = geocode_locations(cases, geo)
    return gc[["latitude", "longitude", "reports"]]


if __name__ == "__main__":
    from src.data import load_cases, load_geo
    cases, geo = load_cases(), load_geo()
    print("Top hotspots:")
    print(hotspot_ranking(cases).head(6).to_string(index=False))
    bs = cctv_blindspots(geo)
    print(f"\nBlind spots (0 cameras within 250m): {(bs['coverage_flag']=='BLIND SPOT').sum()}")
    print(bs.head(8)[["location_name", "cameras_within_radius", "nearest_camera_m", "coverage_flag"]].to_string(index=False))
