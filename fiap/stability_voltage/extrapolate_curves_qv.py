"""Extrapolate missing left-side QV curve points and recompute Qmin/Vmin.

This script creates new workbooks (does not modify originals) for:
1) Base case workbook
2) Renewable injection workbook

The extrapolation is conservative:
- Only fills leading NaN values in numeric voltage columns.
- Uses a local parabolic model near the first valid point.
- Limits curvature to avoid unrealistic over-extrapolation.
"""

from __future__ import annotations

import argparse
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

SHEET_REACTIVE = "Reactivos"
QMIN_CANDIDATES = ("Qmin",)
VMIN_CANDIDATES = ("Vmin",)

MAX_VERTEX_DISTANCE_PU = 0.015
MIN_VERTEX_DISTANCE_PU = 0.007


@dataclass
class WorkbookSummary:
    source_path: Path
    output_path: Path
    total_rows: int
    rows_with_leading_nan: int
    extrapolated_points: int
    qmin_changed_rows: int


def _default_input_dir() -> Path:
    root = Path(__file__).resolve().parents[2]
    return root / "temp" / "02_CP" / "01_output_sin_exportar" / "03_curvas_indices"


def _find_default_workbooks(input_dir: Path) -> Tuple[Path, Path]:
    base_path: Optional[Path] = None
    injection_path: Optional[Path] = None
    for file_path in input_dir.glob("*.xlsx"):
        low_name = file_path.name.lower()
        if "base" in low_name and base_path is None:
            base_path = file_path
        if ("inye" in low_name or "max" in low_name) and injection_path is None:
            injection_path = file_path
    if base_path is None or injection_path is None:
        raise FileNotFoundError(
            "Could not infer both workbooks in {}. Found base={}, injection={}".format(
                input_dir, base_path, injection_path
            )
        )
    return base_path, injection_path


def _copy_readable(path: Path, tmp_dir: Path, alias: str) -> Path:
    copied = tmp_dir / "{}.xlsx".format(alias)
    shutil.copy2(path, copied)
    return copied


def _resolve_column(df: pd.DataFrame, candidates: Sequence[str], label: str) -> str:
    for col in candidates:
        if col in df.columns:
            return col
    raise ValueError("Column for '{}' not found. Tried: {}".format(label, list(candidates)))


def _voltage_columns(df: pd.DataFrame) -> Tuple[np.ndarray, List[str]]:
    numeric_cols: Dict[float, str] = {}
    for col in df.columns:
        try:
            numeric_cols[float(col)] = col
        except (TypeError, ValueError):
            continue
    if not numeric_cols:
        raise ValueError(
            "No numeric voltage columns were found in '{}' sheet.".format(SHEET_REACTIVE)
        )
    voltage_values = np.array(sorted(numeric_cols.keys()), dtype=float)
    voltage_cols = [numeric_cols[v] for v in voltage_values]
    return voltage_values, voltage_cols


def _edge_slope_curvature(x_vals: np.ndarray, y_vals: np.ndarray) -> Tuple[float, float]:
    n = len(x_vals)
    if n >= 3:
        h1 = x_vals[1] - x_vals[0]
        h2 = x_vals[2] - x_vals[1]
        if h1 != 0 and abs(h1 - h2) < 1e-12:
            slope = (-3 * y_vals[0] + 4 * y_vals[1] - y_vals[2]) / (2 * h1)
            curvature = (y_vals[2] - 2 * y_vals[1] + y_vals[0]) / (h1 * h1)
            return float(slope), float(curvature)
    if n >= 2:
        h = x_vals[1] - x_vals[0]
        if h != 0:
            return float((y_vals[1] - y_vals[0]) / h), 0.0
    return 0.0, 0.0


def _extrapolate_leading_nan(
    x_vals: np.ndarray,
    y_vals: np.ndarray,
) -> Tuple[np.ndarray, int]:
    y = np.array(y_vals, dtype=float, copy=True)
    nan_mask = np.isnan(y)
    if not nan_mask.any():
        return y, 0

    valid_idx = np.flatnonzero(~nan_mask)
    if valid_idx.size == 0:
        return y, 0

    first_valid = int(valid_idx[0])
    if valid_idx.size >= 2 and nan_mask.any():
        y = np.array(
            pd.Series(y).interpolate(limit_direction="both").values,
            dtype=float,
            copy=True,
        )

    if first_valid == 0:
        return y, 0

    if valid_idx.size == 1:
        y[:first_valid] = y[first_valid]
        return y, first_valid

    edge_idx = valid_idx[: min(5, valid_idx.size)]
    x_edge = x_vals[edge_idx]
    y_edge = y[edge_idx]
    slope, curvature = _edge_slope_curvature(x_edge, y_edge)

    curvature = max(float(curvature), 0.0)
    if slope > 0:
        min_curv = slope / MAX_VERTEX_DISTANCE_PU
        max_curv = slope / MIN_VERTEX_DISTANCE_PU
        curvature = max(curvature, min_curv)
        curvature = min(curvature, max_curv)

    x0 = x_vals[first_valid]
    y0 = y[first_valid]
    dx = x_vals[:first_valid] - x0
    predicted = y0 + slope * dx + 0.5 * curvature * (dx**2)

    local_diffs = np.diff(y_edge)
    ref_step = float(np.nanmedian(np.abs(local_diffs))) if local_diffs.size else 0.0
    step_cap = max(10.0, 2.8 * ref_step)

    y[:first_valid] = predicted
    for idx in range(first_valid - 1, -1, -1):
        low = y[idx + 1] - step_cap
        high = y[idx + 1] + step_cap
        y[idx] = min(max(y[idx], low), high)

    return y, first_valid


