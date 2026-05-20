# -*- coding: utf-8 -*-
import os
import pandas as pd
from psse.api import Psse, Circuit
from models import *

from config import settings
from models import MetadataFileName, Countries, Load, ExcelColumns
from utils import get_type_file_recursive, filter_by_match, create_folder, ExcelFormatter


def database_for_each_db(years=None, demands=None):
    # Bases de datos a ejecutar
    all_db_files = get_type_file_recursive(settings.DB_DIRECTORY, ["sav"])
    db_files = filter_by_match(all_db_files, years, demands)

    # # Incializar PSSE
    psse = Psse(is_open_psse=True)
    circuit = Circuit(psse)

    buses_df_complete = pd.DataFrame()
    load_df_complete = pd.DataFrame()
    gens_df_complete = pd.DataFrame()
    lines_df_complete = pd.DataFrame()
    tr2_df_complete = pd.DataFrame()
    tr3_df_complete = pd.DataFrame()

    # Correr contingencias
    for db in db_files:
        # Guardar copia de la base de datos carpeta
        psse.files_manager.load(db)
        metadata_db = MetadataFileName(db)
        circuit.load_json_data()

        buses_df = metadata_db.add_excel_metadata(circuit.buses)
        buses_df_complete = pd.concat([buses_df_complete, buses_df], ignore_index=True)

        load_df = metadata_db.add_excel_metadata(circuit.loads)
        load_df_complete = pd.concat([load_df_complete, load_df], ignore_index=True)

        gens_df = metadata_db.add_excel_metadata(circuit.generators)
        gens_df_complete = pd.concat([gens_df_complete, gens_df], ignore_index=True)

        lines_df = metadata_db.add_excel_metadata(circuit.lines)
        lines_df_complete = pd.concat([lines_df_complete, lines_df], ignore_index=True)

        tr2_df = metadata_db.add_excel_metadata(circuit.tr2)
        tr2_df_complete = pd.concat([tr2_df_complete, tr2_df], ignore_index=True)

        tr3_df = metadata_db.add_excel_metadata(circuit.tr3)
        tr3_df_complete = pd.concat([tr3_df_complete, tr3_df], ignore_index=True)

    buses_df_complete = buses_df_complete[(buses_df_complete[Load.area] == Countries.PA)]
    load_df_complete = load_df_complete[(load_df_complete[Load.area] == Countries.PA)]
    gens_df_complete = gens_df_complete[(gens_df_complete[Load.area] == Countries.PA)]
    gens_df_complete = clean_gen_data(gens_df_complete)
    lines_df_complete = lines_df_complete[(lines_df_complete[Load.area] == Countries.PA)]
    tr2_df_complete = tr2_df_complete[(tr2_df_complete[Load.area] == Countries.PA)]
    tr3_df_complete = tr3_df_complete[(tr3_df_complete[Load.area] == Countries.PA)]

    # Exportar resultados
    create_folder(settings.DB_INFO_DIRECTORY)
    output_path = os.path.join(settings.DB_INFO_DIRECTORY, "database_for_each_db.xlsx")
    ef = ExcelFormatter(output_path)
    ef.add_sheet(
        df=buses_df_complete,
        sheet_name="Buses",
        number_cols=[ExcelColumns.year],
        float_cols=[Bus.vnom],
    )
    ef.add_sheet(
        df=load_df_complete,
        sheet_name="Demanda",
        number_cols=[ExcelColumns.year],
        float_cols=[Load.p_load, Load.q_load],
    )
    ef.add_sheet(
        df=gens_df_complete,
        sheet_name="Generadores",
        number_cols=[ExcelColumns.year],
        float_cols=[Gen.p_gen, Gen.p_max, Gen.p_min, Gen.q_gen, Gen.q_max, Gen.q_min, Gen.v_spu],
    )
    ef.add_sheet(
        df=lines_df_complete,
        sheet_name="Líneas",
        number_cols=[ExcelColumns.year],
        float_cols=[Line.from_kv, Line.to_kv, Line.rate_a, Line.rate_c],
    )
    ef.add_sheet(
        df=tr2_df_complete,
        sheet_name="Tr2",
        number_cols=[ExcelColumns.year],
        float_cols=[Tr2.from_kv, Tr2.to_kv, Tr2.rate_a, Tr2.rate_c],
        no_width_cols=[Tr2.name],
    )
    ef.add_sheet(
        df=tr3_df_complete,
        sheet_name="Tr3",
        number_cols=[ExcelColumns.year],
        float_cols=[Tr3.from_kv, Tr3.to_kv, Tr3.last_kv],
        no_width_cols=[Tr3.name],
    )
    ef.save()

    return


def clean_gen_data(df):
    # type: (pd.DataFrame) -> pd.DataFrame
    df[Gen.p_max] = df[Gen.p_max].round(2)
    df[Gen.p_gen] = df[Gen.p_gen].round(2)
    df[Gen.q_gen] = df[Gen.q_gen].round(2)
    metadata_gens_path = os.path.join(settings.STATIC_DIRECTORY, "merit_order", "merit_order.xlsx")
    type_machine = pd.read_excel(metadata_gens_path, sheet_name="Generadores")
    type_machine = type_machine[[Gen.bus, Gen.etesa_bus, Gen.id_, Gen.type_]]
    df_merged = pd.merge(df, type_machine, on=[Gen.bus, Gen.id_], how="left")

    df_pa = df_merged[df.columns.tolist()]
    df_pa.insert(8, Gen.type_, df_merged[Gen.type_])

    return df_pa
