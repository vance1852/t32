from __future__ import annotations

import pytest

from sponge_sim.models import (
    Grid, Facility, Outlet, RainfallEvent, DEFAULT_INFILTRATION_RATES,
)
from sponge_sim.simulation import simulate


@pytest.fixture
def flat_grid():
    elev = [[5.0] * 4 for _ in range(4)]
    types = [["grass"] * 4 for _ in range(4)]
    return Grid(rows=4, cols=4, cell_area_m2=100.0, elevation=elev, surface_types=types)


@pytest.fixture
def sloped_grid():
    elev = [
        [10.0, 9.5, 9.0, 8.5],
        [9.5, 9.0, 8.5, 8.0],
        [9.0, 8.5, 8.0, 7.5],
        [8.5, 8.0, 7.5, 7.0],
    ]
    types = [["grass"] * 4 for _ in range(4)]
    return Grid(rows=4, cols=4, cell_area_m2=100.0, elevation=elev, surface_types=types)


@pytest.fixture
def light_rain():
    return RainfallEvent(name="light", return_period_years=1, intensity_mm_h=[5.0, 3.0, 1.0])


@pytest.fixture
def heavy_rain():
    return RainfallEvent(name="heavy", return_period_years=10, intensity_mm_h=[20.0, 40.0, 30.0, 15.0, 5.0])


@pytest.fixture
def single_outlet():
    return [Outlet(id="out_1", cell=[3, 3], name="main")]
