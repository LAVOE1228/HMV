# -*- coding: utf-8 -*-
import os
import math
import pandas as pd

from models import *
import plotly.graph_objects as go
from plotly.subplots import make_subplots


def _build_contingency_key(row):
    """Build the contingency key that matches the name format in sheet 'Reactivos'.

    'Reactivos' uses:  {From Nombre}_{To Nombre}({id})
    'Contingencies' stores From Nombre, To Nombre and id in separate columns.
    BASE CASE rows have NaN for From Nombre.
    """
    if pd.isna(row[Line.from_name]):
        return Contingency.case_base
    id_val = row[Line.id_]
    if pd.notna(id_val):
        try:
            f = float(id_val)
            id_val = str(int(f)) if f == int(f) else str(id_val)
        except (ValueError, TypeError):
            id_val = str(id_val)
    else:
        id_val = ""
    return "{}_{}({})".format(row[Line.from_name], row[Line.to_name], id_val)


def _safe_write_image(fig, filepath):
    """Write static image; fallback to HTML when Kaleido/engine fails."""
    try:
        fig.write_image(filepath)
        return filepath
    except Exception:
        html_path = os.path.splitext(filepath)[0] + ".html"
        fig.write_html(html_path)
        return html_path


def ploty_html_curves_qv(excel_results_path):
    # Read the Excel file
    df = pd.read_excel(excel_results_path, sheet_name="Reactivos")

    # Get voltage columns (numeric column names)
    voltage_cols = []
    for col in df.columns:
        try:
            float(col)
            voltage_cols.append(col)
        except:
            pass

    # Get unique combinations of Año, Demanda, Temporada
    unique_combinations = df[
        [ExcelColumns.year, ExcelColumns.demand, ExcelColumns.season]
    ].drop_duplicates()

    # Create output directory
    output_dir = os.path.join(os.path.dirname(excel_results_path), "html_plots")
    os.makedirs(output_dir, exist_ok=True)

    # Process each unique combination
    for _, row in unique_combinations.iterrows():
        year = row[ExcelColumns.year]
        demand = row[ExcelColumns.demand]
        season = row[ExcelColumns.season]

        # Filter data for this combination
        df_filtered = df[
            (df[ExcelColumns.year] == year)
            & (df[ExcelColumns.demand] == demand)
            & (df[ExcelColumns.season] == season)
        ]

        # Get unique buses
        unique_buses = df_filtered[Bus.number].unique()
        N = len(unique_buses)

        # Calculate grid dimensions
        cols = 3
        rows = math.ceil(N / cols)

        # Create subplots
        fig = make_subplots(
            rows=rows,
            cols=cols,
            subplot_titles=[
                "{} - {} - {}".format(
                    bus,
                    df_filtered[df_filtered[Bus.number] == bus].iloc[0][Bus.name],
                    df_filtered[df_filtered[Bus.number] == bus].iloc[0][Bus.zone],
                )
                for bus in unique_buses
            ],
        )

        # Plot each bus
        for idx, bus in enumerate(unique_buses):
            row_num = idx // cols + 1
            col_num = idx % cols + 1

            # Get all data for this bus (different contingencies)
            bus_data = df_filtered[df_filtered["Bus"] == bus]

            # Plot each contingency for this bus
            for _, contingency_row in bus_data.iterrows():
                # Extract V and Q values
                v_values = [float(v) for v in voltage_cols]
                q_values = [contingency_row[v] for v in voltage_cols]
                contingency_name = contingency_row["Contingencia"]

                # Add trace
                fig.add_trace(
                    go.Scatter(
                        x=v_values,
                        y=q_values,
                        mode="lines",
                        showlegend=False,
                        name=contingency_name,
                        hovertemplate="<b>{}</b><br>V: %{{x:.3f}} pu<br>Q: %{{y:.2f}} Mvar<extra></extra>".format(
                            contingency_name
                        ),
                    ),
                    row=row_num,
                    col=col_num,
                )

        # Update layout
        fig.update_xaxes(title_text="V (pu)")
        fig.update_yaxes(title_text="Q (Mvar)")

        fig.update_layout(
            height=400 * rows,
            title_text="Curvas QV - Año: {}, Demanda: {}, Temporada: {}".format(
                year, demand, season
            ),
            showlegend=False,
        )

        # Save HTML file
        filename = "Curvas_QV_{}_{}_{}.html".format(year, demand, season)
        filepath = os.path.join(output_dir, filename)
        fig.write_html(filepath)

        print("Created: {}".format(filepath))


