import os
import pandas as pd

from config import settings
from psse.api import Psse
from models import *
from utils import filter_by_match, get_type_file_recursive, ExcelFormatter
from utils.excel_formater import ExcelFormatter


def get_inertia_cb(years=None, demands=None):

    # Bases de datos a ejecutar
    all_db_files = get_type_file_recursive(settings.DB_DIRECTORY, ["sav"])
    db_files = filter_by_match(all_db_files, years, demands)
    # # Incializar PSSE
    psse = Psse(is_open_psse=True)

    all_gens = pd.DataFrame()

    for db in db_files:
        psse.files_manager.load(db)
        psse.psspy.dyre_new([1, 1, 1, 1], settings.DYR_FILE_PATH, "", "", "")
        metadata = MetadataFileName(db)

        # Agregar tipos de generadores
        circuit = psse.circuit()
        circuit.add_gen_types()

        gens_pa = circuit.generators[
            (circuit.generators[Gen.area] == Countries.PA)
            # & (circuit.generators[Gen.status] == 1)
            & (
                circuit.generators[Gen.type_].isin(
                    [
                        "Hidro Pasada",
                        "Hidro Embalse",
                        "Turbina Gas",
                        "Turbina vapor",
                        "Ciclo Comb.",
                        "Motor Med.Vel",
                        "Biomasa",
                    ]
                )
            )
        ]

        gens_pa[Gen.inertia_s] = gens_pa.apply(
            lambda row: _get_generator_inertia(psse, row), axis=1
        )
        gens_pa[Gen.inertia] = gens_pa[Gen.inertia_s] * gens_pa[Gen.p_base]  # MWs
        gens_pa = metadata.add_excel_metadata(gens_pa)

        all_gens = pd.concat([all_gens, gens_pa], ignore_index=True)

    gens_activated = all_gens[all_gens[Gen.status] == 1]
    all_gens_grouped = (
        gens_activated.groupby([ExcelColumns.year, ExcelColumns.demand, ExcelColumns.season])
        .agg({Gen.inertia: "sum"})
        .reset_index()
    )
    output_path = os.path.join(settings.DB_INFO_DIRECTORY, "inertia_cb.xlsx")
    ef = ExcelFormatter(output_path)
    ef.add_sheet(
        df=all_gens,
        sheet_name="Inercia",
        number_cols=[ExcelColumns.year],
    )
    ef.add_sheet(
        df=all_gens_grouped,
        sheet_name="Inercia Agrupada",
        number_cols=[ExcelColumns.year],
    )
    ef.save()

    return


def _get_generator_inertia(psse, gen_data):
    """Obtener la inercia de un generador en MWs"""
    try:
        _, icon0 = psse.psspy.mdlind(gen_data[Gen.bus], gen_data[Gen.id_], "GEN", "CON")
        _, genMdl = psse.psspy.mdlnam(gen_data[Gen.bus], gen_data[Gen.id_], "GEN")
        genMdl = genMdl.strip()
        model_offsets = {
            "GENCLS": 0,
            "GD0810": 1,
            "CIMTR1": 2,
            "GENSAL": 3,
            "GENSAE": 3,
            "GENROU": 4,
            "GENTPJU1": 4,
            "GENROE": 4,
        }
        _, H = psse.psspy.dsrval("CON", icon0 + model_offsets[genMdl])
    except Exception as e:
        H = 0.0
    return H
