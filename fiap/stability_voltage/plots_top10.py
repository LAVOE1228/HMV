"""Comparativos QV por escenario y bus (Caso Base vs Maxima Inyeccion).

Flujo:
1) En cada escenario (Año, Demanda, Temporada), se selecciona en inyeccion
   la contingencia con Qmin mas positivo para cada bus.
2) Para cada bus se incluyen contingencias obligatorias (si existen) y se
   completa hasta top_n con las de Qmin mas positivo en inyeccion.
3) Para cada bus se genera un grafico con dos paneles:
   - Izquierda: Caso Base
   - Derecha: Maxima Inyeccion
4) Se guardan archivos HTML y SVG en una carpeta por escenario.
"""

from __future__ import annotations

import argparse
import re
import shutil
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import pandas as pd
import plotly.graph_objects as go
from plotly.colors import qualitative
from plotly.subplots import make_subplots

SHEET_REACTIVE = "Reactivos"

YEAR_CANDIDATES = ("Año", "AÃ±o")
DEMAND_CANDIDATES = ("Demanda",)
SEASON_CANDIDATES = ("Temporada",)
BUS_CANDIDATES = ("Bus",)
BUS_NAME_CANDIDATES = ("Nombre",)
CONTINGENCY_CANDIDATES = ("Contingencia",)
QMIN_CANDIDATES = ("Qmin",)

SCENARIO_KEYS = ("year", "demand", "season")
MATCH_KEYS = ("bus", "contingency")
REQUIRED_CONTINGENCIES = (
    "BASE CASE",
    "SVC-LSA_STC LSA(T4)",
    "STC1 PAN3_STC PAN3(1)",
    "SVC-PAN2_STC PAN2(T4)",
)
IGNORED_CONTINGENCIES = (
    "STC2 PAN3_STC PAN3(1)",
    "STC2 PAN3_STC PAN3(1)",
    "LSA230_EHIG230(4C)",
    "LSA230_ECO230(2D)",
    "CHO230_EHIG230(4B)",
    "LSA230_VEL230(52)",
    "LSA230_SCR230(9C)",
    "LSA230_LHU230(6A)",
    "ECO230_BUR230(3C)",
    "CHO230_PAN3 230(8B)",
)
REQUIRED_CONTINGENCIES_ORDER = {
    name.casefold(): idx for idx, name in enumerate(REQUIRED_CONTINGENCIES)
}
IGNORED_CONTINGENCIES_NORM = {name.casefold() for name in IGNORED_CONTINGENCIES}


def _resolve_column(df: pd.DataFrame, candidates: Sequence[str], label: str) -> str:
    for col in candidates:
        if col in df.columns:
            return col
    raise ValueError("Column for '{}' not found. Tried: {}".format(label, list(candidates)))


def _column_mapping(df: pd.DataFrame) -> Dict[str, str]:
    return {
        _resolve_column(df, YEAR_CANDIDATES, "year"): "year",
        _resolve_column(df, DEMAND_CANDIDATES, "demand"): "demand",
        _resolve_column(df, SEASON_CANDIDATES, "season"): "season",
        _resolve_column(df, BUS_CANDIDATES, "bus"): "bus",
        _resolve_column(df, BUS_NAME_CANDIDATES, "bus_name"): "bus_name",
        _resolve_column(df, CONTINGENCY_CANDIDATES, "contingency"): "contingency",
        _resolve_column(df, QMIN_CANDIDATES, "qmin"): "qmin",
    }


def _to_float(value) -> Optional[float]:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _get_numeric_voltage_cols(df: pd.DataFrame) -> Dict[float, str]:
    numeric_cols: Dict[float, str] = {}
    for col in df.columns:
        maybe_float = _to_float(col)
        if maybe_float is not None:
            numeric_cols[maybe_float] = col
    return numeric_cols


def _safe_slug(value) -> str:
    return re.sub(r"[^0-9A-Za-z_-]+", "_", str(value)).strip("_")


def _copy_readable(path: Path, tmp_dir: Path, alias: str) -> Path:
    copied = tmp_dir / "{}.xlsx".format(alias)
    shutil.copy2(path, copied)
    return copied


def _normalize_text(value) -> str:
    return str(value).strip().casefold()


def _default_input_dir() -> Path:
    root = Path(__file__).resolve().parents[2]
    return root / "temp" / "01_CP" / "01_output_sin_exportar" / "03_curvas_indices"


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


def _try_write_svg(fig: go.Figure, svg_path: Path) -> bool:
    try:
        fig.write_image(svg_path)
        return True
    except Exception as exc:
        print("Warning: no se pudo guardar SVG en {} ({})".format(svg_path, exc))
        return False


