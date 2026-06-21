from __future__ import annotations

import pytest

from sponge_sim.models import Grid, Facility, Outlet, RainfallEvent
from sponge_sim.simulation import simulate


class TestInfiltrationBalance:
    def test_flat_grass_no_outlet_no_facility(self, flat_grid):
        event = RainfallEvent(name="test", return_period_years=1, intensity_mm_h=[10.0, 5.0, 2.0])
        result = simulate(flat_grid, [], [], event)
        total_cells = flat_grid.rows * flat_grid.cols
        expected_rain = sum(event.intensity_mm_h) * flat_grid.cell_area_m2 / 1000.0 * total_cells
        assert abs(result.total_rainfall_m3 - expected_rain) < 0.01
        assert result.total_outflow_m3 == 0.0
        assert result.balance_error_pct < 1.0

    def test_infiltration_reduces_surface_water(self, flat_grid):
        event = RainfallEvent(name="test", return_period_years=1, intensity_mm_h=[5.0] * 3)
        result = simulate(flat_grid, [], [], event)
        inf_rate = flat_grid.infiltration_rates["grass"]
        total_cells = flat_grid.rows * flat_grid.cols
        max_inf_per_cell_per_h = inf_rate * flat_grid.cell_area_m2 / 1000.0
        assert result.total_infiltration_m3 > 0
        assert result.final_surface_water_m3 >= 0

    def test_impervious_no_infiltration(self):
        elev = [[5.0] * 3 for _ in range(3)]
        types = [["impervious"] * 3 for _ in range(3)]
        grid = Grid(rows=3, cols=3, cell_area_m2=100.0, elevation=elev, surface_types=types)
        event = RainfallEvent(name="test", return_period_years=1, intensity_mm_h=[10.0, 5.0])
        result = simulate(grid, [], [], event)
        assert result.total_infiltration_m3 < 0.01


class TestOverlandFlowBalance:
    def test_sloped_grid_water_flows_downhill(self, sloped_grid, heavy_rain, single_outlet):
        result = simulate(sloped_grid, [], single_outlet, heavy_rain)
        assert result.total_outflow_m3 > 0
        assert result.balance_error_pct < 1.0

    def test_flow_conservation(self, sloped_grid, heavy_rain, single_outlet):
        result = simulate(sloped_grid, [], single_outlet, heavy_rain)
        assert result.balance_error_pct < 0.5

    def test_no_negative_surface_water(self, sloped_grid, heavy_rain, single_outlet):
        result = simulate(sloped_grid, [], single_outlet, heavy_rain)
        if result.cell_water_final is not None:
            for row in result.cell_water_final:
                for val in row:
                    assert val >= -1e-9
