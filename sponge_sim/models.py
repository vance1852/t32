from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

VALID_SURFACE_TYPES = frozenset({
    "impervious", "grass", "gravel",
    "bioretention", "rain_garden", "swale", "retention_pond",
})

DEFAULT_INFILTRATION_RATES: dict[str, float] = {
    "impervious": 0.0,
    "grass": 5.0,
    "gravel": 15.0,
    "bioretention": 40.0,
    "rain_garden": 35.0,
    "swale": 20.0,
    "retention_pond": 2.0,
}

MAINTENANCE_FALLBACK_RATE = DEFAULT_INFILTRATION_RATES["grass"]


@dataclass
class Facility:
    id: str
    type: str
    cells: list[list[int]]
    capacity_m3: float
    overflow_to: list[int]
    status: str = "active"
    stored: float = 0.0

    @property
    def is_maintenance(self) -> bool:
        return self.status == "maintenance"

    @property
    def effective_capacity(self) -> float:
        return 0.0 if self.is_maintenance else self.capacity_m3

    @property
    def effective_infiltration_rate(self) -> float:
        return MAINTENANCE_FALLBACK_RATE if self.is_maintenance else None


@dataclass
class Outlet:
    id: str
    cell: list[int]
    name: str = ""


@dataclass
class RainfallEvent:
    name: str
    return_period_years: int
    intensity_mm_h: list[float]

    @property
    def duration_h(self) -> int:
        return len(self.intensity_mm_h)


@dataclass
class Grid:
    rows: int
    cols: int
    cell_area_m2: float
    elevation: list[list[float]]
    surface_types: list[list[str]]
    infiltration_rates: dict[str, float] = field(default_factory=lambda: dict(DEFAULT_INFILTRATION_RATES))

    def elevation_at(self, r: int, c: int) -> float:
        return self.elevation[r][c]

    def surface_at(self, r: int, c: int) -> str:
        return self.surface_types[r][c]

    def infiltration_rate_at(self, r: int, c: int, facility: Facility | None) -> float:
        if facility is not None:
            if facility.is_maintenance:
                return MAINTENANCE_FALLBACK_RATE
            rate = self.infiltration_rates.get(self.surface_at(r, c), 0.0)
            return rate
        return self.infiltration_rates.get(self.surface_at(r, c), 0.0)

    def neighbors(self, r: int, c: int) -> list[tuple[int, int]]:
        result = []
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nr, nc = r + dr, c + dc
            if 0 <= nr < self.rows and 0 <= nc < self.cols:
                result.append((nr, nc))
        return result


@dataclass
class HourlyRecord:
    hour: int
    rainfall_m3: float
    infiltration_m3: float
    outflow_m3: float
    facility_storage_m3: float
    surface_water_m3: float
    outflow_by_outlet: dict[str, float] = field(default_factory=dict)
    overflow_events: list[str] = field(default_factory=list)


@dataclass
class SimResult:
    scheme_name: str
    event_name: str
    records: list[HourlyRecord] = field(default_factory=list)
    total_rainfall_m3: float = 0.0
    total_infiltration_m3: float = 0.0
    total_outflow_m3: float = 0.0
    final_facility_storage_m3: float = 0.0
    final_surface_water_m3: float = 0.0
    max_ponding_cell: tuple[int, int] | None = None
    max_ponding_depth_m: float = 0.0
    peak_outflow_m3_h: float = 0.0
    peak_outflow_hour: int = 0
    peak_outflow_by_outlet: dict[str, float] = field(default_factory=dict)
    overflow_facilities: list[tuple[str, int]] = field(default_factory=list)
    balance_error_m3: float = 0.0
    balance_error_pct: float = 0.0
    cell_water_final: list[list[float]] | None = None

    def compute_balance(self) -> None:
        self.balance_error_m3 = abs(
            self.total_rainfall_m3
            - self.total_infiltration_m3
            - self.total_outflow_m3
            - self.final_facility_storage_m3
            - self.final_surface_water_m3
        )
        self.balance_error_pct = (
            (self.balance_error_m3 / self.total_rainfall_m3 * 100)
            if self.total_rainfall_m3 > 0
            else 0.0
        )

    @property
    def peak_reduction_pct(self) -> float:
        return 0.0

    def peak_reduction_vs(self, baseline: SimResult) -> float:
        if baseline.peak_outflow_m3_h <= 0:
            return 0.0
        return (baseline.peak_outflow_m3_h - self.peak_outflow_m3_h) / baseline.peak_outflow_m3_h * 100.0


@dataclass
class ValidationError:
    level: str
    code: str
    message: str
    location: str = ""


def load_terrain(path: Path) -> tuple[int, int, float, list[list[float]]]:
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    return d["rows"], d["cols"], d["cell_area_m2"], d["elevation"]


def load_surfaces(path: Path) -> tuple[list[list[str]], dict[str, float]]:
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    rates = d.get("infiltration_rates", dict(DEFAULT_INFILTRATION_RATES))
    return d["types"], rates


def load_facilities(path: Path) -> list[Facility]:
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    result = []
    for f in d["facilities"]:
        result.append(Facility(
            id=f["id"],
            type=f["type"],
            cells=[list(c) for c in f["cells"]],
            capacity_m3=float(f.get("capacity_m3", 0)),
            overflow_to=list(f["overflow_to"]),
            status=f.get("status", "active"),
        ))
    return result


def load_outlets(path: Path) -> list[Outlet]:
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    result = []
    for o in d["outlets"]:
        result.append(Outlet(
            id=o["id"],
            cell=list(o["cell"]),
            name=o.get("name", o["id"]),
        ))
    return result


def load_rainfall(path: Path) -> list[RainfallEvent]:
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    result = []
    for e in d["events"]:
        result.append(RainfallEvent(
            name=e["name"],
            return_period_years=e["return_period_years"],
            intensity_mm_h=list(e["intensity_mm_h"]),
        ))
    return result


def build_grid(terrain_path: Path, surfaces_path: Path) -> Grid:
    rows, cols, area, elev = load_terrain(terrain_path)
    types, rates = load_surfaces(surfaces_path)
    return Grid(rows=rows, cols=cols, cell_area_m2=area, elevation=elev,
                surface_types=types, infiltration_rates=rates)