def compare_worst_qv_curves_per_bus(
    base_workbook: Path,
    injection_workbook: Path,
    output_dir: Path,
    top_n: int = 12,
) -> List[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    created_files: List[Path] = []

    tmp_dir = output_dir / "_tmp_readable_inputs"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    try:
        readable_base = _copy_readable(base_workbook, tmp_dir, "base")
        readable_inj = _copy_readable(injection_workbook, tmp_dir, "injection")
        df_base = pd.read_excel(readable_base, sheet_name=SHEET_REACTIVE)
        df_inj = pd.read_excel(readable_inj, sheet_name=SHEET_REACTIVE)
    except PermissionError as exc:
        raise PermissionError(
            "Could not copy/read one of the Excel files. "
            "Close the workbook in Excel or pass an unlocked copy with --base/--inyeccion."
        ) from exc

    df_base = df_base.rename(columns=_column_mapping(df_base)).copy()
    df_inj = df_inj.rename(columns=_column_mapping(df_inj)).copy()

    df_base["qmin"] = pd.to_numeric(df_base["qmin"], errors="coerce")
    df_inj["qmin"] = pd.to_numeric(df_inj["qmin"], errors="coerce")

    base_numeric_cols = _get_numeric_voltage_cols(df_base)
    inj_numeric_cols = _get_numeric_voltage_cols(df_inj)
    common_x = sorted(set(base_numeric_cols.keys()).intersection(inj_numeric_cols.keys()))
    if not common_x:
        raise ValueError("No common numeric voltage columns found between both files.")

    base_curve_cols = [base_numeric_cols[x] for x in common_x]
    inj_curve_cols = [inj_numeric_cols[x] for x in common_x]
    df_base[base_curve_cols] = df_base[base_curve_cols].apply(pd.to_numeric, errors="coerce")
    df_inj[inj_curve_cols] = df_inj[inj_curve_cols].apply(pd.to_numeric, errors="coerce")

    scenarios = (
        df_inj[list(SCENARIO_KEYS)]
        .drop_duplicates()
        .sort_values(list(SCENARIO_KEYS))
        .itertuples(index=False)
    )
    palette = qualitative.Plotly + qualitative.D3 + qualitative.G10 + qualitative.Set3

    for year, demand, season in scenarios:
        mask_inj = (
            (df_inj["year"] == year) & (df_inj["demand"] == demand) & (df_inj["season"] == season)
        )
        inj_scenario = df_inj.loc[mask_inj].copy()
        if inj_scenario.empty:
            continue

        mask_base = (
            (df_base["year"] == year)
            & (df_base["demand"] == demand)
            & (df_base["season"] == season)
        )
        base_scenario = df_base.loc[mask_base].sort_values("qmin", na_position="last").copy()
        base_lookup = (
            base_scenario.drop_duplicates(subset=list(MATCH_KEYS), keep="first")
            .set_index(list(MATCH_KEYS), drop=False)
            .to_dict(orient="index")
        )

        scenario_dir = output_dir / "{}_{}_{}".format(
            _safe_slug(year), _safe_slug(demand), _safe_slug(season)
        )
        scenario_dir.mkdir(parents=True, exist_ok=True)

        for (bus, bus_name), bus_inj_data in inj_scenario.groupby(
            ["bus", "bus_name"], dropna=False
        ):
            bus_inj_data = bus_inj_data.copy()
            bus_inj_data["_cont_norm"] = bus_inj_data["contingency"].map(_normalize_text)
            bus_inj_data = bus_inj_data[
                ~bus_inj_data["_cont_norm"].isin(IGNORED_CONTINGENCIES_NORM)
            ].copy()
            if bus_inj_data.empty:
                continue

            required_rows = bus_inj_data[
                bus_inj_data["_cont_norm"].isin(REQUIRED_CONTINGENCIES_ORDER.keys())
            ].copy()
            required_rows["_required_order"] = required_rows["_cont_norm"].map(
                REQUIRED_CONTINGENCIES_ORDER
            )
            required_rows = required_rows.sort_values(
                by=["_required_order", "qmin"], ascending=[True, False], na_position="last"
            ).drop_duplicates(subset=["_cont_norm"], keep="first")

            remaining_slots = max(top_n - len(required_rows), 0)
            filler_rows = bus_inj_data[
                ~bus_inj_data["_cont_norm"].isin(required_rows["_cont_norm"])
            ]
            filler_rows = (
                filler_rows.dropna(subset=["qmin"])
                .sort_values("qmin", ascending=False)
                .head(remaining_slots)
            )

            selected_rows = pd.concat([required_rows, filler_rows], ignore_index=True).head(top_n)
            selected_rows = selected_rows.reset_index(drop=True)
            if selected_rows.empty:
                continue

            fig = make_subplots(
                rows=1,
                cols=2,
                subplot_titles=("Caso Base", "Maxima Inyeccion Renovable"),
                shared_yaxes=True,
                horizontal_spacing=0.08,
            )

            missing_in_base = 0
            for idx, row in selected_rows.iterrows():
                contingency = row["contingency"]
                color = palette[idx % len(palette)]
                key = (bus, contingency)
                base_row = base_lookup.get(key)

                q_inj = [row[col] for col in inj_curve_cols]
                fig.add_trace(
                    go.Scatter(
                        x=common_x,
                        y=q_inj,
                        mode="lines",
                        line=dict(color=color, width=2.3),
                        name=str(contingency),  # Solo nombre de contingencia
                        legendgroup=str(contingency),
                        showlegend=True,
                        hovertemplate=(
                            "<b>{}</b><br>Bus: {} - {}<br>Escenario: {} | {} | {}<br>"
                            + "Voltaje: %{{x:.2f}} pu<br>Q: %{{y:.2f}} Mvar<extra>Inyeccion</extra>"
                        ).format(contingency, bus, bus_name, year, demand, season),
                    ),
                    row=1,
                    col=2,
                )

                if base_row is not None:
                    q_base = [base_row[col] for col in base_curve_cols]
                    fig.add_trace(
                        go.Scatter(
                            x=common_x,
                            y=q_base,
                            mode="lines",
                            line=dict(color=color, width=2.3),
                            name=str(contingency),
                            legendgroup=str(contingency),
                            showlegend=False,
                            hovertemplate=(
                                "<b>{}</b><br>Bus: {} - {}<br>Escenario: {} | {} | {}<br>"
                                + "Voltaje: %{{x:.2f}} pu<br>Q: %{{y:.2f}} Mvar<extra>Caso Base</extra>"
                            ).format(contingency, bus, bus_name, year, demand, season),
                        ),
                        row=1,
                        col=1,
                    )
                else:
                    missing_in_base += 1

            if missing_in_base:
                fig.add_annotation(
                    text="Contingencias sin curva en base: {}".format(missing_in_base),
                    xref="paper",
                    yref="paper",
                    x=0.02,
                    y=1.08,
                    showarrow=False,
                    font=dict(size=11, color="crimson"),
                )

            fig.update_xaxes(title_text="Voltaje (pu)", row=1, col=1)
            fig.update_xaxes(title_text="Voltaje (pu)", row=1, col=2)
            fig.update_yaxes(title_text="Potencia Reactiva (Mvar)", row=1, col=1)
            fig.update_layout(
                template="plotly_white",
                width=1550,
                height=720,
                title=dict(
                    text="{} {} {} | Bus: {} ({})".format(
                        year, demand.upper(), season.upper(), bus_name, bus
                    ),
                    x=0.5,
                    xanchor="center",
                ),
                legend=dict(title="Contingencia", x=1.02, y=1.0, xanchor="left", yanchor="top"),
                margin=dict(l=60, r=250, t=95, b=70),
            )

            base_filename = "Bus_{}_{}".format(_safe_slug(bus), _safe_slug(bus_name))
            html_path = scenario_dir / "{}.html".format(base_filename)
            svg_path = scenario_dir / "{}.svg".format(base_filename)

            fig.write_html(html_path, include_plotlyjs="cdn")
            created_files.append(html_path)
            print("Created:", html_path)

            if _try_write_svg(fig, svg_path):
                created_files.append(svg_path)
                print("Created:", svg_path)

    return created_files


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Genera comparativos QV por escenario y por bus. "
            "Incluye contingencias obligatorias si existen y completa hasta top-n por Qmin mas positivo."
        )
    )
    parser.add_argument("--input-dir", type=Path, default=_default_input_dir())
    parser.add_argument("--base", type=Path, default=None)
    parser.add_argument("--inyeccion", type=Path, default=None)
    parser.add_argument("--top-n", type=int, default=12)
    parser.add_argument("--output-dir", type=Path, default=None)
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

    output_dir = args.output_dir or args.input_dir / "04_comparativo_top_qmin_por_bus"
    created = compare_worst_qv_curves_per_bus(
        base_workbook=base_path,
        injection_workbook=inj_path,
        output_dir=output_dir,
        top_n=args.top_n,
    )
    if not created:
        print("No files were generated (no valid scenarios found).")


if __name__ == "__main__":
    main()
