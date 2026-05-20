# # -*- coding: utf-8 -*-
# import os
# import pandas as pd
# import shutil

# from psse.api import Psse
# from psse.electrical_simulations import ContingencyAnalysis
# from psse.electrical_simulations.load_flow import LoadFlowAnalysis
# from config import settings
# from utils import create_folder
# from models import Line, Gen, MetadataFileName, Bus, Contingency, ExcelColumns
# from .create_generator import CreateGenerator


# class IncreasePowerByBus:

#     REDUCTION_STEP_MW = 50

#     def __init__(self, psse, db_path, bus, subsystem_filter, merit_order_list):
#         # type: (Psse, str, int|list, dict, list) -> None
#         self.psse = psse
#         self.db_path = db_path
#         self.buses_group = [bus] if isinstance(bus, int) else bus
#         self.subsystem_filter = subsystem_filter
#         self.merit_order = merit_order_list.copy()
#         self.load_flow = LoadFlowAnalysis(psse)

#         # Maxima potencia inyectada sin permitir transferencia entre países
#         self.max_power_without_transfer = 0

#         return

#     def increase_power(self, export=False):

#         if len(self.buses_group) > 1 and not export:
#             dir_inyection = settings.MAX_INJECTION_ZONE_DIRECTORY
#         elif len(self.buses_group) > 1 and export:
#             dir_inyection = settings.MAX_INJECTION_EXPORT_ZONE_DIRECTORY
#         elif export:
#             dir_inyection = settings.MAX_INJECTION_EXPORT_DIRECTORY
#         else:
#             dir_inyection = settings.MAX_INJECTION_DIRECTORY

#         # Cargar la base de datos limpia
#         self.psse.files_manager.load(self.db_path)

#         # Crear generador en el bus especificado
#         self.gen_utils = CreateGenerator(psse=self.psse)

#         for bus in self.buses_group:
#             self.gen_utils.create_generator(bus, fp=0.95)

#         # Cambiar nodo slack
#         self.gen_utils.change_slack(14319, 6264)

#         # Potencia inicial del slack
#         self.init_power_slack = self.power_slack
#         self.total_increased_power = 0

#         # Crear carpeta de análisis
#         self.metadata_db = MetadataFileName(self.db_path)
#         if len(self.buses_group) > 1:
#             name_folder = f"{self.gen_utils.bus_zone(self.buses_group[0])}"
#         else:
#             name_folder = f"{self.buses_group[0]}_{self.gen_utils.bus_name(self.buses_group[0])}"

#         self.main_dir = os.path.join(dir_inyection, self.metadata_db.file_name, name_folder)
#         self.results_path = os.path.join(self.main_dir, "new_overloading.xlsx")

#         # Si existe el archivo de resultados acabar el proceso
#         if os.path.exists(self.results_path):
#             return

#         # Si existe la carpeta self.main_dir y no existe el archivo de resultados, eliminar la carpeta
#         elif os.path.exists(self.main_dir):
#             shutil.rmtree(self.main_dir)
#         create_folder(self.main_dir)

#         # Restricciones del Caso Base
#         overloading_path = os.path.join(
#             settings.CONTINGENCY_DIRECTORY,
#             self.metadata_db.file_name,
#             f"{self.metadata_db.file_name}_process.xlsx",
#         )
#         self.cb_overloading = pd.read_excel(overloading_path, sheet_name="Branches")
#         self.cb_buses = pd.read_excel(overloading_path, sheet_name="Buses")
#         self.cb_contingencies = pd.read_excel(overloading_path, sheet_name="Convergence")

#         self.merit_order = [
#             gen
#             for gen in self.merit_order
#             if self.gen_utils.status(gen[Gen.bus], gen[Gen.id_]) == 1
#         ]

#         self.info_limit_by_bus = self.get_info_limit_by_bus()

#         while self.next_power(export=export):
#             pass

#         return

#     def next_power(self, export=False):
#         """
#         Bajar la potencia del generador en mérito,
#         aumentar la potencia en la barra de interés,
#         correr contingencias y validar nuevas sobrecargas
#         Args:
#             export: Para los casos que se consideran exportaciones con Costa Rica
#         """
#         # Potencia generada del último generador en mérito
#         if self.merit_order != []:

#             gen_om = self.merit_order.pop(0)

