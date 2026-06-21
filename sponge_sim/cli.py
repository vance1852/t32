from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .models import (
    Grid, Facility, Outlet, RainfallEvent,
    build_grid, load_facilities, load_outlets, load_rainfall,
    ValidationError,
)
from .simulation import simulate
from .validation import validate_inputs
from .report import export_hourly_csv, generate_markdown_report


def _load_scheme(baseline_dir: Path, scheme_dir: Path) -> tuple[Grid, list[Facility], list[Outlet]]:
    terrain_p = scheme_dir / "terrain.json" if (scheme_dir / "terrain.json").exists() else baseline_dir / "terrain.json"
    surfaces_p = scheme_dir / "surfaces.json" if (scheme_dir / "surfaces.json").exists() else baseline_dir / "surfaces.json"
    facilities_p = scheme_dir / "facilities.json" if (scheme_dir / "facilities.json").exists() else baseline_dir / "facilities.json"
    outlets_p = scheme_dir / "outlets.json" if (scheme_dir / "outlets.json").exists() else baseline_dir / "outlets.json"

    grid = build_grid(terrain_p, surfaces_p)
    facilities = load_facilities(facilities_p)
    outlets = load_outlets(outlets_p)
    return grid, facilities, outlets


def _find_event(rainfall: list[RainfallEvent], name: str) -> RainfallEvent | None:
    for e in rainfall:
        if e.name == name or str(e.return_period_years) in name:
            return e
    return None


def _print_errors(errors: list[ValidationError]) -> bool:
    has_error = False
    for e in errors:
        tag = e.level.upper()
        prefix = f"[{tag}] {e.code}"
        loc = f" @ {e.location}" if e.location else ""
        print(f"  {prefix}: {e.message}{loc}", file=sys.stderr)
        if e.level == "error":
            has_error = True
    return has_error


def cmd_validate(args: argparse.Namespace) -> None:
    grid, facilities, outlets = _load_scheme(
        Path(args.baseline), Path(args.baseline)
    )
    errors = validate_inputs(grid, facilities, outlets)
    if not errors:
        print("校验通过，未发现错误或警告。")
    else:
        print(f"共发现 {len(errors)} 条问题：")
        has_error = _print_errors(errors)
        if has_error:
            sys.exit(1)


def cmd_run(args: argparse.Namespace) -> None:
    scheme_dir = Path(args.scheme) if args.scheme else Path(args.baseline)
    grid, facilities, outlets = _load_scheme(Path(args.baseline), scheme_dir)

    errors = validate_inputs(grid, facilities, outlets)
    err_errors = [e for e in errors if e.level == "error"]
    if err_errors:
        print("输入校验未通过，请先修复以下错误：", file=sys.stderr)
        _print_errors(err_errors)
        sys.exit(1)
    if errors:
        _print_errors(errors)

    rainfall = load_rainfall(Path(args.rainfall))
    event = _find_event(rainfall, args.event)
    if event is None:
        print(f"未找到降雨事件 '{args.event}'，可用事件: {[e.name for e in rainfall]}", file=sys.stderr)
        sys.exit(1)

    scheme_name = args.name or scheme_dir.name
    result = simulate(grid, facilities, outlets, event, scheme_name=scheme_name)

    print(f"\n=== 方案: {result.scheme_name} | 降雨: {result.event_name} ===")
    print(f"  总降雨: {result.total_rainfall_m3:.2f} m3")
    print(f"  总下渗: {result.total_infiltration_m3:.2f} m3")
    print(f"  总外排: {result.total_outflow_m3:.2f} m3")
    print(f"  外排峰值: {result.peak_outflow_m3_h:.4f} m3/h (第{result.peak_outflow_hour}小时)")
    print(f"  守恒误差: {result.balance_error_m3:.4f} m3 ({result.balance_error_pct:.4f}%)")
    if result.max_ponding_cell:
        r, c = result.max_ponding_cell
        print(f"  最大积水格: ({r},{c}) 水深 {result.max_ponding_depth_m:.4f} m")
    if result.overflow_facilities:
        print("  设施满溢:")
        for fid, hour in result.overflow_facilities:
            print(f"    {fid}: 第{hour}小时")


