from __future__ import annotations

import csv
from pathlib import Path

from .models import SimResult


def export_hourly_csv(result: SimResult, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    outlet_ids = sorted(
        {oid for rec in result.records for oid in rec.outflow_by_outlet}
    )
    header = [
        "hour", "rainfall_m3", "infiltration_m3", "outflow_m3",
        "facility_storage_m3", "surface_water_m3",
    ] + [f"outflow_{oid}_m3" for oid in outlet_ids] + ["overflow_events"]

    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        for rec in result.records:
            row = [
                rec.hour,
                f"{rec.rainfall_m3:.4f}",
                f"{rec.infiltration_m3:.4f}",
                f"{rec.outflow_m3:.4f}",
                f"{rec.facility_storage_m3:.4f}",
                f"{rec.surface_water_m3:.4f}",
            ]
            for oid in outlet_ids:
                row.append(f"{rec.outflow_by_outlet.get(oid, 0.0):.4f}")
            row.append(";".join(rec.overflow_events) if rec.overflow_events else "")
            writer.writerow(row)


def generate_markdown_report(
    results: list[SimResult],
    baseline: SimResult | None = None,
    path: Path | None = None,
) -> str:
    lines: list[str] = []
    lines.append("# 海绵公园雨洪模拟报告\n")

    for result in results:
        lines.append(f"## 方案: {result.scheme_name or '未命名'}\n")
        lines.append(f"- **降雨事件**: {result.event_name}")
        lines.append(f"- **总降雨量**: {result.total_rainfall_m3:.2f} m³")
        lines.append(f"- **总下渗量**: {result.total_infiltration_m3:.2f} m³")
        lines.append(f"- **总外排量**: {result.total_outflow_m3:.2f} m³")
        lines.append(f"- **设施蓄存量**: {result.final_facility_storage_m3:.2f} m³")
        lines.append(f"- **地表残留量**: {result.final_surface_water_m3:.2f} m³")
        lines.append(f"- **水量守恒误差**: {result.balance_error_m3:.4f} m³ ({result.balance_error_pct:.4f}%)")

        if result.max_ponding_cell is not None:
            r, c = result.max_ponding_cell
            lines.append(f"- **最大积水格**: ({r},{c}), 水深 {result.max_ponding_depth_m:.4f} m")

        lines.append(f"- **外排峰值**: {result.peak_outflow_m3_h:.4f} m³/h")
        lines.append(f"- **峰现时间**: 第 {result.peak_outflow_hour} 小时")

        if result.peak_outflow_by_outlet:
            lines.append("  - 各排水口峰值:")
            for oid, vol in sorted(result.peak_outflow_by_outlet.items()):
                lines.append(f"    - {oid}: {vol:.4f} m³/h")

        if baseline is not None and baseline is not result:
            red = result.peak_reduction_vs(baseline)
            lines.append(f"- **相对基线削峰率**: {red:.1f}%")

        if result.overflow_facilities:
            lines.append("- **设施满溢顺序**:")
            for fid, hour in result.overflow_facilities:
                lines.append(f"  - {fid}: 第 {hour} 小时满溢")
        else:
            lines.append("- **设施满溢顺序**: 无设施满溢")

        lines.append("")

    if len(results) > 1:
        lines.append("## 方案对比\n")
        lines.append("| 方案 | 外排峰值(m³/h) | 峰现时间(h) | 削峰率(%) | 守恒误差(%) |")
        lines.append("|------|---------------|------------|----------|------------|")
        for result in results:
            red = result.peak_reduction_vs(baseline) if baseline else 0.0
            lines.append(
                f"| {result.scheme_name} | {result.peak_outflow_m3_h:.4f} "
                f"| {result.peak_outflow_hour} | {red:.1f} "
                f"| {result.balance_error_pct:.4f} |"
            )
        lines.append("")

        sorted_by_peak = sorted(results, key=lambda x: x.peak_outflow_m3_h)
        lines.append("### 削峰效果排序 (由优到劣)\n")
        for i, result in enumerate(sorted_by_peak, 1):
            lines.append(f"{i}. **{result.scheme_name}** — 外排峰值 {result.peak_outflow_m3_h:.4f} m³/h")
        lines.append("")

    report = "\n".join(lines)

    if path is not None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(report, encoding="utf-8")

    return report
