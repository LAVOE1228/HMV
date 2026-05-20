# *-* coding: utf-8 -*-
import os
import pandas as pd

from models import *
from psse.api import Psse
from config import settings
from psse.electrical_simulations.curves_QV import CurveQvAnalysis
from utils import get_type_file_recursive, filter_by_match, create_folder, ExcelFormatter

from .plot_curves_qv import *
from .additional_curves_qv import QvResultsAnalyzer


def get_curves_qv(nodes, subsystem_filter, years=None, demands=None):
    # Bases de datos a ejecutar
    all_db_files = get_type_file_recursive(settings.DB_DIRECTORY, ["sav"])
    db_files = filter_by_match(all_db_files, years, demands)
    db_files = sorted(db_files)

    # Eliminar de subsystem filter la clave para costa rica
    if "CR" in subsystem_filter:
        subsystem_filter.pop("CR")

    dyr_file_path = settings.DYR_FILE_PATH

    # Incializar PSSE
    psse = Psse(is_open_psse=True)

    # Correr Curvas QV
    all_reactives = pd.DataFrame()
    all_contingencies = pd.DataFrame()

    for db in db_files:
        # Guardar copia de la base de datos carpeta
        psse.files_manager.load(db)

        db_name = os.path.basename(db).replace(".sav", "")
        output_dir = os.path.join(settings.CURVES_QV_DIRECTORY, db_name)
        create_folder(output_dir)
        output_path = os.path.join(output_dir, db_name + ".sav")

        psse.files_manager.save(output_path)

        curves_qv = CurveQvAnalysis(psse, subsystem_filter, dyr_file_path)
        curves_qv.curves_results(output_path, nodes, reCreate=False)

        # concatenar todos los resultados
        analyzer = QvResultsAnalyzer(psse, db, curves_qv.xlsx_processed_file_path, dyr_file_path)
        analyzer.run_not_converged_contingencies_qv()

        metadata = MetadataFileName(db_name)
        reactives = metadata.add_excel_metadata(analyzer.reactives)
        all_reactives = pd.concat([all_reactives, reactives], ignore_index=True)

        contingencies = metadata.add_excel_metadata(analyzer.contingencies)
        all_contingencies = pd.concat([all_contingencies, contingencies], ignore_index=True)

    # Agregar reserva mínima QV a los resultados
    all_reactives = add_qv_min_reserve(all_reactives)

    path_results = os.path.join(settings.CURVES_QV_DIRECTORY, "Curvas_QV.xlsx")
    ep = ExcelFormatter(path_results)
    ep.add_sheet(
        all_reactives,
        "Reactivos",
        number_cols=[ExcelColumns.year],
        float_cols=list(all_reactives.columns)[10:] + ["Qmin", "Q 0.9", "Vmin"],
    )
    ep.add_sheet(
        all_contingencies,
        "Contingencies",
        number_cols=[ExcelColumns.year],
    )
    ep.save()

    ploty_html_curves_qv(path_results)
    # plotly_svg_curves_qv(path_results)
    # plotly_svg_worst_curves_qv(path_results, top_n=10)

    return


def add_qv_min_reserve(df):
    # Eliminar las contingencias de 500 kV
    df = df[df[Contingency.name] != "REACTOR1_REACTOR2(1)"]
    df = df[df[Contingency.name] != "REACTOR3_REACTOR4(1)"]
    df = df[~df[Contingency.name].str.contains("99\(1\)")]  # type: ignore

    # Asegurar que las columnas Q sean numéricas (evita min/idxmin erróneos)
    time_cols = list(df.columns)[10:]
    df = df.copy()
    df[time_cols] = df[time_cols].apply(pd.to_numeric, errors="coerce")
    df = df.reindex(columns=list(df.columns[:10]) + sorted(time_cols))

    # Determinar Qmin y Vmin para cada fila
    df.insert(10, "Qmin", df[time_cols].min(axis=1, skipna=True))
    df.insert(11, "Vmin", df[time_cols].idxmin(axis=1, skipna=True))
    df.insert(12, "Q 0.9", df[0.9])

    # Si Q 0.9 es NaN, reemplazar por el primer valor no nulo hacia la derecha
    df["Q 0.9"] = df["Q 0.9"].where(
        df["Q 0.9"].notna(),
        df[time_cols].bfill(axis=1).iloc[:, 0],
    )

    return df
