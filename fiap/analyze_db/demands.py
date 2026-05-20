# -*- coding: utf-8 -*-
import os
import pandas as pd
from psse.api import Psse, Circuit
from models import *

from config import settings
from models import MetadataFileName, Countries, Load, ExcelColumns
from utils import get_type_file_recursive, filter_by_match, create_folder, ExcelFormatter


def demand_for_each_db(years=None, demands=None):
    # Bases de datos a ejecutar
    all_db_files = get_type_file_recursive(settings.DB_DIRECTORY, ["sav"])
    db_files = filter_by_match(all_db_files, years, demands)

    # # Incializar PSSE
    psse = Psse(is_open_psse=True)
    circuit = Circuit(psse)

    load_df_complete = pd.DataFrame()

    # Correr contingencias
    for db in db_files:
        # Guardar copia de la base de datos carpeta
        psse.files_manager.load(db)
        metadata_db = MetadataFileName(db)
        circuit.load_json_data()
        load_df = metadata_db.add_excel_metadata(circuit.loads)
        load_df_complete = pd.concat([load_df_complete, load_df], ignore_index=True)

    load_df_complete = load_df_complete[
        (load_df_complete[Load.area] == Countries.PA) & (load_df_complete[Load.status] == 1)
    ]
    load_by_season = pivot_by_season(load_df_complete)
    load_by_zone = pivot_by_zone(load_df_complete)

    # Exportar resultados
    create_folder(settings.DB_INFO_DIRECTORY)
    output_path = os.path.join(settings.DB_INFO_DIRECTORY, "demand_for_each_db.xlsx")
    ef = ExcelFormatter(output_path)
    ef.add_sheet(
        df=load_df_complete,
        sheet_name="Demanda",
        number_cols=[ExcelColumns.year],
        float_cols=[Load.p_load, Load.q_load],
    )
    ef.add_sheet(
        df=load_by_season,
        sheet_name="Season",
        number_cols=[ExcelColumns.year],
        float_cols=[Load.p_load, Load.q_load],
    )
    ef.add_sheet(
        df=load_by_zone,
        sheet_name="Zone",
        number_cols=[ExcelColumns.year],
        float_cols=[Load.p_load, Load.q_load],
    )
    ef.save()

    return


def pivot_by_season(df):
    df = (
        df.groupby([ExcelColumns.year, ExcelColumns.demand, ExcelColumns.season])
        .sum(numeric_only=True)
        .reset_index()
    )

    pivot_df = df.pivot_table(
        index=[ExcelColumns.year, ExcelColumns.season],  # Filas: Año, Temporada
        columns=ExcelColumns.demand,  # Columnas: Max, MedAm, ...
        values=[Load.p_load, Load.q_load],  # Subcolumnas: Pload, Qload
        aggfunc="sum",
    )

    pivot_df = pivot_df.sort_index(axis=1, level=0)

    pivot_df.columns = ["{}_{}".format(var, dem) for var, dem in pivot_df.columns]
    pivot_df = pivot_df.reset_index()

    return pivot_df


def pivot_by_zone(df):
    df = (
        df.groupby([ExcelColumns.year, ExcelColumns.demand, ExcelColumns.season, Bus.zone])
        .sum(numeric_only=True)
        .reset_index()
    )

    pivot_df = df.pivot_table(
        index=[ExcelColumns.year, ExcelColumns.season, Bus.zone],  # Filas: Año, Temporada, Zona
        columns=ExcelColumns.demand,  # Columnas: Max, MedAm, ...
        values=[Load.p_load, Load.q_load],  # Subcolumnas: Pload, Qload
        aggfunc="sum",
    )

    pivot_df = pivot_df.sort_index(axis=1, level=0)

    pivot_df.columns = ["{}_{}".format(var, dem) for var, dem in pivot_df.columns]
    pivot_df = pivot_df.reset_index()

    return pivot_df
