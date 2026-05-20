"""Comparativos de margenes Base vs Escenario Renovable (por temporada).

Principios:
1) El archivo "renovable" representa un escenario global del sistema, no
   inyeccion en cada barra.
2) Se calcula sensibilidad por bus comparando Base vs Renovable para cada
   escenario (Año, Demanda, Temporada).
3) Las salidas se agrupan por Temporada y muestran evolucion por Año,
   incluyendo las distintas demandas en la misma figura si existen.
"""

from __future__ import annotations

import colorsys
import re
import shutil
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

SHEET_REACTIVE = "Reactivos"

YEAR_CANDIDATES = ("Año", "AÃ±o", "AÃƒÂ±o")
DEMAND_CANDIDATES = ("Demanda",)
SEASON_CANDIDATES = ("Temporada",)
BUS_CANDIDATES = ("Bus",)
BUS_NAME_CANDIDATES = ("Nombre",)
CONTINGENCY_CANDIDATES = ("Contingencia",)
QMIN_CANDIDATES = ("Qmin",)
VMIN_CANDIDATES = ("Vmin",)

SCENARIO_KEYS = ("year", "demand", "season")
MATCH_KEYS = ("bus", "contingency")
BASE_CASE_CONTINGENCY = "BASE CASE"

BUS_PRESENTATION_ORDER = [6011, 6182, 6520, 6009, 6460, 6001, 6005, 6002, 6018, 6173]
DEMAND_PREFERRED_ORDER = ["Max", "Med", "MedAm", "MedPm", "MedNoct", "Min"]
# Paletas de alto contraste (pensadas para 3 años, con repetición si hiciera falta)
LLUV_BASE_TONES = ["#0b3c8c", "#1f77ff", "#58c4ff"]
SEC_BASE_TONES = ["#8a5a00", "#f5a300", "#ffd34d"]
BUS_TONES = [
    "#4E79A7",
    "#59A14F",
    "#F28E2B",
    "#E15759",
    "#76B7B2",
    "#EDC948",
    "#B07AA1",
    "#FF9DA7",
    "#9C755F",
    "#BAB0AC",
]
YEAR_PATTERN_SHAPES = ["", ".", "/", "+", "-", "\\"]
YEAR_LEGEND_SYMBOLS = ["square-open", "square-open-dot", "line-ne-open"]

SCENARIO_MATCH_KEYS = ("year", "demand", "season", "bus", "contingency")
SHEET_METRICS = "Metricas_CVSI_CQSI"
SHEET_USED_CURVES = "Curvas_Utilizadas"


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
        _resolve_column(df, VMIN_CANDIDATES, "vmin"): "vmin",
    }


def _safe_slug(value) -> str:
    return re.sub(r"[^0-9A-Za-z_-]+", "_", str(value)).strip("_")


def _copy_readable(path: Path, tmp_dir: Path, alias: str) -> Path:
    copied = tmp_dir / "{}.xlsx".format(alias)
    shutil.copy2(path, copied)
    return copied


def _try_write_svg(fig: go.Figure, svg_path: Path) -> bool:
    try:
        fig.write_image(svg_path)
        return True
    except Exception as exc:
        print("Warning: no se pudo guardar SVG en {} ({})".format(svg_path, exc))
        return False


def _write_dual(fig: go.Figure, base_path_no_ext: Path, created: List[Path]) -> None:
    html_path = base_path_no_ext.with_suffix(".html")
    svg_path = base_path_no_ext.with_suffix(".svg")
    fig.write_html(html_path, include_plotlyjs="cdn")
    created.append(html_path)
    print("Created:", html_path)
    if _try_write_svg(fig, svg_path):
        created.append(svg_path)
        print("Created:", svg_path)


def _safe_pct(num: float, den: float) -> float:
    if pd.isna(den) or den == 0:
        return float("nan")
    return ((num - den) / den) * 100.0


