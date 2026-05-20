# -*- coding: utf-8 -*-
import os
import pandas as pd
from psse.api import Psse
from psse.electrical_simulations import ContingencyAnalysis

from config import settings
from models import *
from utils import get_type_file_recursive, filter_by_match, create_folder, ExcelFormatter


def get_contingencies_cb(subsystem_filter, years=None, demands=None):

    # Bases de datos a ejecutar
    all_db_files = get_type_file_recursive(settings.DB_DIRECTORY, ["sav"])
    db_files = filter_by_match(all_db_files, years, demands)

    # # Incializar PSSE
    psse = Psse(is_open_psse=True)

    # Correr contingencias
    all_branches = pd.DataFrame()
    all_buses = pd.DataFrame()
    all_contingencies = pd.DataFrame()

    dyr_file_path = settings.DYR_FILE_PATH if os.path.exists(settings.DYR_FILE_PATH) else None

    for db in db_files:
        # Guardar copia de la base de datos carpeta
        psse.files_manager.load(db)
        db_name = os.path.basename(db).replace(".sav", "")
        output_dir = os.path.join(settings.CONTINGENCY_DIRECTORY, db_name)
        create_folder(output_dir)
        output_path = os.path.join(output_dir, db_name + ".sav")
        psse.files_manager.save(output_path)

        # Correr análisis de contingencias
        contingency_analysis = ContingencyAnalysis(psse, subsystem_filter, dyr_file_path)
        contingency_analysis.contingency_results(output_path, reCreate=False)

        # concatenar todos los resultados
        metadata = MetadataFileName(db_name)

        results = pd.ExcelFile(contingency_analysis.xlsx_processed_file_path)
        branches = results.parse("Branches")
        buses = results.parse("Buses")
        contingencies = results.parse("Convergence")

        branches = metadata.add_excel_metadata(branches)
        all_branches = pd.concat([all_branches, branches], ignore_index=True)

        buses = metadata.add_excel_metadata(buses)
        all_buses = pd.concat([all_buses, buses], ignore_index=True)

        contingencies = metadata.add_excel_metadata(contingencies)
        all_contingencies = pd.concat([all_contingencies, contingencies], ignore_index=True)

    path_results = os.path.join(settings.CONTINGENCY_DIRECTORY, "contingencias.xlsx")
    ep = ExcelFormatter(path_results)
    ep.add_sheet(
        all_branches,
        "Branches",
        number_cols=[ExcelColumns.year],
        float_cols=[
            Line.loading_mva,
            Line.loading_percent_c,
        ],
    )
    ep.add_sheet(
        all_buses,
        "Buses",
        number_cols=[ExcelColumns.year],
        float_cols=[
            Bus.vpu,
        ],
    )
    ep.add_sheet(
        all_contingencies,
        "Contingencies",
        number_cols=[ExcelColumns.year],
    )
    ep.save()

    return
