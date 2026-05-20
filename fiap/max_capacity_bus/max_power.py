# # *- coding: utf-8 -*-
# import os
# from itertools import product
# import pandas as pd

# from psse.api import Psse
# from config import settings
# from models import Bus, ExcelColumns
# from utils import get_type_file_recursive, filter_by_match, ExcelFormatter

# from .increase_power import IncreasePowerByBus


# def find_max_power_by_bus(subsystem_filter, buses, years=None, demands=None):

#     # Orden de merito
#     merit_order_path = pd.read_excel(settings.MERIT_ORDER_PATH, sheet_name="Generadores")

#     sec_om = merit_order_path.sort_values(by=["Sec_OM"], ascending=False)
#     sec_om_without_0 = sec_om[sec_om["Sec_OM"] != 0]
#     sec_om_lst = sec_om_without_0.to_dict(orient="records")  # type:ignore

#     lluv_om = merit_order_path.sort_values(by=["Lluv_OM"], ascending=False)
#     lluv_om_without_0 = lluv_om[lluv_om["Lluv_OM"] != 0]
#     lluv_om_lst = lluv_om_without_0.to_dict(orient="records")  # type:ignore

#     # Bases de datos a ejecutar
#     all_db_files = get_type_file_recursive(settings.DB_DIRECTORY, ["sav"])
#     db_files = filter_by_match(all_db_files, years, demands)

#     # Incializar PSSE
#     psse = Psse(is_open_psse=True)

#     results = pd.DataFrame()
#     export = True

#     for db, bus in product(db_files, buses):
#         if "sec" in db.lower():
#             om_list = sec_om_lst
#         elif "lluv" in db.lower():
#             om_list = lluv_om_lst

#         ipb = IncreasePowerByBus(psse, db, bus, subsystem_filter, om_list)
#         ipb.increase_power(export=export)

#         result_ipb = pd.read_excel(ipb.results_path)
#         result_ipb[Bus.area] = ipb.gen_utils.bus_area(bus)
#         result_ipb[Bus.owner] = ipb.gen_utils.bus_owner(bus)
#         result_ipb[Bus.zone] = ipb.gen_utils.bus_zone(bus)

#         results = pd.concat([results, result_ipb], ignore_index=True)

#     # Mejorar el Dataframe
#     results_clean = results.drop_duplicates(["Año", "Demanda", "Temporada", "Bus"])

#     results_clean = results_clean.rename(
#         columns={
#             "Max Pot": "P",
#             "Max Pot. Sin Transf.": "P_In",
#         }
#     )
#     results_clean["P"] = results_clean.apply(
#         lambda row: (str(row["P"]) + "*" if row["From"] == "No Convergió" else str(row["P"])),
#         axis=1,
#     )
#     results_pivot = results_clean.pivot_table(
#         index=["Año", "Demanda", "Temporada", "Bus", "Bus Nombre", "Owner", "Zona"],
#         values=["P", "P_In"],
#         aggfunc="first",  # type:ignore
#     )

#     pivot_df = results_pivot.sort_index(axis=1, level=0)
#     # pivot_df.columns = [f"{dem} {max_p}" for max_p, dem in pivot_df.columns]
#     pivot_df = pivot_df.reset_index()

#     if not export:
#         results_path = os.path.join(settings.MAX_INJECTION_DIRECTORY, "max_power_by_bus.xlsx")
#     else:
#         results_path = os.path.join(settings.MAX_INJECTION_EXPORT_DIRECTORY, "max_power_by_bus.xlsx")
#     ef = ExcelFormatter(results_path)
#     ef.add_sheet(
#         df=results,
#         sheet_name="Limites",
#         number_cols=[ExcelColumns.year],
#         index=False,
#     )
#     ef.add_sheet(
#         df=pivot_df,
#         sheet_name="Limites Pivot",
#         number_cols=[ExcelColumns.year],
#         index=False,
#     )

#     ef.save()

#     return