def _normalize_data_types(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["bus"] = pd.to_numeric(out["bus"], errors="coerce").astype("Int64")
    out["qmin"] = pd.to_numeric(out["qmin"], errors="coerce")
    out["vmin"] = pd.to_numeric(out["vmin"], errors="coerce")
    out["contingency"] = out["contingency"].astype(str)
    out["bus_name"] = out["bus_name"].astype(str)
    out["year"] = pd.to_numeric(out["year"], errors="coerce").astype("Int64")
    out["demand"] = out["demand"].astype(str)
    out["season"] = out["season"].astype(str)
    return out


def _pick_first_negative_qmin_desc(df: pd.DataFrame) -> Optional[pd.Series]:
    """Ordena Qmin de forma descendente y devuelve el primer registro con Qmin < 0."""
    if df.empty:
        return None
    ordered = df.dropna(subset=["qmin"]).sort_values("qmin", ascending=False)
    negatives = ordered[ordered["qmin"] < 0]
    if negatives.empty:
        return None
    return negatives.iloc[0]


def _pick_contingency_row(df: pd.DataFrame, contingency_name: str) -> Optional[pd.Series]:
    """Devuelve una fila para una contingencia específica (case-insensitive)."""
    if df.empty:
        return None
    target = str(contingency_name).strip().casefold()
    filt = df[df["contingency"].astype(str).str.strip().str.casefold() == target]
    filt = filt.dropna(subset=["qmin"])
    if filt.empty:
        return None
    # Si hubiera duplicados, toma la de mayor Qmin para mantener coherencia
    # con el criterio de ordenamiento descendente.
    return filt.sort_values("qmin", ascending=False).iloc[0]


def _build_scenario_bus_metrics(
    df_base_sc: pd.DataFrame,
    df_inj_sc: pd.DataFrame,
    year,
    demand,
    season,
    selector_source: str = "injection",
) -> pd.DataFrame:
    if selector_source not in {"injection", "base_case_contingency"}:
        raise ValueError("selector_source must be 'injection' or 'base_case_contingency'")

    base_lookup = (
        df_base_sc.sort_values("qmin", na_position="last")
        .drop_duplicates(subset=list(MATCH_KEYS), keep="first")
        .set_index(list(MATCH_KEYS), drop=False)
        .to_dict(orient="index")
    )

    rows: List[Dict] = []
    if selector_source == "base_case_contingency":
        # En este modo, SIEMPRE se analiza la contingencia BASE CASE.
        # No se aplica criterio de peor contingencia.
        for (bus, bus_name), _ in df_base_sc.groupby(["bus", "bus_name"], dropna=True):
            base_pick = _pick_contingency_row(
                df_base_sc[df_base_sc["bus"] == bus],
                BASE_CASE_CONTINGENCY,
            )
            inj_pick = _pick_contingency_row(
                df_inj_sc[df_inj_sc["bus"] == bus],
                BASE_CASE_CONTINGENCY,
            )
            if base_pick is None or inj_pick is None:
                continue

            cont = BASE_CASE_CONTINGENCY
            base_row = base_pick.to_dict()
            inj_row = inj_pick.to_dict()
            base_source = "base_case_contingency"

            q_base = float(base_row["qmin"])
            q_inj = float(inj_row["qmin"])
            v_base = float(base_row["vmin"]) if not pd.isna(base_row["vmin"]) else float("nan")
            v_inj = float(inj_row["vmin"]) if not pd.isna(inj_row["vmin"]) else float("nan")

            rows.append(
                {
                    "year": int(year),
                    "demand": str(demand),
                    "season": str(season),
                    "bus": int(bus),
                    "bus_name": str(bus_name),
                    "contingency_inyeccion": str(cont),
                    "contingency_base": str(cont),
                    "contingency": str(cont),
                    "qmin_base": q_base,
                    "qmin_renovable": q_inj,
                    "vmin_base": v_base,
                    "vmin_renovable": v_inj,
                    "delta_qmin": q_inj - q_base,
                    "delta_vmin": v_inj - v_base,
                    "cqsi_pct": _safe_pct(q_inj, q_base),
                    "cvsi_pct": _safe_pct(v_inj, v_base),
                    "base_match": base_source,
                    "selector_source": selector_source,
                }
            )
        return pd.DataFrame(rows)

    selected_df = df_inj_sc
    for (bus, bus_name), bus_selected_data in selected_df.groupby(["bus", "bus_name"], dropna=True):
        selected_row = _pick_first_negative_qmin_desc(bus_selected_data)
        if selected_row is None:
            continue

        cont = selected_row["contingency"]
        base_source = "same_contingency"
        inj_row = selected_row
        base_row = base_lookup.get((bus, cont))
        if base_row is None:
            base_pick = _pick_first_negative_qmin_desc(df_base_sc[df_base_sc["bus"] == bus])
            if base_pick is None:
                continue
            base_row = base_pick.to_dict()
            base_source = "worst_bus_fallback"

        q_base = float(base_row["qmin"])
        q_inj = float(inj_row["qmin"])
        v_base = float(base_row["vmin"]) if not pd.isna(base_row["vmin"]) else float("nan")
        v_inj = float(inj_row["vmin"]) if not pd.isna(inj_row["vmin"]) else float("nan")

        rows.append(
            {
                "year": int(year),
                "demand": str(demand),
                "season": str(season),
                "bus": int(bus),
                "bus_name": str(bus_name),
                "contingency_inyeccion": str(cont),
                "contingency_base": str(base_row["contingency"]),
                "contingency": str(cont),
                "qmin_base": q_base,
                "qmin_renovable": q_inj,
                "vmin_base": v_base,
                "vmin_renovable": v_inj,
                "delta_qmin": q_inj - q_base,
                "delta_vmin": v_inj - v_base,
                "cqsi_pct": _safe_pct(q_inj, q_base),
                "cvsi_pct": _safe_pct(v_inj, v_base),
                "base_match": base_source,
                "selector_source": selector_source,
            }
        )
    return pd.DataFrame(rows)


def _demand_order(values: Sequence[str]) -> List[str]:
    present = list(dict.fromkeys([str(v) for v in values]))
    ordered = [d for d in DEMAND_PREFERRED_ORDER if d in present]
    ordered += sorted([d for d in present if d not in ordered])
    return ordered


def _bus_order(values: Sequence[int]) -> List[int]:
    present = list(dict.fromkeys([int(v) for v in values if pd.notna(v)]))
    ordered = [b for b in BUS_PRESENTATION_ORDER if b in present]
    ordered += sorted([b for b in present if b not in ordered])
    return ordered


def _scenario_series_order(season_df: pd.DataFrame) -> List[Tuple[int, str]]:
    years = sorted([int(y) for y in season_df["year"].dropna().unique()])
    demands = _demand_order(season_df["demand"].dropna().astype(str).tolist())
    order: List[Tuple[int, str]] = []
    for year in years:
        for demand in demands:
            exists = (
                (season_df["year"] == year) & (season_df["demand"].astype(str) == str(demand))
            ).any()
            if exists:
                order.append((year, str(demand)))
    return order


def _bus_labels(season_df: pd.DataFrame, buses: List[int]) -> List[str]:
    name_map = season_df.drop_duplicates(subset=["bus"]).set_index("bus")["bus_name"].to_dict()
    return ["{} - {}".format(bus, name_map.get(bus, "")) for bus in buses]


def _season_is_rainy(season: str) -> bool:
    s = str(season).strip().casefold()
    return "lluv" in s


def _pick_color(colors: List[str], idx: int) -> str:
    return colors[idx % len(colors)]


def _hex_to_rgb(hex_color: str) -> Tuple[float, float, float]:
    h = hex_color.lstrip("#")
    return tuple(int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))  # type: ignore


