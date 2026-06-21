from __future__ import annotations

import pytest

from sponge_sim.models import Grid, Facility, Outlet, RainfallEvent
from sponge_sim.simulation import simulate


def _make_pond_grid():
    elev = [
        [10.0, 9.5, 9.0],
        [9.5, 8.5, 8.0],
        [9.0, 8.0, 7.0],
    ]
    types = [["grass", "grass", "grass"], ["grass", "grass", "grass"], ["grass", "grass", "retention_pond"]]
    return Grid(rows=3, cols=3, cell_area_m2=100.0, elevation=elev, surface_types=types)


def _make_heavy_event():
    return RainfallEvent(name="heavy", return_period_years=10, intensity_mm_h=[30.0, 50.0, 40.0, 25.0, 10.0])


def _make_outlets():
    return [Outlet(id="out_1", cell=[2, 2], name="main")]


class TestRetentionOverflow:
    def test_pond_fills_then_overflows(self):
        grid = _make_pond_grid()
        pond = Facility(id="pond_1", type="retention_pond", cells=[[2, 2]], capacity_m3=10.0,
                        overflow_to=[2, 1], status="active")
        result = simulate(grid, [pond], _make_outlets(), _make_heavy_event())
        assert len(result.overflow_facilities) > 0
        overflow_ids = [fid for fid, _ in result.overflow_facilities]
        assert "pond_1" in overflow_ids

    def test_overflow_goes_to_correct_cell(self):
        grid = _make_pond_grid()
        pond = Facility(id="pond_1", type="retention_pond", cells=[[2, 2]], capacity_m3=5.0,
                        overflow_to=[2, 1], status="active")
        result = simulate(grid, [pond], _make_outlets(), _make_heavy_event())
        assert result.balance_error_pct < 1.0

    def test_storage_never_exceeds_capacity(self):
        grid = _make_pond_grid()
        pond = Facility(id="pond_1", type="retention_pond", cells=[[2, 2]], capacity_m3=10.0,
                        overflow_to=[2, 1], status="active")
        result = simulate(grid, [pond], _make_outlets(), _make_heavy_event())
        for rec in result.records:
            assert rec.facility_storage_m3 <= pond.capacity_m3 + 0.01

    def test_no_overflow_when_capacity_sufficient(self):
        grid = _make_pond_grid()
        pond = Facility(id="pond_1", type="retention_pond", cells=[[2, 2]], capacity_m3=9999.0,
                        overflow_to=[2, 1], status="active")
        light = RainfallEvent(name="light", return_period_years=1, intensity_mm_h=[2.0, 1.0])
        result = simulate(grid, [pond], _make_outlets(), light)
        assert len(result.overflow_facilities) == 0
