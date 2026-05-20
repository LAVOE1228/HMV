# *- coding: utf-8 -*-
import os
import pandas as pd

from psse.api import Psse
from config import settings

from .injection_power import PowerByBus
from models import MetadataFileName
from utils import get_type_file_recursive, filter_by_match


def power_by_bus(subsystem_filter, years=None, demands=None):
    # INYECCION DE POTENCIA POR EXCEL - comentado para no hacer cambios en la red
    # psse = Psse(is_open_psse=True)

    # all_db_files = get_type_file_recursive(settings.CONTINGENCY_DIRECTORY, ["sav"])
    # db_files = filter_by_match(all_db_files, years, demands)

    # for db_file in db_files:
    #     metadata = MetadataFileName(db_file)
    #     scenario = metadata.file_name

    #     df_power_buses = pd.read_excel(os.path.join(settings.POWER_DIRECTORY, "power_by_bus.xlsx"))
    #     bus_power_list = []
    #     # Recorrer en un for cada fila del dataframe
    #     for _, row in df_power_buses.iterrows():
    #         id_technology = "99" if row["Tecnología"] == "Solar" else "98"
    #         bus_power_list.append(
    #             {
    #                 "bus": row["Bus"],
    #                 "capacity": row["Capacidad"],
    #                 "power": row[scenario],
    #                 "technology": id_technology,
    #             }
    #         )
    #     db_path = os.path.join(settings.POWER_DIRECTORY, scenario + ".sav")
    #     if not os.path.exists(db_path):
    #         continue

    #     ipb = PowerByBus(psse, db_path, bus_power_list, subsystem_filter)
    #     ipb.inject_power(settings.DYR_FILE_PATH)

    return
