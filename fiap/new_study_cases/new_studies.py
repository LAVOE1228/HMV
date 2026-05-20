# *- coding: utf-8 -*-
import os

import pandas as pd

from psse.api import Psse
from config import settings
from models import Bus, ExcelColumns
from utils import get_type_file_recursive, filter_by_match, ExcelFormatter

from .increase_power import InjectPower


def create_new_study_cases(years=None, demands=None):
    # INYECCION MAXIMA DE CAPACIDAD POR BARRA - comentado para no hacer cambios en la red
    # # Orden de merito
    # merit_order_path = pd.read_excel(settings.MERIT_ORDER_PATH, sheet_name="Generadores")

    # sec_om = merit_order_path.sort_values(by=["Sec_OM"], ascending=False)
    # sec_om_without_0 = sec_om[sec_om["Sec_OM"] != 0]
    # sec_om_lst = sec_om_without_0.to_dict(orient="records")  # type:ignore

    # lluv_om = merit_order_path.sort_values(by=["Lluv_OM"], ascending=False)
    # lluv_om_without_0 = lluv_om[lluv_om["Lluv_OM"] != 0]
    # lluv_om_lst = lluv_om_without_0.to_dict(orient="records")  # type:ignore

    # # Bases de datos a ejecutar
    # all_db_files = get_type_file_recursive(settings.DB_DIRECTORY, ["sav"])
    # db_files = filter_by_match(all_db_files, years, demands)

    # # Incializar PSSE
    # psse = Psse(is_open_psse=True)

    # results = pd.DataFrame()

    # for db in db_files:

    #     if "sec" in db.lower():
    #         om_list = sec_om_lst
    #     elif "lluv" in db.lower():
    #         om_list = lluv_om_lst

    #     ipb = InjectPower(psse, db, om_list)
    #     ipb.inject_power_on_each_bus()

    #     result_ipb = pd.read_excel(ipb.results_path)
    #     results = pd.concat([results, result_ipb], ignore_index=True)

    # results_path = os.path.join(settings.NEW_DB_DIRECTORY, "despacho.xlsx")
    # ef = ExcelFormatter(results_path)
    # ef.add_sheet(
    #     df=results,
    #     sheet_name="Despacho",
    #     number_cols=[ExcelColumns.year],
    #     float_cols=["Despacho", "Sobrante", "Deficit Slack"],
    #     no_width_cols=["Gen Used", "Gen Fault"],
    #     index=False,
    # )

    # ef.save()

    return