def _rgb_to_hex(rgb: Tuple[float, float, float]) -> str:
    r = max(0, min(255, int(round(rgb[0] * 255))))
    g = max(0, min(255, int(round(rgb[1] * 255))))
    b = max(0, min(255, int(round(rgb[2] * 255))))
    return "#{:02x}{:02x}{:02x}".format(r, g, b)


def _adjust_lightness(hex_color: str, factor: float) -> str:
    r, g, b = _hex_to_rgb(hex_color)
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    l = max(0.12, min(0.88, l * factor))
    return _rgb_to_hex(colorsys.hls_to_rgb(h, l, s))


def _deduplicate_scenario_curves(df: pd.DataFrame) -> pd.DataFrame:
    return (
        df.sort_values("qmin", na_position="last")
        .drop_duplicates(subset=list(SCENARIO_MATCH_KEYS), keep="first")
        .copy()
    )


def _build_used_curves_df(
    metric_df: pd.DataFrame,
    df_base_sc: pd.DataFrame,
    df_inj_sc: pd.DataFrame,
    analysis_name: str,
) -> pd.DataFrame:
    if metric_df.empty:
        return pd.DataFrame()

    join_cols = ["year", "demand", "season", "bus", "contingency"]
    trace_cols = [
        "year",
        "demand",
        "season",
        "bus",
        "contingency_inyeccion",
        "contingency_base",
        "base_match",
        "selector_source",
    ]

    base_sc = _deduplicate_scenario_curves(df_base_sc)
    inj_sc = _deduplicate_scenario_curves(df_inj_sc)
    trace_map = metric_df[trace_cols].drop_duplicates()

    inj_map = trace_map.rename(columns={"contingency_inyeccion": "contingency"})
    inj_used = inj_sc.merge(inj_map, on=join_cols, how="inner")
    inj_used.insert(0, "analysis", analysis_name)
    inj_used.insert(1, "curve_source", "renovable")

    base_map = trace_map.rename(columns={"contingency_base": "contingency"})
    base_used = base_sc.merge(base_map, on=join_cols, how="inner")
    base_used.insert(0, "analysis", analysis_name)
    base_used.insert(1, "curve_source", "base")

    used_curves = pd.concat([base_used, inj_used], ignore_index=True)
    if used_curves.empty:
        return used_curves

    preferred_cols = [
        "analysis",
        "curve_source",
        "year",
        "demand",
        "season",
        "bus",
        "bus_name",
        "contingency",
        "contingency_inyeccion",
        "contingency_base",
        "base_match",
        "selector_source",
        "qmin",
        "vmin",
    ]
    remaining_cols = [c for c in used_curves.columns if c not in preferred_cols]
    ordered_cols = [c for c in preferred_cols if c in used_curves.columns] + remaining_cols
    return used_curves[ordered_cols]


