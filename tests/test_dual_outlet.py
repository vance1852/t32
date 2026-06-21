from __future__ import annotations

import pytest

from sponge_sim.models import Grid, Facility, Outlet, RainfallEvent
from sponge_sim.simulation import simulate


def _make_dual_outlet_grid():
    elev = [
        [10.0, 9.5, 9.0, 8.5],
        [9.5, 9.0, 8.5, 8.0],
        [9.0, 8.5, 8.0, 7.5],
        [8.5, 8.0, 7.5, 7.0],
    ]
    types = [["grass"] * 4 for _ in range(4)]
    return Grid(rows=4, cols=4, cell_area_m2=100.0, elevation=elev, surface_types=types)


def _make_dual_outlets():
    return [
        Outlet(id="out_east", cell=[3, 3], name="东排水口"),
        Outlet(id="out_west", cell=[3, 0], name="西排水口"),
    ]


def _make_event():
    return RainfallEvent(name="test", return_period_years=5, intensity_mm_h=[15.0, 25.0, 20.0, 10.0])


class TestDualOutlet:
    def test_both_outlets_receive_flow(self):
        grid = _make_dual_outlet_grid()
        result = simulate(grid, [], _make_dual_outlets(), _make_event())
        total_by_outlet = {}
        for rec in result.records:
            for oid, vol in rec.outflow_by_outlet.items():
                total_by_outlet[oid] = total_by_outlet.get(oid, 0.0) + vol
        assert "out_east" in total_by_outlet
        assert "out_west" in total_by_outlet
        assert total_by_outlet["out_east"] > 0
        assert total_by_outlet["out_west"] > 0

    def test_total_outflow_equals_sum_of_outlets(self):
        grid = _make_dual_outlet_grid()
        result = simulate(grid, [], _make_dual_outlets(), _make_event())
        outlet_sum = 0.0
        for rec in result.records:
            outlet_sum += sum(rec.outflow_by_outlet.values())
        assert abs(result.total_outflow_m3 - outlet_sum) < 0.01

    def test_balance_with_dual_outlets(self):
        grid = _make_dual_outlet_grid()
        result = simulate(grid, [], _make_dual_outlets(), _make_event())
        assert result.balance_error_pct < 1.0

    def test_outflow_peak_recorded_per_outlet(self):
        grid = _make_dual_outlet_grid()
        result = simulate(grid, [], _make_dual_outlets(), _make_event())
        if result.peak_outflow_m3_h > 0:
            assert len(result.peak_outflow_by_outlet) > 0
