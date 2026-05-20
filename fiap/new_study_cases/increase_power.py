# -*- coding: utf-8 -*-
import os
import pandas as pd

from psse.api import Psse
from psse.electrical_simulations.load_flow import LoadFlowAnalysis
from config import settings
from models import Line, Gen, MetadataFileName, Bus, Contingency, ExcelColumns
# from fiap.max_capacity_bus.create_generator import CreateGenerator


class InjectPower:

    REDUCTION_STEP_MW = 25

    def __init__(self, psse, db_path, merit_order_list):
        # type: (Psse, str, list) -> None
        self.psse = psse
        self.db_path = db_path
        self.merit_order = merit_order_list.copy()
        self.load_flow = LoadFlowAnalysis(psse)
        self.dir_new_cases = settings.NEW_DB_DIRECTORY

    def inject_power_on_each_bus(self):
        # INYECCION MAXIMA DE CAPACIDAD POR BARRA - comentado para no hacer cambios en la red
        # # Cargar la base de datos limpia
        # self.psse.files_manager.load(self.db_path)

        # # Cargar la metadata de la base de datos
        # self.metadata_db = MetadataFileName(self.db_path)

        # self.info_injection = self.get_info_power_by_bus()

        # # Cambiar nodo slack
        # self.gen_utils = CreateGenerator(psse=self.psse)
        # self.gen_utils.change_slack(14319, 6264)

        # # Potencia inicial del slack
        # self.init_power_slack = self.power_slack
        # self.total_increased_power = 0

        # # Crear carpeta de análisis
        # self.new_db_path = os.path.join(self.dir_new_cases, self.metadata_db.file_name + ".sav")
        # self.results_path = os.path.join(self.dir_new_cases, self.metadata_db.file_name + ".xlsx")

        # # Si existe el archivo de resultados acabar el proceso
        # if os.path.exists(self.results_path):
        #     return

        # total_despacho = 0
        # for bus, info in self.info_injection.items():
        #     capacity = info["Capacidad"]
        #     despacho = info["Despacho"]
        #     total_despacho += despacho
        #     injection_bus = self.gen_utils.create_generator(
        #         bus, max_power=capacity, fp=0.95, tr2=True
        #     )
        #     self.gen_utils.set_generator_power(injection_bus, "99", despacho)

        # gen_used = []
        # gen_fault = []
        # depacho_injected = total_despacho

        # for gen in self.merit_order:

        #     name_gen = f"{gen[Gen.bus]}__{gen[Gen.name]}_{gen[Gen.id_]}"

        #     if self.gen_utils.status(gen[Gen.bus], gen[Gen.id_]) != 1:
        #         continue

        #     current_power = self.gen_utils.power(gen[Gen.bus], gen[Gen.id_])

        #     if depacho_injected - current_power > -10:
        #         self.gen_utils.set_generator_power(gen[Gen.bus], gen[Gen.id_], 0, 0)
        #         depacho_injected -= current_power
        #         gen_used.append(name_gen)
        #     else:
        #         gen_fault.append(name_gen)

        # try:
        #     self.load_flow.run(min_iterations=20)
        #     convergence = True
        # except Exception as e:
        #     convergence = False

        # self.psse.files_manager.save(self.new_db_path)

        # df_info = pd.DataFrame(
        #     [
        #         {
        #             "Despacho": total_despacho,
        #             "Sobrante": depacho_injected,
        #             "Deficit Slack": self.power_slack - self.init_power_slack,
        #             "Gen Used": gen_used,
        #             "Gen Fault": gen_fault,
        #             "converge": convergence,
        #         }
        #     ]
        # )
        # df_info = self.metadata_db.add_excel_metadata(df_info)

        # df_info.to_excel(self.results_path, index=False)

        return

    @property
    def power_slack(self):
        return self.gen_utils.power(14319, "1")

    def get_info_power_by_bus(self) -> dict:
        # INYECCION MAXIMA DE CAPACIDAD POR BARRA - comentado para no hacer cambios en la red
        # info_path = self.dir_new_cases + "/propuesta.xlsx"

        # # Obtener los factores de planta
        # porcentajes = pd.read_excel(info_path, sheet_name="Porcentajes")
        # porcentajes = porcentajes[
        #     (porcentajes["Temporada"] == self.metadata_db.season)
        #     & (porcentajes["Demanda"] == self.metadata_db.demand)
        # ]
        # porcentajes_dict = porcentajes.set_index("Tecnología")["Valor"].to_dict()

        # # Obtener la propuesta por barra
        # year = int(self.metadata_db.year)
        # data_propuesta = pd.read_excel(info_path, sheet_name="Propuesta", index_col=0)
        # data_propuesta = data_propuesta.dropna(subset=[year])
        # data_propuesta["Capacidad"] = data_propuesta[year]
        # data_propuesta["Despacho"] = (
        #     0.01 * data_propuesta[year] * data_propuesta["Tecnología"].map(porcentajes_dict)
        # )
        # data_propuesta_dict = data_propuesta[["Capacidad", "Despacho"]].to_dict(orient="index")

        # return data_propuesta_dict  # type: ignore
        return {}