#             if self.gen_utils.status(gen_om[Gen.bus], gen_om[Gen.id_]) != 1:
#                 return True
            
#             currentPower_om = self.gen_utils.power(gen_om[Gen.bus], gen_om[Gen.id_])

#             # Reducir 25 MW sin bajar de la generación mínima de la unidad
#             minPower_om = self.gen_utils.min_power(gen_om[Gen.bus], gen_om[Gen.id_])
#             newPower_om = max(minPower_om, currentPower_om - self.REDUCTION_STEP_MW)

#             if newPower_om == minPower_om:
#                 newPower_om = 0
#             else:
#                 self.merit_order.insert(0, gen_om)

#             # Crear los directorios de resultados
#             diff_slackPower = int(self.init_power_slack - self.power_slack)
#             reducedPower_om = max(0.0, currentPower_om - newPower_om)
#             self.total_increased_power += int(round(reducedPower_om, 0)) - diff_slackPower

#             output_dir = os.path.join(
#                 self.main_dir,
#                 f"{self.total_increased_power}_{gen_om[Gen.bus]}_{gen_om[Gen.name].strip()}",
#             )
#             create_folder(output_dir)

#             # Bajar potencia del generador en mérito
#             status = 1 if newPower_om > 0 else 0
#             self.gen_utils.set_generator_power(
#                 gen_om[Gen.bus], gen_om[Gen.id_], newPower_om, status
#             )

#             self.max_power_without_transfer = self.total_increased_power

#         elif export:
#             # Permitir transferencia entre paises
#             self.total_increased_power += 50
#             output_dir = os.path.join(self.main_dir, f"{self.total_increased_power}")
#             create_folder(output_dir)

#         file_name = self.metadata_db.file_name + f"_{self.total_increased_power}.sav"
#         output_path = os.path.join(output_dir, file_name)
#         self.psse.files_manager.save(output_path)

#         # Generador de interes aumenta su potencia
#         total_power = sum([self.info_limit_by_bus[bus] for bus in self.buses_group])
#         power_divided = self.total_increased_power / total_power
#         for bus in self.buses_group:
#             bus_power = self.info_limit_by_bus[bus] * power_divided
#             self.gen_utils.set_generator_power(bus, "99", bus_power, 1, bus_power * 1.1)

#         self.psse.files_manager.save(output_path)

#         # Correr análisis de contingencias
#         try:
#             contingency_analysis = ContingencyAnalysis(
#                 self.psse, self.subsystem_filter, settings.DYR_FILE_PATH
#             )
#             contingency_analysis.contingency_results(
#                 output_path,
#                 reCreate=False,
#                 delete_files=False,
#             )
#             self.psse.files_manager.save(output_path)

#             # Si hay sobrecargas nuevas, parar el aumento de potencia
#             df_line_result = self.new_overloading(contingency_analysis.xlsx_processed_file_path)
#             df_bus_result = self.new_overSubVoltage(contingency_analysis.xlsx_processed_file_path)
#             df_cont_result = self.new_cont_results(contingency_analysis.xlsx_processed_file_path)
#             df_result = pd.concat(
#                 [
#                     df_line_result,
#                     df_bus_result,
#                     df_cont_result,
#                 ],
#                 ignore_index=True,
#             )

#         except Exception as e:
#             # remove directory output_dir and then return False
#             shutil.rmtree(output_dir)
#             columns = self.cb_overloading.columns
#             df_result = pd.DataFrame([["No Convergió"] * len(columns)], columns=columns)
#             df_result[Bus.area] = self.gen_utils.bus_area(self.buses_group[0])
#             df_result[Bus.owner] = self.gen_utils.bus_owner(self.buses_group[0])
#             df_result[Bus.zone] = self.gen_utils.bus_zone(self.buses_group[0])

#         if not export and self.merit_order == [] and df_result.empty:
#             # En caso en que no se este analizando exportaciones de costa rica y
#             # se hayan agotado los generadores en mérito y no hayan sobrecargas nuevas, se termina las iteraciones
#             columns = self.cb_overloading.columns
#             df_result = pd.DataFrame([["Demanda"] * len(columns)], columns=columns)
#             df_result[Bus.area] = self.gen_utils.bus_area(self.buses_group[0])
#             df_result[Bus.owner] = self.gen_utils.bus_owner(self.buses_group[0])
#             df_result[Bus.zone] = self.gen_utils.bus_zone(self.buses_group[0])

