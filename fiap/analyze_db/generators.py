# -*- coding: utf-8 -*-
import os
import warnings
import pandas as pd
from psse.api import Psse, Circuit
from models import *

from config import settings
from models import MetadataFileName, Countries, Gen, ExcelColumns
from utils import get_type_file_recursive, filter_by_match, create_folder, ExcelFormatter

# Compatibilidad Python 2.7 / 3.x
try:
    unicode
except NameError:
    # Python 3
    unicode = str

# Suprimir warning de Unicode en pandas para Python 2.7
warnings.filterwarnings("ignore", category=UnicodeWarning)


def generator_for_each_db(years=None, demands=None):
    # Bases de datos a ejecutar
    all_db_files = get_type_file_recursive(settings.DB_DIRECTORY, ["sav"])
    db_files = filter_by_match(all_db_files, years, demands)

    # # Incializar PSSE
    psse = Psse(is_open_psse=True)
    circuit = Circuit(psse)

    create_folder(settings.DB_INFO_DIRECTORY)

    gens_df_complete = pd.DataFrame()
    gens_df_active_complete = pd.DataFrame()

    # Correr contingencias
    for db in db_files:
        # Guardar copia de la base de datos carpeta
        psse.files_manager.load(db)
        metadata_db = MetadataFileName(db)
        circuit.load_json_data()
        gen_df = metadata_db.add_excel_metadata(circuit.generators)

        gen_df, gen_df_active = clean_gen_data(gen_df)
        gens_df_complete = pd.concat([gens_df_complete, gen_df], ignore_index=True)
        gens_df_active_complete = pd.concat(
            [gens_df_active_complete, gen_df_active], ignore_index=True
        )

    gens_by_season_pmax = pivot_by_season_pmax(gens_df_complete)
    gens_by_zone_pmax = pivot_by_zone_pmax(gens_df_complete)
    gens_by_season_pgen = pivot_by_season_pgen(gens_df_active_complete)
    gens_by_zone_pgen = pivot_by_zone_pgen(gens_df_active_complete)

    output_path = os.path.join(settings.DB_INFO_DIRECTORY, "gens_for_each_db.xlsx")
    ef = ExcelFormatter(output_path)
    ef.add_sheet(
        df=gens_df_complete,
        sheet_name="Generadores DB",
        float_cols=[Gen.p_gen, Gen.p_max, Gen.p_min, Gen.q_gen, Gen.q_max, Gen.q_min, Gen.v_spu],
        number_cols=[ExcelColumns.year],
        index=False,
    )
    ef.add_sheet(
        df=gens_by_season_pmax,
        sheet_name="Generadores Pmax",
        number_cols=[ExcelColumns.year],
        index=False,
    )
    ef.add_sheet(
        df=gens_by_zone_pmax,
        sheet_name="Generadores Zone Pmax",
        number_cols=[ExcelColumns.year],
        index=False,
    )
    ef.add_sheet(
        df=gens_by_season_pgen,
        sheet_name="Generadores Season Pgen",
        number_cols=[ExcelColumns.year],
        index=False,
    )
    ef.add_sheet(
        df=gens_by_zone_pgen,
        sheet_name="Generadores Zone Pgen",
        number_cols=[ExcelColumns.year],
        index=False,
    )
    ef.save()

    return


def clean_gen_data(df):
    # type: (pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]
    df[Gen.p_max] = df[Gen.p_max].round(2)
    df[Gen.p_gen] = df[Gen.p_gen].round(2)
    df[Gen.q_gen] = df[Gen.q_gen].round(2)
    metadata_gens_path = os.path.join(settings.STATIC_DIRECTORY, "merit_order", "merit_order.xlsx")
    type_machine = pd.read_excel(metadata_gens_path, sheet_name="Generadores")
    type_machine = type_machine[[Gen.bus, Gen.etesa_bus, Gen.id_, Gen.type_, "Sec_OM", "Lluv_OM"]]
    df_merged = pd.merge(df, type_machine, on=[Gen.bus, Gen.id_], how="left")

    df_pa = df_merged[df_merged[Gen.area] == Countries.PA]
    df_pa_active = df_pa[df_pa[Gen.status] == 1]

    # para df_pa dejar las mismas columnas de df y agregar type_
    df_type = df_pa[Gen.type_]
    def_sec_om = df_pa["Sec_OM"]
    def_lluv_om = df_pa["Lluv_OM"]
    df_pa = df_pa[df.columns.tolist()]
    df_pa.insert(8, Gen.type_, df_type)
    df_pa.insert(9, "Sec_OM", def_sec_om)
    df_pa.insert(10, "Lluv_OM", def_lluv_om)
    return df_pa, df_pa_active


def pivot_by_season_pmax(df):
    pivot_df = df.pivot_table(
        index=[ExcelColumns.year, ExcelColumns.demand, ExcelColumns.season],
        columns=Gen.type_,
        values=Gen.p_max,
        aggfunc="sum",
    )
    return pivot_df.reset_index()


def pivot_by_season_pgen(df):
    pivot_df = df.pivot_table(
        index=[ExcelColumns.year, ExcelColumns.demand, ExcelColumns.season],
        columns=Gen.type_,
        # values=Gen.p_gen,
        values=[Gen.p_gen, Gen.q_gen],
        aggfunc="sum",
    )
    pivot_df = pivot_df.sort_index(axis=1, level=0)
    # fmt: off
    pivot_df.columns = [u"{}_{}" .format(unicode(var), unicode(dem)) for var, dem in pivot_df.columns] 
    # fmt: on
    return pivot_df.reset_index()


def pivot_by_zone_pgen(df):
    pivot_df = df.pivot_table(
        index=[ExcelColumns.year, ExcelColumns.demand, ExcelColumns.season, Bus.zone],
        columns=Gen.type_,
        values=[Gen.p_gen, Gen.q_gen],
        aggfunc="sum",
    )

    pivot_df = pivot_df.sort_index(axis=1, level=0)
    # fmt: off
    pivot_df.columns = [u"{}_{}" .format(unicode(var), unicode(dem)) for var, dem in pivot_df.columns]
    # fmt: on
    return pivot_df.reset_index()


def pivot_by_zone_pmax(df):
    pivot_df = df.pivot_table(
        index=[ExcelColumns.year, ExcelColumns.demand, ExcelColumns.season, Bus.zone],
        columns=Gen.type_,
        values=Gen.p_max,
        aggfunc="sum",
    )
    return pivot_df.reset_index()