def _export_analysis_data_to_excel(
    all_metrics: pd.DataFrame,
    used_curves: pd.DataFrame,
    output_dir: Path,
    created_files: List[Path],
) -> None:
    output_path = output_dir / "00_data_utilizada.xlsx"
    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        all_metrics.to_excel(writer, sheet_name=SHEET_METRICS, index=False)
        used_curves.to_excel(writer, sheet_name=SHEET_USED_CURVES, index=False)
    created_files.append(output_path)
    print("Created:", output_path)


def _make_metric_evolution_plot(
    season_df: pd.DataFrame,
    metric_col: str,
    y_label: str,
    title: str,
    season: str,
) -> go.Figure:
    buses = _bus_order(season_df["bus"].tolist())
    bus_labels = _bus_labels(season_df, buses)
    series_order = _scenario_series_order(season_df)
    fig = go.Figure()

    tones = LLUV_BASE_TONES if _season_is_rainy(season) else SEC_BASE_TONES
    for idx, (year, demand) in enumerate(series_order):
        s_df = season_df[
            (season_df["year"] == year) & (season_df["demand"].astype(str) == str(demand))
        ].copy()
        s_df = s_df.drop_duplicates(subset=["bus"], keep="first").set_index("bus").reindex(buses)
        label = "{} - {}".format(year, demand)
        fig.add_trace(
            go.Bar(
                x=bus_labels,
                y=s_df[metric_col],
                name=label,
                marker=dict(color=_pick_color(tones, idx)),
            )
        )

    fig.add_hline(y=0, line_color="gray", line_width=1)
    fig.update_layout(
        template="plotly_white",
        barmode="group",
        height=720,
        width=1700,
        title=dict(text=title, x=0.5, xanchor="center"),
        xaxis=dict(title="Barras", tickangle=-45, type="category"),
        yaxis=dict(title=y_label),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.03,
            xanchor="center",
            x=0.5,
            traceorder="normal",
            entrywidth=120,
            entrywidthmode="pixels",
            title_text="",
        ),
        margin=dict(l=85, r=30, t=120, b=120),
    )
    return fig


