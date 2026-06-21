from __future__ import annotations

import pytest

from sponge_sim.models import Grid, Facility, Outlet, RainfallEvent
from sponge_sim.simulation import simulate


def _make_grid():
    elev = [
        [10.0, 9.5, 9.0, 8.5],
        [9.5, 8.5, 8.0, 7.5],
        [9.0, 8.0, 7.5, 7.0],
        [8.5, 7.5, 7.0, 6.5],
    ]
    types = [["impervious"] * 4 for _ in range(4)]
    return Grid(rows=4, cols=4, cell_area_m2=100.0, elevation=elev, surface_types=types)


def _make_event():
    return RainfallEvent(name="5年一遇", return_period_years=5,
                         intensity_mm_h=[10.0, 20.0, 30.0, 25.0, 15.0, 5.0])


def _make_outlets():
    return [Outlet(id="out_1", cell=[3, 3], name="main")]


def _run_no_facility():
    grid = _make_grid()
    return simulate(grid, [], _make_outlets(), _make_event(), scheme_name="no_facility")


def _run_small_facility():
    grid = _make_grid()
    facs = [
        Facility(id="bio_1", type="bioretention", cells=[[1, 1]], capacity_m3=15.0,
                 overflow_to=[2, 1], status="active"),
        Facility(id="pond_1", type="retention_pond", cells=[[2, 2]], capacity_m3=15.0,
                 overflow_to=[3, 2], status="active"),
    ]
    return simulate(grid, facs, _make_outlets(), _make_event(), scheme_name="small_facility")


def _run_large_facility():
    grid = _make_grid()
    facs = [
        Facility(id="bio_1", type="bioretention", cells=[[1, 1]], capacity_m3=40.0,
                 overflow_to=[2, 1], status="active"),
        Facility(id="pond_1", type="retention_pond", cells=[[2, 2]], capacity_m3=60.0,
                 overflow_to=[3, 2], status="active"),
    ]
    return simulate(grid, facs, _make_outlets(), _make_event(), scheme_name="large_facility")


def _run_maintenance():
    grid = _make_grid()
    facs = [
        Facility(id="bio_1", type="bioretention", cells=[[1, 1]], capacity_m3=15.0,
                 overflow_to=[2, 1], status="maintenance"),
        Facility(id="pond_1", type="retention_pond", cells=[[2, 2]], capacity_m3=15.0,
                 overflow_to=[3, 2], status="active"),
    ]
    return simulate(grid, facs, _make_outlets(), _make_event(), scheme_name="maintenance")


class TestScenarioComparison:
    def test_large_facility_lower_peak_than_small(self):
        small = _run_small_facility()
        large = _run_large_facility()
        assert large.peak_outflow_m3_h < small.peak_outflow_m3_h

    def test_no_facility_highest_peak(self):
        no_fac = _run_no_facility()
        small = _run_small_facility()
        assert no_fac.peak_outflow_m3_h >= small.peak_outflow_m3_h

    def test_peak_reduction_positive(self):
        no_fac = _run_no_facility()
        large = _run_large_facility()
        red = large.peak_reduction_vs(no_fac)
        assert red > 0

    def test_maintenance_less_storage_than_active(self):
        small = _run_small_facility()
        maint = _run_maintenance()
        assert maint.final_facility_storage_m3 < small.final_facility_storage_m3

    def test_ranking_by_peak(self):
        no_fac = _run_no_facility()
        small = _run_small_facility()
        large = _run_large_facility()
        ranked = sorted([no_fac, small, large], key=lambda x: x.peak_outflow_m3_h)
        assert ranked[0].scheme_name == "large_facility"
        assert ranked[-1].scheme_name == "no_facility"

    def test_all_schemes_pass_balance(self):
        for runner in (_run_no_facility, _run_small_facility, _run_large_facility, _run_maintenance):
            result = runner()
            assert result.balance_error_pct < 1.0