#         if df_result.empty:
#             return True
#         else:
#             df_result = self.metadata_db.add_excel_metadata(df_result)
#             df_result.drop(columns=["Bus"], errors="ignore", inplace=True)

#             if len(self.buses_group) > 1:
#                 bus = self.buses_group[0]
#                 bus_name = self.gen_utils.bus_zone(bus)
#                 bus = bus_name
#             else:
#                 bus = self.buses_group[0]
#                 bus_name = self.gen_utils.bus_name(bus)

#             df_result.insert(3, "Bus", bus)
#             df_result.insert(4, "Bus Nombre", bus_name)
#             df_result.insert(5, "Max Pot", self.total_increased_power)
#             df_result.insert(6, "Max Pot. Sin Transf.", self.max_power_without_transfer)
#             df_result.to_excel(self.results_path, index=False)

#         return False

#     @property
#     def power_slack(self):
#         return self.gen_utils.power(14319, "1")

#     def new_overloading(self, overloading_path: str) -> pd.DataFrame:
#         """Devuelve las nuevas sobrecargas en el análisis de contingencia."""

#         new_overloading_df = pd.read_excel(overloading_path, sheet_name="Branches")

#         keys = [Line.from_, Line.to, Line.id_]

#         # Filtrar lo "nuevo" con un anti-join
#         new_dropped = new_overloading_df[keys].drop_duplicates()
#         cb_dropped = self.cb_overloading[keys].drop_duplicates()

#         if new_overloading_df.empty and self.cb_overloading.empty:
#             return new_overloading_df

#         # Asegurar coincidencia de tipos en todas las claves
#         for col in keys:
#             new_overloading_df[col] = new_overloading_df[col].astype(str)
#             self.cb_overloading[col] = self.cb_overloading[col].astype(str)
#             new_dropped[col] = new_dropped[col].astype(str)
#             cb_dropped[col] = cb_dropped[col].astype(str)

#         diff = (
#             new_dropped.merge(cb_dropped, on=keys, how="left", indicator=True)
#             .query('_merge == "left_only"')
#             .drop(columns="_merge")
#         )

#         if diff.empty:
#             return diff

#         # Tomamos la primera coincidencia y recuperamos sus datos completos
#         df_merged = diff.merge(new_overloading_df, on=keys, how="left")

#         # Dejar el mismo orden de columnas que el excel original
#         df_merged = df_merged[new_overloading_df.columns]

#         # Dejar solo las filas en donde se tenga que la columna owner sea igual a 6020 o 6021 y el área es igual a PANAMA o
#         # las filas donde el área sean diferentes a panama
#         df_merged = df_merged[
#             (df_merged[Line.owner].isin([6020, 6102]) & (df_merged[Line.area] == "PANAMA"))
#             | (df_merged[Line.area] != "PANAMA")
#         ]

#         # Ignorar las sobrecargargas donde Line.From sea igual a 6002 o 6001
#         df_merged = df_merged[~df_merged[Line.from_].isin(["6002", "6001"])]  # Tr Pa
#         df_merged = df_merged[~df_merged[Line.to].isin(["6812", "6817", "6820", "6821"])]  # Tr SVC

#         return df_merged

#     def new_overSubVoltage(self, overSubVoltage_path: str) -> pd.DataFrame:
#         """Devuelve las nuevas sobrecargas en el análisis de contingencia."""

#         new_overSubVoltage_df = pd.read_excel(overSubVoltage_path, sheet_name="Buses")

#         keys = [Bus.number]

#         # Filtrar lo "nuevo" con un anti-join
#         new_dropped = new_overSubVoltage_df[keys].drop_duplicates()
#         cb_dropped = self.cb_buses[keys].drop_duplicates()

#         if new_overSubVoltage_df.empty and self.cb_buses.empty:
#             return self.replace_col_df_bus(new_overSubVoltage_df)

#         diff = (
#             new_dropped.merge(cb_dropped, on=keys, how="left", indicator=True)
#             .query('_merge == "left_only"')
#             .drop(columns="_merge")
#         )

#         if diff.empty:
#             return diff

