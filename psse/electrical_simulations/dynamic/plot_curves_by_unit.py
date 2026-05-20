# coding=utf-8
import os
import re
from collections import defaultdict
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from models import MetadataFileName


# LÃ­neas que componen la transferencia Panamá - Costa Rica.
# FÃ³rmula: DOM230-FRONTDOM - FRONTPRO-PRO2-230 + CHA230-FRONTCHA
_PANAMA_CR_PATTERNS = {
    "dom_frontdom": ("DOM230-FRONTDOM", +1),
    "frontpro_pro2": ("FRONTPRO-PRO2-230", -1),
    "cha_frontcha": ("CHA230-FRONTCHA", +1),
}

# Patrones para identificar columnas de generacion y demanda agregada (G###_ y P###_).
_GEN_COL_PATTERN = re.compile(r"^G\d{3}_")
_LOAD_COL_PATTERN = re.compile(r"^P\d{3}_")

MAX_TRACES_PER_FIGURE = 5

# "_PANAMA_CR_" y "_GEN_DEMAND_" son marcadores de posicion para graficas especiales.
_UNIT_ORDER = [
    "F[HZ]",
    "V[P.U.]",
    "_PANAMA_CR_",
    "_GEN_DEMAND_",
    "Q[MVAR]",
    "P[MW]",
    "PELEC[PU]",
    "QELEC[PU]",
    "ANGLE[DEG]",
    "PLOAD[PU]",
]

# Color de fondo y borde por tipo de variable: (background, border).
_UNIT_COLORS = {
    "F[HZ]": ("#eaf4fb", "#2980b9"),  # azul        - Frecuencia
    "V[P.U.]": ("#eafaf1", "#27ae60"),  # verde       - Voltaje
    "_PANAMA_CR_": ("#fdf2f2", "#e63946"),  # rojo        - Transferencia
    "_GEN_DEMAND_": ("#f0fdf4", "#16a34a"),  # verde oscuro - Balance Gen/Demanda
    "Q[MVAR]": ("#f9ebea", "#6621fb"),  # rojo oscuro - Potencia MVAR
    "P[MW]": ("#fef9e7", "#e67e22"),  # naranja     - Potencia MW
    "PELEC[PU]": ("#f5eef8", "#8e44ad"),  # purpura     - Potencia electrica
    "QELEC[PU]": ("#f0f0f0", "#cccccc"),  # gris        - Potencia electrica
    "ANGLE[DEG]": ("#e8f8f8", "#17a589"),  # teal        - Angulo del rotor
    "PLOAD[PU]": ("#f0f0f0", "#cccccc"),  # gris        - Potencia carga p.u.
}
_DEFAULT_CONTAINER_COLORS = ("#fafafa", "#667eea")