def cmd_compare(args: argparse.Namespace) -> None:
    baseline_dir = Path(args.baseline)
    rainfall = load_rainfall(Path(args.rainfall))
    event = _find_event(rainfall, args.event)
    if event is None:
        print(f"未找到降雨事件 '{args.event}'", file=sys.stderr)
        sys.exit(1)

    scheme_dirs = [Path(s) for s in args.schemes]
    all_dirs = [baseline_dir] + scheme_dirs

    results = []
    for sd in all_dirs:
        grid, facilities, outlets = _load_scheme(baseline_dir, sd)
        errors = validate_inputs(grid, facilities, outlets)
        err_errors = [e for e in errors if e.level == "error"]
        if err_errors:
            print(f"方案 '{sd.name}' 校验失败，跳过：", file=sys.stderr)
            _print_errors(err_errors)
            continue
        name = sd.name
        result = simulate(grid, facilities, outlets, event, scheme_name=name)
        results.append(result)

    if not results:
        print("无可运行方案", file=sys.stderr)
        sys.exit(1)

    baseline_result = results[0] if results else None
    report = generate_markdown_report(results, baseline=baseline_result)
    print(report)


def cmd_export(args: argparse.Namespace) -> None:
    scheme_dir = Path(args.scheme) if args.scheme else Path(args.baseline)
    grid, facilities, outlets = _load_scheme(Path(args.baseline), scheme_dir)

    errors = validate_inputs(grid, facilities, outlets)
    err_errors = [e for e in errors if e.level == "error"]
    if err_errors:
        print("输入校验未通过：", file=sys.stderr)
        _print_errors(err_errors)
        sys.exit(1)

    rainfall = load_rainfall(Path(args.rainfall))
    event = _find_event(rainfall, args.event)
    if event is None:
        print(f"未找到降雨事件 '{args.event}'", file=sys.stderr)
        sys.exit(1)

    scheme_name = args.name or scheme_dir.name
    result = simulate(grid, facilities, outlets, event, scheme_name=scheme_name)

    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)

    csv_path = out_dir / f"{scheme_name}_{event.name}_hourly.csv"
    export_hourly_csv(result, csv_path)
    print(f"逐时水量账本已导出: {csv_path}")

    md_path = out_dir / f"{scheme_name}_{event.name}_report.md"
    generate_markdown_report([result], path=md_path)
    print(f"Markdown 报告已导出: {md_path}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sponge-sim",
        description="海绵公园雨洪模拟命令行工具",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_val = sub.add_parser("validate", help="校验输入数据")
    p_val.add_argument("--baseline", required=True, help="基线数据目录")

    p_run = sub.add_parser("run", help="运行单个方案模拟")
    p_run.add_argument("--baseline", required=True, help="基线数据目录")
    p_run.add_argument("--scheme", default=None, help="方案数据目录(缺省用基线)")
    p_run.add_argument("--rainfall", required=True, help="降雨数据文件")
    p_run.add_argument("--event", required=True, help="降雨事件名称或重现期")
    p_run.add_argument("--name", default=None, help="方案显示名称")

    p_cmp = sub.add_parser("compare", help="批量比较多个方案")
    p_cmp.add_argument("--baseline", required=True, help="基线数据目录")
    p_cmp.add_argument("--schemes", nargs="+", required=True, help="待比较方案目录列表")
    p_cmp.add_argument("--rainfall", required=True, help="降雨数据文件")
    p_cmp.add_argument("--event", required=True, help="降雨事件名称或重现期")

    p_exp = sub.add_parser("export", help="导出逐时水量账本和 Markdown 报告")
    p_exp.add_argument("--baseline", required=True, help="基线数据目录")
    p_exp.add_argument("--scheme", default=None, help="方案数据目录(缺省用基线)")
    p_exp.add_argument("--rainfall", required=True, help="降雨数据文件")
    p_exp.add_argument("--event", required=True, help="降雨事件名称或重现期")
    p_exp.add_argument("--name", default=None, help="方案显示名称")
    p_exp.add_argument("--output", required=True, help="输出目录")

    return parser


def main() -> None:
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    parser = build_parser()
    args = parser.parse_args()
    commands = {
        "validate": cmd_validate,
        "run": cmd_run,
        "compare": cmd_compare,
        "export": cmd_export,
    }
    cmd_func = commands.get(args.command)
    if cmd_func is None:
        parser.print_help()
        sys.exit(1)
    cmd_func(args)


if __name__ == "__main__":
    main()