#         df_merged = diff.merge(new_overSubVoltage_df, on=keys, how="left")
#         # Dejar el mismo orden de columnas que el excel original
#         df_merged = df_merged[new_overSubVoltage_df.columns]

#         df_merged = df_merged[
#             (df_merged[Bus.owner].isin([6020, 6102]) & (df_merged[Bus.area] == "PANAMA"))
#             | (df_merged[Bus.area] != "PANAMA")
#         ]

#         return self.replace_col_df_bus(df_merged)

#     def new_cont_results(self, cont_results_path: str) -> pd.DataFrame:
#         """Devuelve las nuevas contingencias que no convergieron en el análisis de contingencia."""

#         new_cont_results_df = pd.read_excel(cont_results_path, sheet_name="Convergence")

#         keys = [Contingency.name, Contingency.status]

#         # Filtrar lo "nuevo" con un anti-join
#         new_dropped = new_cont_results_df[keys].drop_duplicates()
#         cb_dropped = self.cb_contingencies[keys].drop_duplicates()

#         new_dropped = new_dropped[new_dropped[Contingency.status] == False]
#         cb_dropped = cb_dropped[cb_dropped[Contingency.status] == False]

#         if new_cont_results_df.empty and self.cb_contingencies.empty:
#             return new_cont_results_df

#         diff = (
#             new_dropped.merge(cb_dropped, on=keys, how="left", indicator=True)
#             .query('_merge == "left_only"')
#             .drop(columns="_merge")
#         )

#         if diff.empty:
#             return diff

#         df_merged = diff.merge(new_cont_results_df, on=keys, how="left")
#         # Dejar el mismo orden de columnas que el excel original
#         df_merged = df_merged[new_cont_results_df.columns]

#         # Ignorar las líneas que esten tengan Line.From_ igual a 6019
#         df_merged = df_merged[df_merged[Line.from_] != 6019]

#         df_merged = df_merged[df_merged[Line.from_] != 6049]  # Ingorar la de Are115

#         # Ignorar la contingencia From: 6851, To 6852, id 1
#         df_merged = df_merged[
#             ~(
#                 (df_merged[Line.from_] == 6851)
#                 & (df_merged[Line.to] == 6852)
#                 & (df_merged[Line.id_] == 1)
#             )
#         ]
#         df_merged = df_merged[
#             ~(
#                 (df_merged[Line.from_] == 6853)
#                 & (df_merged[Line.to] == 6854)
#                 & (df_merged[Line.id_] == 1)
#             )
#         ]

#         return df_merged

#     def replace_col_df_bus(self, df: pd.DataFrame):
#         df.rename(
#             columns={
#                 Bus.number: Line.from_,
#                 Bus.name: Line.from_name,
#                 Bus.vnom: Line.from_kv,
#                 Bus.vpu: Line.loading_percent,
#             },
#             inplace=True,
#         )
#         df[Line.loading_percent_c] = df[Line.loading_percent]
#         return df

#     def get_info_limit_by_bus(self):
#         results_by_bus_path = os.path.join(
#             settings.MAX_INJECTION_ZONE_DIRECTORY, "max_power_by_bus.xlsx"
#         )
#         if len(self.buses_group) == 1:
#             return {self.buses_group[0]: 1}

#         pd_results_by_bus = pd.read_excel(results_by_bus_path, sheet_name="Limites Pivot")
#         pd_results_by_bus = pd_results_by_bus[
#             (pd_results_by_bus[ExcelColumns.year] == int(self.metadata_db.year))
#             & (pd_results_by_bus[ExcelColumns.demand] == self.metadata_db.demand)
#             & (pd_results_by_bus[ExcelColumns.season] == self.metadata_db.season)
#         ]

#         pd_results_by_bus = pd_results_by_bus[[ExcelColumns.bus, "Max P"]]
#         pd_results_by_bus["Max P"] = pd_results_by_bus["Max P"].astype(int)
#         pd_results_by_bus.set_index(ExcelColumns.bus, inplace=True)
#         pd_results_by_bus = pd_results_by_bus.to_dict()["Max P"]

#         return pd_results_by_bus


# def normalize_key_types(df, keys):
#     for k in keys:
#         # Convertir todo a string seguro
#         df[k] = df[k].astype(str)
#     return df
