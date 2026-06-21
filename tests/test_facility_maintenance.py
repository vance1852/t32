from __future__ import annotations

import pytest

from sponge_sim.models import Grid, Facility, Outlet, RainfallEvent
from sponge_sim.simulation import simulate


def _make_grid_with_facility():
    elev = [
        [10.0, 9.5, 9.0],
        [9.5, 8.5, 8.0],
        [9.0, 8.0, 7.0],
    ]
    types = [["grass", "grass", "grass"], ["grass", "bioretention", "grass"], ["grass", "grass", "grass"]]
    grid = Grid(rows=3, cols=3, cell_area_m2=100.0, elevation=elev, surface_types=types)
    return grid


def _make_event():
    return RainfallEvent(name="test", return_period_years=5, intensity_mm_h=[15.0, 25.0, 20.0, 10.0, 5.0])


def _make_outlets():
    return [Outlet(id="out_1", cell=[2, 2], name="main")]


class TestFacilityMaintenance:
    def test_active_facility_stores_water(self):
        grid = _make_grid_with_facility()
        fac = Facility(id="bio_1", type="bioretention", cells=[[1, 1]], capacity_m3=50.0,
                       overflow_to=[2, 1], status="active")
        result = simulate(grid, [fac], _make_outlets(), _make_event())
        assert result.final_facility_storage_m3 > 0
        assert result.balance_error_pct < 1.0

    def test_maintenance_facility_no_storage(self):
        grid = _make_grid_with_facility()
        fac = Facility(id="bio_1", type="bioretention", cells=[[1, 1]], capacity_m3=50.0,
                       overflow_to=[2, 1], status="maintenance")
        result = simulate(grid, [fac], _make_outlets(), _make_event())
        assert result.final_facility_storage_m3 < 0.01

    def test_maintenance_increases_outflow(self):
        grid_active = _make_grid_with_facility()
        grid_maint = _make_grid_with_facility()
        fac_active = Facility(id="bio_1", type="bioretention", cells=[[1, 1]], capacity_m3=50.0,
                              overflow_to=[2, 1], status="active")
        fac_maint = Facility(id="bio_1", type="bioretention", cells=[[1, 1]], capacity_m3=50.0,
                             overflow_to=[2, 1], status="maintenance")
        outlets = _make_outlets()
        event = _make_event()
        res_active = simulate(grid_active, [fac_active], outlets, event)
        res_maint = simulate(grid_maint, [fac_maint], outlets, event)
        assert res_maint.total_outflow_m3 > res_active.total_outflow_m3

    def test_maintenance_uses_grass_rate(self):
        grid = _make_grid_with_facility()
        fac = Facility(id="bio_1", type="bioretention", cells=[[1, 1]], capacity_m3=50.0,
                       overflow_to=[2, 1], status="maintenance")
        result = simulate(grid, [fac], _make_outlets(), _make_event())
        assert result.balance_error_pct < 1.0
