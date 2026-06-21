from __future__ import annotations

from .models import (
    Grid, Facility, Outlet, RainfallEvent,
    SimResult, HourlyRecord,
)

MAINTENANCE_FALLBACK_RATE = 5.0
FLOW_FRACTION = 0.5


def _cell_facility_map(facilities: list[Facility]) -> dict[tuple[int, int], Facility]:
    m: dict[tuple[int, int], Facility] = {}
    for f in facilities:
        for cell in f.cells:
            m[(cell[0], cell[1])] = f
    return m


def _outlet_map(outlets: list[Outlet]) -> dict[tuple[int, int], str]:
    m: dict[tuple[int, int], str] = {}
    for o in outlets:
        m[(o.cell[0], o.cell[1])] = o.id
    return m


def simulate(
    grid: Grid,
    facilities: list[Facility],
    outlets: list[Outlet],
    event: RainfallEvent,
    scheme_name: str = "",
) -> SimResult:
    fac_map = _cell_facility_map(facilities)
    out_map = _outlet_map(outlets)

    sw = [[0.0] * grid.cols for _ in range(grid.rows)]
    fac_stored: dict[str, float] = {f.id: 0.0 for f in facilities}
    overflow_tracking: dict[str, int] = {}

    result = SimResult(scheme_name=scheme_name, event_name=event.name)

    cum_rain = 0.0
    cum_inf = 0.0
    cum_out = 0.0

    for t in range(event.duration_h):
        intensity = event.intensity_mm_h[t]
        rain_vol = intensity * grid.cell_area_m2 / 1000.0

        for r in range(grid.rows):
            for c in range(grid.cols):
                sw[r][c] += rain_vol

        cum_rain += rain_vol * grid.rows * grid.cols

        inf_this_step = 0.0
        for r in range(grid.rows):
            for c in range(grid.cols):
                fac = fac_map.get((r, c))
                if fac is not None and not fac.is_maintenance:
                    pass
                else:
                    if fac is not None and fac.is_maintenance:
                        rate = MAINTENANCE_FALLBACK_RATE
                    else:
                        rate = grid.infiltration_rates.get(grid.surface_at(r, c), 0.0)
                    max_inf = rate * grid.cell_area_m2 / 1000.0
                    vol = min(max_inf, sw[r][c])
                    sw[r][c] -= vol
                    inf_this_step += vol

        cum_inf += inf_this_step

        for f in facilities:
            if f.is_maintenance:
                continue
            for cell in f.cells:
                r, c = cell[0], cell[1]
                if sw[r][c] <= 1e-12:
                    continue
                remaining = f.effective_capacity - fac_stored[f.id]
                if remaining <= 1e-9:
                    tr, tc = f.overflow_to
                    sw[tr][tc] += sw[r][c]
                    sw[r][c] = 0.0
                    if f.id not in overflow_tracking:
                        overflow_tracking[f.id] = t
                else:
                    capture = min(sw[r][c], remaining)
                    fac_stored[f.id] += capture
                    sw[r][c] -= capture
                    if fac_stored[f.id] >= f.effective_capacity - 1e-9:
                        if f.id not in overflow_tracking:
                            overflow_tracking[f.id] = t

        wse = [[0.0] * grid.cols for _ in range(grid.rows)]
        for r in range(grid.rows):
            for c in range(grid.cols):
                wse[r][c] = grid.elevation[r][c] + sw[r][c] / grid.cell_area_m2

        delta = [[0.0] * grid.cols for _ in range(grid.rows)]
        for r in range(grid.rows):
            for c in range(grid.cols):
                if sw[r][c] <= 1e-12:
                    continue
                lower = []
                for nr, nc in grid.neighbors(r, c):
                    if wse[r][c] > wse[nr][nc] + 1e-12:
                        lower.append((nr, nc))
                if not lower:
                    continue
                total_diff = sum(wse[r][c] - wse[nr][nc] for nr, nc in lower)
                max_out = sw[r][c] * FLOW_FRACTION
                for nr, nc in lower:
                    prop = (wse[r][c] - wse[nr][nc]) / total_diff
                    flow = max_out * prop
                    delta[r][c] -= flow
                    delta[nr][nc] += flow

        for r in range(grid.rows):
            for c in range(grid.cols):
                sw[r][c] = max(0.0, sw[r][c] + delta[r][c])

        step_outflow: dict[str, float] = {}
        step_out_total = 0.0
        for r in range(grid.rows):
            for c in range(grid.cols):
                oid = out_map.get((r, c))
                if oid is not None and sw[r][c] > 0:
                    step_outflow[oid] = step_outflow.get(oid, 0.0) + sw[r][c]
                    step_out_total += sw[r][c]
                    sw[r][c] = 0.0

        cum_out += step_out_total

        total_fac = sum(fac_stored.values())
        total_sw = sum(sw[r][c] for r in range(grid.rows) for c in range(grid.cols))

        rec = HourlyRecord(
            hour=t,
            rainfall_m3=rain_vol * grid.rows * grid.cols,
            infiltration_m3=inf_this_step,
            outflow_m3=step_out_total,
            facility_storage_m3=total_fac,
            surface_water_m3=total_sw,
            outflow_by_outlet=dict(step_outflow),
            overflow_events=[fid for fid, ht in overflow_tracking.items() if ht == t],
        )
        result.records.append(rec)

    result.total_rainfall_m3 = cum_rain
    result.total_infiltration_m3 = cum_inf
    result.total_outflow_m3 = cum_out
    result.final_facility_storage_m3 = sum(fac_stored.values())
    result.final_surface_water_m3 = sum(sw[r][c] for r in range(grid.rows) for c in range(grid.cols))
    result.cell_water_final = sw

    max_depth = 0.0
    max_cell = None
    for r in range(grid.rows):
        for c in range(grid.cols):
            depth = sw[r][c] / grid.cell_area_m2
            if depth > max_depth:
                max_depth = depth
                max_cell = (r, c)
    result.max_ponding_cell = max_cell
    result.max_ponding_depth_m = max_depth

    peak = 0.0
    peak_hour = 0
    peak_by_outlet: dict[str, float] = {}
    for rec in result.records:
        if rec.outflow_m3 > peak:
            peak = rec.outflow_m3
            peak_hour = rec.hour
            peak_by_outlet = dict(rec.outflow_by_outlet)
    result.peak_outflow_m3_h = peak
    result.peak_outflow_hour = peak_hour
    result.peak_outflow_by_outlet = peak_by_outlet

    result.overflow_facilities = sorted(overflow_tracking.items(), key=lambda x: x[1])

    result.compute_balance()
    return result
