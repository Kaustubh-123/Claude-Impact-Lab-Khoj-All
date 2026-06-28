# Geographic & Hotspot Brief — Kho-Ya-Paya (Kumbh Mela 2027)

**For:** Ops + kiosk-placement teams
**Source modules:** `src/geo.py` (`hotspot_ranking`, `temporal_pattern`, `cctv_blindspots`, `heatmap_points`)
**Scope:** Where separations cluster, where cameras don't reach, and where to put kiosks/help-points.

---

## 1. The data we're working with

| Layer | File | Count | Notes |
|-------|------|-------|-------|
| CCTV cameras | `CCTV_Locations.csv` | 1,280 cameras / 32 zones | GPS coords only |
| Admin zones | `Zone_Boundaries.csv` | 32 zones | centroids drive map center |
| Police stations | `Police_Stations.csv` | 14 real stations | found-person routing targets |
| Chokepoints & parking | `Chokepoints_Parking.csv` | 85 points | 26 traffic chokepoints, 11 transfer nodes, 3 no-vehicle pressure zones, 30 parking, 10 outer parking, 5 parking belts |

> Note: `last_seen_location` in case data is a **named place, not a coordinate**. Hotspot ranking is name-based; the map fuzzy-matches each name to the nearest geocoded landmark (`geocode_locations`) for density plotting only — these are landmark-level approximations, not exact incident GPS.

---

## 2. Where separations actually cluster

Top last-seen locations by case volume (from `hotspot_ranking`):

| Rank | Location | Cases | Why it clusters |
|------|----------|------:|-----------------|
| 1 | Madsangvi Transit | 149 | Transit node — peak inflow/outflow churn |
| 2 | Sadhugram Gate 2 | 148 | Gate — funneled crowd, pinch point |
| 3 | Ramkund Ghat | 141 | Ghat — bathing-day density peak |
| 4 | Nashik Road Station | 134 | Rail transit — arrivals/departures surge |
| 5 | Trimbak Road | 128 | Arterial corridor — moving crowd |
| 6 | Gauri Patangan | 127 | Assembly/gathering ground |
| 7 | Dasak Ghat | 127 | Ghat — bathing density |
| 8 | Adgaon Parking | 126 | Parking transfer — vehicle→foot handoff |
| 9 | Nandur Ghat | 125 | Ghat |
| 10 | Laxmi Narayan Ghat | 125 | Ghat |

**Pattern:** separations concentrate at the three highest-density node types —
**transit/rail nodes, ghats, and gates** — plus parking transfer points. These are
exactly where crowd density peaks and where families get pulled apart in the flow.

---

## 3. CCTV blind-spot implication

`cctv_blindspots(geo, radius_m=500)` joins each chokepoint to the camera layer.
**Finding (README-confirmed): most chokepoints have NO CCTV within 500m** — flagged
`BLIND SPOT` (0 cameras) or `Low` (≤2 cameras).

High-separation chokepoints with thin/zero coverage are the priority gap: a hotspot
the cameras can't see is a hotspot that depends entirely on people on the ground.

**Action — close the gap with mobile assets where fixed CCTV is absent:**

- Deploy **mobile/PTZ cameras** to `BLIND SPOT` chokepoints that also rank high for cases.
- Assign **roaming patrols** to the same points.
- Co-locate **extra help-kiosks** there so reporting doesn't depend on camera capture.

Run `cctv_blindspots()` and cross-reference the `BLIND SPOT` rows against the §2 hotspot
list — that intersection is the deployment shortlist.

---

## 4. Kiosk & help-point placement recommendation

**Tier 1 — Intake kiosks + PA/announcement points (staffed):**
Place at every §2 top hotspot. These are the highest-volume reporting points; they need
intake terminals and loudspeaker/PA reunification announcements:
Madsangvi Transit, Sadhugram Gate 2, Ramkund Ghat, Nashik Road Station, Trimbak Road,
Gauri Patangan, Dasak Ghat, Adgaon Parking, Nandur Ghat, Laxmi Narayan Ghat.

**Tier 2 — Transfer nodes (11 in `Chokepoints_Parking.csv`):**
Add intake + PA at all transfer nodes. People move between transport modes here, so it's
both where they get separated and where a wandering person is most likely to surface.

**Tier 3 — Blind-spot chokepoints (from §3):**
Lightweight help-kiosk + signage where there's no camera coverage.

**Found-person routing:** every kiosk routes a recovered/found person to the **nearest of
the 14 police stations**. Use `haversine_m` against the `Police_Stations.csv` coords to
compute the nearest station per kiosk and pre-print it on kiosk signage / build it into the
intake flow — no live lookup needed at peak.

---

## 5. Temporal — staff up on snan days

`temporal_pattern(cases)` gives reports by hour for routine staffing. The dominant signal is
the calendar, not the clock:

> **Cases spike 4–5× on Amrit Snan (bathing) days.**

- Scale kiosk staffing, patrols, and PA operators **4–5×** on every Amrit Snan day.
- Ghats (Ramkund, Dasak, Nandur, Laxmi Narayan) take the worst of it — weight surge staffing
  toward ghat hotspots on snan days specifically.
- Use the hourly curve from `temporal_pattern` to shape within-day shift coverage on top of
  the snan-day multiplier.

---

## 6. How this feeds the Map & Hotspots app page

The Phase-2 Map & Hotspots page consumes `src/geo.py` directly:

- **Density heatmap** — `heatmap_points(cases, geo)` → weighted lat/lng/reports rows; renders
  the §2 clusters as a heat layer.
- **Hotspot table** — `hotspot_ranking(cases)` → ranked locations with `reports`, `unresolved`,
  `children_elderly`, `avg_resolution_h`. Drives the priority list ops works off.
- **Infrastructure layers** — CCTV (1,280), chokepoints/parking (85), police (14), zone
  boundaries (32), centered via `map_center(geo)`.
- **Blind-spot overlay** — `cctv_blindspots(geo)` → `coverage_flag` (`BLIND SPOT` / `Low` / `OK`)
  per chokepoint; surfaces the §3 deployment shortlist on the map.
- **Hourly chart** — `temporal_pattern(cases)` → 24-hour staffing curve.

**Operational loop:** the page is the daily worksheet — read the hotspot table + blind-spot
overlay each morning, place/relocate kiosks and mobile cameras to the top of both lists, and
multiply staffing 4–5× on snan days.
