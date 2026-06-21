from __future__ import annotations

import math
from .models import (
    Grid, Facility, Outlet, ValidationError, VALID_SURFACE_TYPES,
)


def validate_inputs(
    grid: Grid,
    facilities: list[Facility],
    outlets: list[Outlet],
) -> list[ValidationError]:
    errors: list[ValidationError] = []

    _check_elevation(grid, errors)
    _check_surface_types(grid, errors)
    _check_dimensions(grid, errors)
    _check_facilities(grid, facilities, errors)
    _check_outlets(grid, outlets, errors)

    return errors


def _check_elevation(grid: Grid, errors: list[ValidationError]) -> None:
    for r in range(grid.rows):
        for c in range(grid.cols):
            val = grid.elevation[r][c]
            if val is None or (isinstance(val, float) and math.isnan(val)):
                errors.append(ValidationError(
                    level="error",
                    code="E_ELEVATION_NULL",
                    message=f"网格 ({r},{c}) 高程为空或 NaN",
                    location=f"terrain.elevation[{r}][{c}]",
                ))
            elif isinstance(val, (int, float)):
                for nr, nc in grid.neighbors(r, c):
                    nval = grid.elevation[nr][nc]
                    if isinstance(nval, (int, float)) and abs(val - nval) > 10.0:
                        errors.append(ValidationError(
                            level="warning",
                            code="W_ELEVATION_JUMP",
                            message=f"网格 ({r},{c}) 高程 {val} 与相邻格 ({nr},{nc}) 高程 {nval} 差值超过 10m，疑似断裂",
                            location=f"terrain.elevation[{r}][{c}]",
                        ))


def _check_surface_types(grid: Grid, errors: list[ValidationError]) -> None:
    for r in range(grid.rows):
        for c in range(grid.cols):
            st = grid.surface_types[r][c]
            if st not in VALID_SURFACE_TYPES:
                errors.append(ValidationError(
                    level="error",
                    code="E_SURFACE_TYPE",
                    message=f"网格 ({r},{c}) 地表类型 '{st}' 不合法，允许值: {sorted(VALID_SURFACE_TYPES)}",
                    location=f"surfaces.types[{r}][{c}]",
                ))


def _check_dimensions(grid: Grid, errors: list[ValidationError]) -> None:
    if len(grid.elevation) != grid.rows:
        errors.append(ValidationError(
            level="error", code="E_ROW_COUNT",
            message=f"高程行数 {len(grid.elevation)} 与声明行数 {grid.rows} 不符",
            location="terrain.elevation",
        ))
    for i, row in enumerate(grid.elevation):
        if len(row) != grid.cols:
            errors.append(ValidationError(
                level="error", code="E_COL_COUNT",
                message=f"第 {i} 行列数 {len(row)} 与声明列数 {grid.cols} 不符",
                location=f"terrain.elevation[{i}]",
            ))
    if len(grid.surface_types) != grid.rows:
        errors.append(ValidationError(
            level="error", code="E_SURFACE_ROW",
            message=f"地表类型行数 {len(grid.surface_types)} 与声明行数 {grid.rows} 不符",
            location="surfaces.types",
        ))
    for i, row in enumerate(grid.surface_types):
        if len(row) != grid.cols:
            errors.append(ValidationError(
                level="error", code="E_SURFACE_COL",
                message=f"地表类型第 {i} 行列数 {len(row)} 与声明列数 {grid.cols} 不符",
                location=f"surfaces.types[{i}]",
            ))


def _check_facilities(grid: Grid, facilities: list[Facility], errors: list[ValidationError]) -> None:
    fac_cells: dict[tuple[int, int], str] = {}
    for f in facilities:
        if f.capacity_m3 <= 0:
            errors.append(ValidationError(
                level="error", code="E_CAPACITY_MISSING",
                message=f"设施 '{f.id}' 容量缺失或为零 (capacity_m3={f.capacity_m3})",
                location=f"facilities[{f.id}].capacity_m3",
            ))
        if f.status not in ("active", "maintenance"):
            errors.append(ValidationError(
                level="error", code="E_FACILITY_STATUS",
                message=f"设施 '{f.id}' 状态 '{f.status}' 不合法",
                location=f"facilities[{f.id}].status",
            ))
        for cell in f.cells:
            r, c = cell[0], cell[1]
            key = (r, c)
            if r < 0 or r >= grid.rows or c < 0 or c >= grid.cols:
                errors.append(ValidationError(
                    level="error", code="E_CELL_OOB",
                    message=f"设施 '{f.id}' 引用越界网格 ({r},{c})",
                    location=f"facilities[{f.id}].cells",
                ))
                continue
            if key in fac_cells:
                errors.append(ValidationError(
                    level="warning", code="W_FACILITY_OVERLAP",
                    message=f"网格 ({r},{c}) 同时被设施 '{fac_cells[key]}' 和 '{f.id}' 覆盖",
                    location=f"facilities[{f.id}].cells",
                ))
            fac_cells[key] = f.id
        tr, tc = f.overflow_to
        if tr < 0 or tr >= grid.rows or tc < 0 or tc >= grid.cols:
            errors.append(ValidationError(
                level="error", code="E_OVERFLOW_OOB",
                message=f"设施 '{f.id}' 溢流目标 ({tr},{tc}) 越界",
                location=f"facilities[{f.id}].overflow_to",
            ))


def _check_outlets(grid: Grid, outlets: list[Outlet], errors: list[ValidationError]) -> None:
    outlet_cells: dict[tuple[int, int], list[str]] = {}
    for o in outlets:
        r, c = o.cell[0], o.cell[1]
        key = (r, c)
        if r < 0 or r >= grid.rows or c < 0 or c >= grid.cols:
            errors.append(ValidationError(
                level="error", code="E_OUTLET_OOB",
                message=f"排水口 '{o.id}' 位置 ({r},{c}) 越界",
                location=f"outlets[{o.id}].cell",
            ))
            continue
        outlet_cells.setdefault(key, []).append(o.id)

    for cell, ids in outlet_cells.items():
        if len(ids) > 1:
            errors.append(ValidationError(
                level="warning", code="W_OUTLET_CONFLICT",
                message=f"网格 ({cell[0]},{cell[1]}) 被多个排水口争抢: {ids}，外排将按排水口均分",
                location=f"outlets[{','.join(ids)}].cell",
            ))