def plotly_svg_worst_curves_qv(excel_results_path, top_n=5):
    # Read the Excel file
    df = pd.read_excel(excel_results_path, sheet_name="Reactivos")

    # Exclude contingencies owned by PA_ETESA or PA_SPT.
    # "Contingencies" names differ from "Reactivos", so build the matching key
    # from the From Nombre, To Nombre and id columns.
    df_contingencies = pd.read_excel(excel_results_path, sheet_name="Contingencies")
    df_contingencies["_cont_key"] = df_contingencies.apply(_build_contingency_key, axis=1)
    valid_owners = {"PA_ETESA", "PA_SPT", ""}
    df_contingencies[Bus.owner] = df_contingencies[Bus.owner].fillna("")
    valid_names = df_contingencies[
        (df_contingencies[Bus.owner].isin(valid_owners)) & (df_contingencies[Line.from_kv] > 200)
    ]["_cont_key"].unique()
    df = df[df[Contingency.name].isin(valid_names)]

    # Get voltage columns (numeric column names)
    voltage_cols = []
    for col in df.columns:
        try:
            float(col)
            voltage_cols.append(col)
        except:
            pass

    # Get unique combinations of Año, Demanda, Temporada
    unique_combinations = df[
        [ExcelColumns.year, ExcelColumns.demand, ExcelColumns.season]
    ].drop_duplicates()

    # Create main output directory
    main_output_dir = os.path.join(os.path.dirname(excel_results_path), "svg_plots_worst")
    os.makedirs(main_output_dir, exist_ok=True)

    # Process each unique combination
    for _, row in unique_combinations.iterrows():
        year = row[ExcelColumns.year]
        demand = row[ExcelColumns.demand]
        season = row[ExcelColumns.season]

        # Create subdirectory for this combination
        subdir_name = "{}_{}_{}".format(year, demand, season)
        output_dir = os.path.join(main_output_dir, subdir_name)
        os.makedirs(output_dir, exist_ok=True)

        # Filter data for this combination
        df_filtered = df[
            (df[ExcelColumns.year] == year)
            & (df[ExcelColumns.demand] == demand)
            & (df[ExcelColumns.season] == season)
        ]

        # Get unique buses
        unique_buses = df_filtered[Bus.number].unique()

        # Plot each bus independently
        for bus in unique_buses:
            # Get top_n worst contingencies (most negative Qmin) for this bus
            bus_data = df_filtered[df_filtered[Bus.number] == bus]
            bus_name = bus_data.iloc[0][Bus.name]
            bus_zone = bus_data.iloc[0][Bus.zone]
            worst_data = bus_data.nsmallest(top_n, "Qmin")

            # Create figure
            fig = go.Figure()

            # Plot each of the worst contingencies
            for _, contingency_row in worst_data.iterrows():
                v_values = [float(v) for v in voltage_cols]
                q_values = [contingency_row[v] for v in voltage_cols]
                contingency_name = contingency_row[Contingency.name]

                fig.add_trace(
                    go.Scatter(
                        x=v_values,
                        y=q_values,
                        mode="lines",
                        showlegend=True,
                        name=contingency_name,
                        hovertemplate="<b>{}</b><br>V: %{{x:.3f}} pu<br>Q: %{{y:.2f}} Mvar<extra></extra>".format(
                            contingency_name
                        ),
                        line=dict(width=1.5),
                    )
                )

            # Update layout for professional engineering style
            fig.update_layout(
                title=dict(
                    text="Curva QV (Peores Contingencias) - Bus {} ({}) - {}".format(
                        bus, bus_name, bus_zone
                    ),
                    font=dict(size=16, family="Arial, sans-serif"),
                    x=0.5,
                    xanchor="center",
                ),
                xaxis=dict(
                    title="Tensión (pu)",
                    title_font=dict(size=14, family="Arial, sans-serif"),
                    gridcolor="lightgray",
                    showgrid=True,
                    zeroline=True,
                    zerolinewidth=1,
                    zerolinecolor="gray",
                ),
                yaxis=dict(
                    title="Potencia Reactiva (Mvar)",
                    title_font=dict(size=14, family="Arial, sans-serif"),
                    gridcolor="lightgray",
                    showgrid=True,
                    zeroline=True,
                    zerolinewidth=1,
                    zerolinecolor="gray",
                ),
                legend=dict(
                    title=dict(text="Contingencia", font=dict(size=12, family="Arial, sans-serif")),
                    font=dict(size=11, family="Arial, sans-serif"),
                    bgcolor="rgba(255,255,255,0.8)",
                    bordercolor="lightgray",
                    borderwidth=1,
                ),
                plot_bgcolor="white",
                paper_bgcolor="white",
                width=900,
                height=600,
                margin=dict(l=80, r=40, t=80, b=60),
                showlegend=True,
            )

            # Save SVG file
            filename = "{}_{}.svg".format(bus, bus_name)
            filepath = os.path.join(output_dir, filename)
            exported_path = _safe_write_image(fig, filepath)

            print("Created: {}".format(exported_path))