class PlotCurvesByUnit:
    """
    Genera grÃ¡ficas agrupadas por unidades de medida para anÃ¡lisis dinÃ¡mico.
    Para cada contingencia (hoja Excel) crea una grÃ¡fica por unidad, con un
    mÃ¡ximo de MAX_TRACES_PER_FIGURE trazas por grÃ¡fica. AdemÃ¡s genera una
    grÃ¡fica especial de Transferencia Panamá - Costa Rica.
    """

    def __init__(self, project_name=""):
        # type: (str) -> None
        self.project_name = project_name

    # ------------------------------------------------------------------
    # API publica
    # ------------------------------------------------------------------

    def export_interactive_report(self, excel_path_results, db_name):
        # type: (str, str) -> None
        """Exporta un reporte HTML interactivo con grÃ¡ficas agrupadas por unidad."""
        if not os.path.exists(excel_path_results):
            print(f"El archivo {excel_path_results} no existe")
            return

        output_path = excel_path_results.replace(".xlsx", "_by_unit.html")
        scenario_name = self._get_scenario_name(db_name)
        sheet_names = pd.ExcelFile(excel_path_results).sheet_names
        first_plot = True

        with open(output_path, "w", encoding="utf-8") as f:
            f.write(self._build_html_header(db_name, self._build_navigation(sheet_names)))

            for sheet_idx, sheet in enumerate(sheet_names):
                print(f"Procesando contingencia: {sheet}")

                df = pd.read_excel(excel_path_results, sheet_name=sheet)
                time = df["Time(s)"].values
                panama_cr_cols = self._identify_panama_cr_columns(df)
                gen_demand_cols = self._identify_gen_demand_columns(df)
                exclude_cols = {col for col in panama_cr_cols.values() if col}
                exclude_cols |= set(gen_demand_cols["gen_cols"]) | set(gen_demand_cols["load_cols"])
                columns_by_unit = self._group_columns_by_unit(df, exclude_cols)

                f.write(f'<div class="contingency-section" id="contingency_{sheet_idx}">\n')
                f.write(f'<h2 class="contingency-title">{sheet}</h2>\n')

                for item_type, item_value in self._build_render_sequence(
                    columns_by_unit, panama_cr_cols, gen_demand_cols
                ):
                    if item_value != None and item_value[0] == "":  # No tiene unidades
                        continue

                    if item_type == "panama_cr":
                        fig = self._create_panama_cr_figure(
                            time, df, panama_cr_cols, sheet, db_name
                        )
                        if fig is None:
                            continue
                        dl_name = self._build_download_filename(
                            scenario_name, sheet, "Transferencia_Panama_CR"
                        )
                        div_id = f"plot_{sheet_idx}_panama_cr"
                        color_key = "_PANAMA_CR_"
                    elif item_type == "gen_demand":
                        fig = self._create_gen_demand_figure(
                            time, df, gen_demand_cols, sheet, db_name
                        )
                        if fig is None:
                            continue
                        dl_name = self._build_download_filename(
                            scenario_name, sheet, "Balance_Gen_Demanda"
                        )
                        div_id = f"plot_{sheet_idx}_gen_demand"
                        color_key = "_GEN_DEMAND_"
                    else:
                        unit, sub_idx, column_group = item_value
                        is_split = len(columns_by_unit[unit]) > MAX_TRACES_PER_FIGURE
                        fig = self._create_figure_for_unit(
                            time, df, column_group, unit, sheet, db_name
                        )
                        dl_name = self._build_download_filename(
                            scenario_name, sheet, unit + (f"_p{sub_idx + 1}" if is_split else "")
                        )
                        div_id = f"plot_{sheet_idx}_{unit}_{sub_idx}"
                        color_key = unit

                    bg, border = _UNIT_COLORS.get(color_key, _DEFAULT_CONTAINER_COLORS)
                    plot_html = self._figure_to_html(fig, first_plot, div_id, dl_name)
                    f.write(
                        f'<div class="plot-container"'
                        f' style="background-color:{bg}; border-left-color:{border};">'
                        f"\n{plot_html}\n</div>\n"
                    )
                    first_plot = False

                f.write("</div>\n")

            f.write(self._build_html_footer())

        print(f"Reporte generado: {output_path}")

    # ------------------------------------------------------------------
    # Secuencia de renderizado
    # ------------------------------------------------------------------

    def _build_render_sequence(self, columns_by_unit, panama_cr_cols, gen_demand_cols):
        # type: (Dict[str, List[Any]], Dict[str, Optional[str]], Dict[str, List[Any]]) -> List[Tuple[str, Any]]
        """
        Devuelve la lista ordenada de items a renderizar segun _UNIT_ORDER.
        Cada item es una tupla (tipo, valor):
          - ("panama_cr", None)
          - ("gen_demand", None)
          - ("unit", (nombre_unidad, sub_indice, grupo_de_columnas))
        Las unidades fuera del orden definido se agregan al final.
        """
        sequence = []
        rendered_units = set()

        for order_key in _UNIT_ORDER:
            if order_key == "_PANAMA_CR_":
                if panama_cr_cols:
                    sequence.append(("panama_cr", None))
            elif order_key == "_GEN_DEMAND_":
                has_gens = bool(gen_demand_cols.get("gen_cols"))
                has_loads = bool(gen_demand_cols.get("load_cols"))
                if has_gens or has_loads:
                    sequence.append(("gen_demand", None))
            elif order_key in columns_by_unit:
                for sub_idx, group in enumerate(self._split_columns(columns_by_unit[order_key])):
                    sequence.append(("unit", (order_key, sub_idx, group)))
                rendered_units.add(order_key)

        for unit in sorted(columns_by_unit.keys()):
            if unit not in rendered_units:
                for sub_idx, group in enumerate(self._split_columns(columns_by_unit[unit])):
                    sequence.append(("unit", (unit, sub_idx, group)))

        return sequence

    # ------------------------------------------------------------------
    # CreaciÃ³n de figuras
    # ------------------------------------------------------------------

    def _create_figure_for_unit(self, time, df, columns, unit, sheet, db_name):
        # type: (Any, pd.DataFrame, Sequence[Any], str, Any, str) -> go.Figure
        """Crea una figura con las señales de una unidad (máx. MAX_TRACES_PER_FIGURE trazas)."""
        fig = go.Figure()
        is_frequency = str(unit).strip().upper() == "F[HZ]"
        for column in columns:
            y_values = df[column].values
            if is_frequency:
                # Convertir frecuencia en p.u. (desvio) a Hz reales: 60 * (1 + A)
                y_values = 60.0 * (1.0 + np.array(y_values, dtype=float))
            fig.add_trace(
                go.Scatter(
                    x=time,
                    y=y_values,
                    mode="lines",
                    name=str(column).replace(f"_{unit}", ""),
                    hovertemplate="<b>%{fullData.name}</b><br>Tiempo: %{x:.3f} s<br>Valor: %{y:.4f}<extra></extra>",
                )
            )
        self._apply_layout(fig, self._build_figure_title(db_name, sheet), unit)
        return fig

    def _create_panama_cr_figure(self, time, df, panama_cr_cols, sheet, db_name):
        # type: (Any, pd.DataFrame, Dict[str, Optional[str]], Any, str) -> Optional[go.Figure]
        """Crea la grÃ¡fica de Transferencia Panamá - Costa Rica (DOM - PRO + CHA)."""
        transfer = np.zeros(len(time))
        has_data = False
        for key, (_, sign) in _PANAMA_CR_PATTERNS.items():
            col = panama_cr_cols.get(key)
            if col:
                transfer += sign * np.array(df[col].values, dtype=float)
                has_data = True
        if not has_data:
            return None

        fig = go.Figure()
        fig.add_trace(
            go.Scatter(
                x=time,
                y=transfer,
                mode="lines",
                name="Transferencia Panamá - Costa Rica",
                line=dict(color="#e63946", width=2),
                hovertemplate="<b>Transferencia Panamá - CR</b><br>Tiempo: %{x:.3f} s<br>Potencia: %{y:.2f} MW<extra></extra>",
            )
        )
        self._apply_layout(fig, self._build_figure_title(db_name, sheet), "P [MW]")
        return fig

    def _build_figure_title(self, db_name, sheet):
        # type: (str, Any) -> str
        """Construye el HTML del tÃ­tulo de dos lÃ­neas: escenario + contingencia."""
        meta = MetadataFileName(db_name)
        year = meta.year.upper() if meta.year else "DESCONOCIDO"
        demand = meta.demand.upper() if meta.demand else ""
        season = meta.season.upper() if meta.season else ""
        return (
            f"<b>{year} {demand} {season}</b><br>"
            f"<span style='font-size:16px'>Contingencia: {sheet}</span>"
        )

    def _apply_layout(self, fig, title, yaxis_title):
        # type: (go.Figure, str, str) -> None
        """Aplica el layout estÃ¡ndar a cualquier figura del reporte."""
        fig.update_layout(
            title=dict(
                text=title,
                x=0.5,
                xanchor="center",
                y=0.93,
                yanchor="top",
                font=dict(size=20),
                pad=dict(t=0, b=0),
            ),
            xaxis_title="Tiempo (s)",
            yaxis_title=yaxis_title,
            template="plotly_white",
            hovermode="x unified",
            height=600,
            width=1400,
            margin=dict(t=95, r=80, l=80, b=60),
            showlegend=True,
            legend=dict(
                orientation="v",
                yanchor="top",
                y=0.99,
                xanchor="left",
                x=1.02,
                bgcolor="rgba(0,0,0,0)",
                borderwidth=0,
            ),
        )

    # ------------------------------------------------------------------
    # agrupación y participación de columnas
    # ------------------------------------------------------------------

    def _identify_panama_cr_columns(self, df):
        # type: (pd.DataFrame) -> Dict[str, Optional[str]]
        """
        Encuentra las columnas de las tres lÃ­neas de transferencia Panamá-CR.
        Retorna un dict {key: nombre_columna} solo si hay al menos una coincidencia.
        """
        result = {}  # type: Dict[str, Optional[str]]
        for key in _PANAMA_CR_PATTERNS:
            result[key] = None
        for col in df.columns:
            if col == "Time(s)":
                continue
            col_upper = col.upper()
            for key, (pattern, _) in _PANAMA_CR_PATTERNS.items():
                if pattern.upper() in col_upper:
                    result[key] = col
                    break
        return result if any(v is not None for v in result.values()) else {}

    def _identify_gen_demand_columns(self, df):
        # type: (pd.DataFrame) -> Dict[str, List[Any]]
        """Encuentra las columnas G###_..._PELEC[PU] (generacion) y P###_..._PLOAD[PU] (demanda)."""
        gen_cols = [c for c in df.columns if _GEN_COL_PATTERN.match(c)]
        load_cols = [c for c in df.columns if _LOAD_COL_PATTERN.match(c)]
        return {"gen_cols": gen_cols, "load_cols": load_cols}

    def _create_gen_demand_figure(self, time, df, gen_demand_cols, sheet, db_name):
        # type: (Any, pd.DataFrame, Dict[str, List[Any]], Any, str) -> Optional[go.Figure]
        """Crea la grafica de balance Generacion/Demanda del sistema (en p.u.).

        Suma todas las columnas G###_..._PELEC[PU] para obtener la generacion total,
        suma todas las columnas P###_..._PLOAD[PU] para obtener la demanda total,
        y calcula la diferencia Generacion - Demanda. Las tres senales se muestran
        en la misma figura. Los datos de esta grafica no se usan en ninguna otra.
        """
        gen_cols = gen_demand_cols.get("gen_cols", [])
        load_cols = gen_demand_cols.get("load_cols", [])
        if not gen_cols and not load_cols:
            return None

        gen_total = np.zeros(len(time))
        for col in gen_cols:
            gen_total += np.array(df[col].values, dtype=float)

        load_total = np.zeros(len(time))
        for col in load_cols:
            load_total += np.array(df[col].values, dtype=float)

        diff = gen_total - load_total

        fig = go.Figure()
        if gen_cols:
            fig.add_trace(
                go.Scatter(
                    x=time,
                    y=gen_total,
                    mode="lines",
                    name="Generacion Total",
                    line=dict(color="#16a34a", width=2),
                    hovertemplate="<b>Generacion Total</b><br>Tiempo: %{x:.3f} s<br>Valor: %{y:.4f} p.u.<extra></extra>",
                )
            )
        if load_cols:
            fig.add_trace(
                go.Scatter(
                    x=time,
                    y=load_total,
                    mode="lines",
                    name="Demanda Total",
                    line=dict(color="#e67e22", width=2),
                    hovertemplate="<b>Demanda Total</b><br>Tiempo: %{x:.3f} s<br>Valor: %{y:.4f} p.u.<extra></extra>",
                )
            )
        if gen_cols and load_cols:
            fig.add_trace(
                go.Scatter(
                    x=time,
                    y=diff,
                    mode="lines",
                    name="Generacion - Demanda",
                    line=dict(color="#2980b9", width=2, dash="dash"),
                    hovertemplate="<b>Gen - Demanda</b><br>Tiempo: %{x:.3f} s<br>Valor: %{y:.4f} p.u.<extra></extra>",
                )
            )
        self._apply_layout(fig, self._build_figure_title(db_name, sheet), "Potencia [p.u.]")
        return fig

    def _group_columns_by_unit(self, df, exclude_cols=None):
        # type: (pd.DataFrame, Optional[set]) -> Dict[str, List[Any]]
        """Agrupa las columnas del DataFrame por su unidad (sufijo tras el Ãºltimo '_')."""
        if exclude_cols is None:
            exclude_cols = set()
        columns_by_unit = defaultdict(list)
        for col in df.columns:
            if col == "Time(s)" or col in exclude_cols:
                continue
            unit = col.rsplit("_", 1)[1] if "_" in col else "Sin unidad"
            columns_by_unit[unit].append(col)
        return dict(columns_by_unit)

    def _split_columns(self, columns):
        # type: (List[Any]) -> List[List[Any]]
        """Divide una lista en sub-listas de mÃ¡x. MAX_TRACES_PER_FIGURE elementos."""
        return [
            columns[i : i + MAX_TRACES_PER_FIGURE]
            for i in range(0, len(columns), MAX_TRACES_PER_FIGURE)
        ]

    # ------------------------------------------------------------------
    # Helpers HTML
    # ------------------------------------------------------------------

    def _figure_to_html(self, fig, first_plot, div_id, dl_name):
        # type: (go.Figure, bool, str, str) -> str
        """Serializa una figura Plotly a HTML, cargando el CDN solo en la primera."""
        return fig.to_html(
            include_plotlyjs="cdn" if first_plot else False,
            div_id=div_id,
            config={"toImageButtonOptions": {"format": "svg", "filename": dl_name}},
        )

    def _get_scenario_name(self, db_name):
        # type: (str) -> str
        """Nombre del escenario sanitizado para usar en nombres de archivo."""
        meta = MetadataFileName(db_name)
        scenario = meta.file_name if meta.file_name else os.path.basename(db_name)
        return self._sanitize_filename_component(scenario)

    def _build_download_filename(self, scenario, sheet, unit):
        # type: (str, Any, str) -> str
        """Nombre de archivo para el botÃ³n de descarga SVG de cada grÃ¡fica."""
        parts = [
            self._sanitize_filename_component(scenario),
            self._sanitize_filename_component(str(sheet)),
            self._sanitize_filename_component(unit),
        ]
        return "_".join(p for p in parts if p) or "grafica"

    def _sanitize_filename_component(self, text):
        # type: (str) -> str
        """Elimina caracteres no seguros de un componente de nombre de archivo."""
        cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", str(text).strip())
        cleaned = re.sub(r"_+", "_", cleaned).strip("_.-")
        return cleaned or "sin_nombre"

    def _build_navigation(self, sheet_names):
        # type: (Sequence[Any]) -> str
        """Genera los enlaces de la barra de navegaciÃ³n HTML."""
        return " ".join(
            f'<a href="#contingency_{i}" class="nav-link">{sheet}</a>'
            for i, sheet in enumerate(sheet_names)
        )

    def _build_html_header(self, db_name, nav_html):
        # type: (str, str) -> str
        """Encabezado HTML con estilos CSS y barra de navegaciÃ³n."""
        return f"""<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Análisis Dinámico - {db_name}</title>
    <script src="https://cdn.plot.ly/plotly-latest.min.js"></script>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}

        body {{
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background-color: #f5f5f5;
            color: #333;
        }}

        .header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px 20px;
            text-align: center;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }}

        .header h1 {{
            font-size: 28px;
            margin-bottom: 10px;
        }}

        .header p {{
            font-size: 14px;
            opacity: 0.9;
        }}

        .navigation {{
            background-color: white;
            padding: 20px;
            margin: 20px;
            border-radius: 8px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
            display: flex;
            flex-wrap: wrap;
            gap: 10px;
            position: sticky;
            top: 0;
            z-index: 100;
        }}

        .nav-link {{
            padding: 8px 16px;
            background-color: #667eea;
            color: white;
            text-decoration: none;
            border-radius: 4px;
            transition: all 0.3s ease;
            font-size: 13px;
            font-weight: 500;
        }}

        .nav-link:hover {{
            background-color: #764ba2;
            transform: translateY(-2px);
        }}

        .content {{
            padding: 20px;
            max-width: 100%;
            margin: 0 auto;
        }}

        .contingency-section {{
            background-color: white;
            margin-bottom: 40px;
            padding: 30px;
            border-radius: 8px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        }}

        .contingency-title {{
            font-size: 22px;
            font-weight: bold;
            color: #667eea;
            margin-bottom: 30px;
            padding-bottom: 15px;
            border-bottom: 2px solid #667eea;
            text-align: center;
        }}

        .plot-container {{
            margin: 40px auto;
            padding: 15px;
            background-color: #fafafa;
            border-left: 4px solid #667eea;
            border-radius: 4px;
            display: flex;
            justify-content: center;
            width: fit-content;
        }}

        .footer {{
            background-color: #333;
            color: white;
            padding: 20px;
            text-align: center;
            margin-top: 40px;
            font-size: 12px;
        }}

        .footer p {{
            margin: 5px 0;
        }}
    </style>
</head>
<body>
    <div class="header">
        <h1>Análisis de Estabilidad Dinámica</h1>
        <p>Base de Datos: {db_name}</p>
    </div>

    <div class="navigation">
        {nav_html}
    </div>

    <div class="content">
"""

    def _build_html_footer(self):
        # type: () -> str
        """Pie de pÃ¡gina HTML."""
        return """
    </div>

    <div class="footer">
        <p>Reporte generado automáticamente por PlotCurvesByUnit</p>
        <p>© 2026 FIIAP - Sistema de Análisis de Redes Eléctricas</p>
    </div>
</body>
</html>
"""