def _make_qmin_evolution_plot(season_df: pd.DataFrame, title: str) -> go.Figure:
    buses = _bus_order(season_df["bus"].tolist())
    bus_labels = _bus_labels(season_df, buses)
    series_order = _scenario_series_order(season_df)
    fig = make_subplots(
        rows=1,
        cols=2,
        subplot_titles=("Caso Base", "Maxima Inyeccion Renovable"),
        shared_yaxes=True,
        horizontal_spacing=0.04,
    )

    bus_colors = [_pick_color(BUS_TONES, i) for i, _ in enumerate(buses)]
    n_series = max(len(series_order), 1)
    years_in_order = list(dict.fromkeys([int(year) for year, _ in series_order]))
    year_pattern_map = {
        year: YEAR_PATTERN_SHAPES[idx % len(YEAR_PATTERN_SHAPES)]
        for idx, year in enumerate(years_in_order)
    }
    year_symbol_map = {
        year: YEAR_LEGEND_SYMBOLS[idx % len(YEAR_LEGEND_SYMBOLS)]
        for idx, year in enumerate(years_in_order)
    }

    for idx, (year, demand) in enumerate(series_order):
        s_df = season_df[
            (season_df["year"] == year) & (season_df["demand"].astype(str) == str(demand))
        ].copy()
        s_df = s_df.drop_duplicates(subset=["bus"], keep="first").set_index("bus").reindex(buses)
        series_label = "{} - {}".format(year, demand)
        centered = idx - (n_series - 1) / 2.0
        factor = 1.0 + (0.16 * centered)
        year_bus_colors = [_adjust_lightness(c, factor) for c in bus_colors]
        year_pattern = year_pattern_map.get(int(year), ".")
        fig.add_trace(
            go.Bar(
                x=bus_labels,
                y=s_df["qmin_base"],
                name=series_label,
                marker=dict(
                    color=year_bus_colors,
                    line=dict(color="rgba(255,255,255,0.65)", width=0.6),
                    pattern=dict(
                        shape=year_pattern,
                        fgcolor="rgba(25,25,25,0.45)",
                        solidity=0.25,
                    ),
                ),
                legendgroup=series_label,
                showlegend=False,
            ),
            row=1,
            col=1,
        )
        fig.add_trace(
            go.Bar(
                x=bus_labels,
                y=s_df["qmin_renovable"],
                name=series_label,
                marker=dict(
                    color=year_bus_colors,
                    line=dict(color="rgba(255,255,255,0.65)", width=0.6),
                    pattern=dict(
                        shape=year_pattern,
                        fgcolor="rgba(25,25,25,0.45)",
                        solidity=0.25,
                    ),
                ),
                legendgroup=series_label,
                showlegend=False,
            ),
            row=1,
            col=2,
        )

    for year in years_in_order:
        fig.add_trace(
            go.Scatter(
                x=[None],
                y=[None],
                mode="markers",
                name="Año {}".format(year),
                marker=dict(
                    symbol=year_symbol_map[year],
                    size=12,
                    color="black",
                    line=dict(color="black", width=1.2),
                ),
                hoverinfo="skip",
                showlegend=True,
            ),
            row=1,
            col=1,
        )

    fig.update_layout(
        template="plotly_white",
        barmode="group",
        height=760,
        width=1800,
        title=dict(text=title, x=0.5, xanchor="center"),
        yaxis=dict(title="Qmin [Mvar]"),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.03,
            xanchor="center",
            x=0.5,
            traceorder="normal",
            entrywidth=70,
            entrywidthmode="pixels",
            title_text="",
        ),
        margin=dict(l=85, r=30, t=120, b=130),
        bargap=0.12,
        bargroupgap=0,
    )
    fig.update_xaxes(title_text="Barras", tickangle=-45, type="category", row=1, col=1)
    fig.update_xaxes(title_text="Barras", tickangle=-45, type="category", row=1, col=2)
    return fig


def _export_metrics_to_charts(
    all_metrics: pd.DataFrame,
    output_dir: Path,
    created_files: List[Path],
) -> None:
    for season in sorted(all_metrics["season"].dropna().unique()):
        season_df = all_metrics[all_metrics["season"] == season].copy()
        if season_df.empty:
            continue

        season_tag = _safe_slug(season)

        fig_cvsi = _make_metric_evolution_plot(
            season_df,
            metric_col="cvsi_pct",
            y_label="CVSI [%]",
            title="Temporada {} | Evolucion CVSI por año y demanda".format(season),
            season=str(season),
        )
        _write_dual(
            fig_cvsi,
            output_dir / "{}_01_cvsi_evolucion".format(season_tag),
            created_files,
        )

        fig_cqsi = _make_metric_evolution_plot(
            season_df,
            metric_col="cqsi_pct",
            y_label="CQSI [%]",
            title="Temporada {} | Evolucion CQSI por año y demanda".format(season),
            season=str(season),
        )
        _write_dual(
            fig_cqsi,
            output_dir / "{}_02_cqsi_evolucion".format(season_tag),
            created_files,
        )

        fig_qmin = _make_qmin_evolution_plot(
            season_df,
            title="Temporada {} | Evolucion Qmin Base vs Renovable".format(season),
        )
        _write_dual(
            fig_qmin,
            output_dir / "{}_03_qmin_base_vs_renovable".format(season_tag),
            created_files,
        )