def plotly_svg_curves_qv(excel_results_path):
    # Read the Excel file
    df = pd.read_excel(excel_results_path, sheet_name="Reactivos")

    # Get voltage columns (numeric column names)
    voltage_cols = []
    for col in df.columns:
        try:
            float(col)
            voltage_cols.append(col)
        except:
            pass

    # Get unique combinations of Año, Demanda, Temporada
    unique_combinations = df[
        [ExcelColumns.year, ExcelColumns.demand, ExcelColumns.season]
    ].drop_duplicates()

    # Create main output directory
    main_output_dir = os.path.join(os.path.dirname(excel_results_path), "svg_plots")
    os.makedirs(main_output_dir, exist_ok=True)

    # Process each unique combination
    for _, row in unique_combinations.iterrows():
        year = row[ExcelColumns.year]
        demand = row[ExcelColumns.demand]
        season = row[ExcelColumns.season]

        # Create subdirectory for this combination
        subdir_name = "{}_{}_{}".format(year, demand, season)
        output_dir = os.path.join(main_output_dir, subdir_name)
        os.makedirs(output_dir, exist_ok=True)

        # Filter data for this combination
        df_filtered = df[
            (df[ExcelColumns.year] == year)
            & (df[ExcelColumns.demand] == demand)
            & (df[ExcelColumns.season] == season)
        ]

        # Get unique buses
        unique_buses = df_filtered[Bus.number].unique()

        # Plot each bus independently
        for bus in unique_buses:
            # Get all data for this bus (different contingencies)
            bus_data = df_filtered[df_filtered[Bus.number] == bus]
            bus_name = bus_data.iloc[0][Bus.name]
            bus_zone = bus_data.iloc[0][Bus.zone]

            # Create figure
            fig = go.Figure()

            # Plot each contingency for this bus
            for _, contingency_row in bus_data.iterrows():
                # Extract V and Q values
                v_values = [float(v) for v in voltage_cols]
                q_values = [contingency_row[v] for v in voltage_cols]
                contingency_name = contingency_row["Contingencia"]

                # Add trace
                fig.add_trace(
                    go.Scatter(
                        x=v_values,
                        y=q_values,
                        mode="lines",
                        showlegend=False,
                        name=contingency_name,
                        hovertemplate="<b>{}</b><br>V: %{{x:.3f}} pu<br>Q: %{{y:.2f}} Mvar<extra></extra>".format(
                            contingency_name
                        ),
                        line=dict(width=1.5),
                    )
                )

            # Update layout for professional engineering style
            fig.update_layout(
                title=dict(
                    text="Curva QV - Bus {} ({}) - {}".format(bus, bus_name, bus_zone),
                    font=dict(size=16, family="Arial, sans-serif"),
                    x=0.5,
                    xanchor="center",
                ),
                xaxis=dict(
                    title="Tensión (pu)",
                    title_font=dict(size=14, family="Arial, sans-serif"),
                    gridcolor="lightgray",
                    showgrid=True,
                    zeroline=True,
                    zerolinewidth=1,
                    zerolinecolor="gray",
                ),
                yaxis=dict(
                    title="Potencia Reactiva (Mvar)",
                    title_font=dict(size=14, family="Arial, sans-serif"),
                    gridcolor="lightgray",
                    showgrid=True,
                    zeroline=True,
                    zerolinewidth=1,
                    zerolinecolor="gray",
                ),
                plot_bgcolor="white",
                paper_bgcolor="white",
                width=800,
                height=600,
                margin=dict(l=80, r=40, t=80, b=60),
                showlegend=False,
            )

            # Save SVG file
            filename = "{}_{}.svg".format(bus, bus_name)
            filepath = os.path.join(output_dir, filename)
            exported_path = _safe_write_image(fig, filepath)

            print("Created: {}".format(exported_path))