def _recompute_vmin(curves: np.ndarray, voltage_values: np.ndarray) -> np.ndarray:
    vmin = np.empty(curves.shape[0], dtype=float)
    for i in range(curves.shape[0]):
        row = curves[i]
        if np.isnan(row).all():
            vmin[i] = np.nan
            continue
        vmin[i] = float(voltage_values[int(np.nanargmin(row))])
    return vmin


def _process_reactives(df: pd.DataFrame) -> Tuple[pd.DataFrame, int, int, int]:
    qmin_col = _resolve_column(df, QMIN_CANDIDATES, "qmin")
    vmin_col = _resolve_column(df, VMIN_CANDIDATES, "vmin")
    voltage_values, voltage_cols = _voltage_columns(df)

    out = df.copy()
    curves = out[voltage_cols].apply(pd.to_numeric, errors="coerce").to_numpy(dtype=float)
    qmin_before = pd.to_numeric(out[qmin_col], errors="coerce").to_numpy(dtype=float)

    filled_curves = np.empty_like(curves)
    rows_with_leading_nan = 0
    extrapolated_points = 0

    for i in range(curves.shape[0]):
        filled_row, points_filled = _extrapolate_leading_nan(voltage_values, curves[i])
        if points_filled > 0:
            rows_with_leading_nan += 1
            extrapolated_points += points_filled
        filled_curves[i] = filled_row

    qmin_after = np.nanmin(filled_curves, axis=1)
    vmin_after = _recompute_vmin(filled_curves, voltage_values)
    qmin_changed_rows = int(np.sum(~np.isclose(qmin_after, qmin_before, atol=1e-9, equal_nan=True)))

    out.loc[:, voltage_cols] = filled_curves
    out.loc[:, qmin_col] = qmin_after
    out.loc[:, vmin_col] = vmin_after
    return out, rows_with_leading_nan, extrapolated_points, qmin_changed_rows


def extrapolate_workbook(
    workbook_path: Path,
    output_dir: Path,
    suffix: str,
    alias: str,
) -> WorkbookSummary:
    output_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir = output_dir / "_tmp_readable_inputs"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    source_for_read = workbook_path
    try:
        source_for_read = _copy_readable(workbook_path, tmp_dir, alias)
    except PermissionError as exc:
        raise PermissionError(
            "Could not copy workbook {}. Close it in Excel and retry.".format(workbook_path)
        ) from exc

    try:
        excel_file = pd.ExcelFile(source_for_read)
        sheets = {name: excel_file.parse(name) for name in excel_file.sheet_names}
        if SHEET_REACTIVE not in sheets:
            raise ValueError("Sheet '{}' not found in {}.".format(SHEET_REACTIVE, workbook_path))

        (
            sheets[SHEET_REACTIVE],
            rows_with_leading_nan,
            extrapolated_points,
            qmin_changed_rows,
        ) = _process_reactives(sheets[SHEET_REACTIVE])

        output_path = output_dir / "{}_{}.xlsx".format(workbook_path.stem, suffix)
        with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
            for name in excel_file.sheet_names:
                sheets[name].to_excel(writer, sheet_name=name, index=False)

        return WorkbookSummary(
            source_path=workbook_path,
            output_path=output_path,
            total_rows=int(sheets[SHEET_REACTIVE].shape[0]),
            rows_with_leading_nan=rows_with_leading_nan,
            extrapolated_points=extrapolated_points,
            qmin_changed_rows=qmin_changed_rows,
        )
    finally:
        for file_path in tmp_dir.glob("*.xlsx"):
            try:
                file_path.unlink()
            except OSError:
                pass
        try:
            tmp_dir.rmdir()
        except OSError:
            pass


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Extrapolate missing left-side QV data in Reactivos sheet and "
            "recompute Qmin/Vmin. Creates new output workbooks."
        )
    )
    parser.add_argument("--input-dir", type=Path, default=_default_input_dir())
    parser.add_argument("--base", type=Path, default=None)
    parser.add_argument("--inyeccion", type=Path, default=None)
    parser.add_argument("--output-dir", type=Path, default=None)
    parser.add_argument("--suffix", type=str, default="extrapolado")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.base is None or args.inyeccion is None:
        inferred_base, inferred_inj = _find_default_workbooks(args.input_dir)
        base_path = args.base or inferred_base
        inj_path = args.inyeccion or inferred_inj
    else:
        base_path = args.base
        inj_path = args.inyeccion

    output_dir = args.output_dir or args.input_dir / "06_curvas_qv_extrapoladas"
    summaries = [
        extrapolate_workbook(base_path, output_dir, args.suffix, alias="base"),
        extrapolate_workbook(inj_path, output_dir, args.suffix, alias="inyeccion"),
    ]

    for summary in summaries:
        print("Created:", summary.output_path)
        print("  Source:", summary.source_path)
        print("  Rows in Reactivos:", summary.total_rows)
        print("  Rows with leading NaN:", summary.rows_with_leading_nan)
        print("  Extrapolated points:", summary.extrapolated_points)
        print("  Rows with updated Qmin:", summary.qmin_changed_rows)


if __name__ == "__main__":
    main()