def generate_margin_comparison(
    base_workbook: Path,
    injection_workbook: Path,
    output_dir: Path,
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
            "Close the workbook in Excel or use an unlocked copy."
        ) from exc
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

    df_base = _normalize_data_types(df_base.rename(columns=_column_mapping(df_base)))
    df_inj = _normalize_data_types(df_inj.rename(columns=_column_mapping(df_inj)))

    scenarios = (
        df_inj[list(SCENARIO_KEYS)]
        .drop_duplicates()
        .sort_values(list(SCENARIO_KEYS))
        .itertuples(index=False)
    )

    analyses = {
        "base_case": "base_case_contingency",
        "worst_contingency": "injection",
    }
    metrics_by_analysis: Dict[str, List[pd.DataFrame]] = {k: [] for k in analyses}
    used_curves_by_analysis: Dict[str, List[pd.DataFrame]] = {k: [] for k in analyses}

    for year, demand, season in scenarios:
        mask_inj = (
            (df_inj["year"] == year) & (df_inj["demand"] == demand) & (df_inj["season"] == season)
        )
        mask_base = (
            (df_base["year"] == year)
            & (df_base["demand"] == demand)
            & (df_base["season"] == season)
        )
        df_inj_sc = df_inj.loc[mask_inj].copy()
        df_base_sc = df_base.loc[mask_base].copy()
        if df_inj_sc.empty or df_base_sc.empty:
            continue

        for analysis_name, selector in analyses.items():
            metric_df = _build_scenario_bus_metrics(
                df_base_sc,
                df_inj_sc,
                year,
                demand,
                season,
                selector_source=selector,
            )
            if not metric_df.empty:
                metrics_by_analysis[analysis_name].append(metric_df)
                used_curves_df = _build_used_curves_df(
                    metric_df,
                    df_base_sc,
                    df_inj_sc,
                    analysis_name,
                )
                if not used_curves_df.empty:
                    used_curves_by_analysis[analysis_name].append(used_curves_df)

    any_generated = False
    for analysis_name, dfs in metrics_by_analysis.items():
        if not dfs:
            continue
        any_generated = True
        analysis_output_dir = output_dir / analysis_name
        analysis_output_dir.mkdir(parents=True, exist_ok=True)

        all_metrics = pd.concat(dfs, ignore_index=True)
        all_metrics = all_metrics.sort_values(["season", "year", "demand", "bus"]).reset_index(
            drop=True
        )
        used_curves = (
            pd.concat(used_curves_by_analysis[analysis_name], ignore_index=True)
            if used_curves_by_analysis[analysis_name]
            else pd.DataFrame()
        )
        if not used_curves.empty:
            used_curves = used_curves.sort_values(
                [
                    "season",
                    "year",
                    "demand",
                    "bus",
                    "curve_source",
                    "contingency",
                ]
            ).reset_index(drop=True)

        _export_analysis_data_to_excel(
            all_metrics=all_metrics,
            used_curves=used_curves,
            output_dir=analysis_output_dir,
            created_files=created_files,
        )
        _export_metrics_to_charts(all_metrics, analysis_output_dir, created_files)

    if not any_generated:
        return created_files

    return created_files


def main() -> None:
    input_dir = Path(
        "C:\\Users\\juano\\OneDrive - PHC SERVICIOS INTEGRADOS\\Escritorio\\Juan Camilo\\00_proyectos\\09_FIIAP\\00_codigos\\max_power_psse\\temp\\01_CP\\01_output_sin_exportar\\03_curvas_indices"
    )
    base_path = input_dir / "Curvas_QV_CasoBase.xlsx"
    inj_path = input_dir / "Curvas_QV_Inyección.xlsx"

    output_dir = input_dir / "05_comparativo_margenes"
    created = generate_margin_comparison(
        base_workbook=base_path,
        injection_workbook=inj_path,
        output_dir=output_dir,
    )
    if not created:
        print("No files were generated (no valid seasons/scenarios found).")


if __name__ == "__main__":
    main()
