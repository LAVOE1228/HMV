# -*- coding: utf-8 -*-
import os
import shutil
import pandas as pd

from psse.api import Psse
from psse.electrical_simulations import ContingencyAnalysis
from psse.electrical_simulations.load_flow import LoadFlowAnalysis

# from fiap.max_capacity_bus.create_generator import CreateGenerator
from config import settings
from utils import create_folder
from models import MetadataFileName


class PowerByBus:

    def __init__(self, psse, db_path, bus_list, subsystem_filter):
        # type: (Psse, str, list, dict) -> None
        self.psse = psse
        self.db_path = db_path
        self.bus_list = bus_list
        self.subsystem_filter = subsystem_filter
        self.load_flow = LoadFlowAnalysis(psse)
        self.overloading_history = []

        return

    def inject_power(self, dyr_file_path: str):
        # INYECCION MAXIMA DE CAPACIDAD POR BARRA - comentado para no hacer cambios en la red
        # # Cargar la base de datos limpia
        # self.psse.files_manager.load(self.db_path)

        # # Crear carpeta de análisis
        # db_output_path = self.path_to_output()

        # # Crear generador en el bus especificado
        # data_results = []
        # end_bus = len(self.bus_list)
        # for power_info in self.bus_list:
        #     bus = power_info["bus"]
        #     capacity = power_info["capacity"]
        #     target_power = power_info["power"]
        #     technology = power_info["technology"]

        #     while True:
        #         try:
        #             self.psse.files_manager.load(db_output_path)
        #             target_power = self.inject_power_by_gen(
        #                 bus,
        #                 capacity,
        #                 target_power,
        #                 technology,
        #                 db_output_path,
        #                 dyr_file_path,
        #                 end_bus,  # Activar cuando quieres inyectar toda la generación
        #             )
        #             self.psse.files_manager.save(db_output_path)
        #             break

        #         except Exception as e:
        #             target_power = max(0, target_power - 10)

        #     data_results.append({"Bus": bus, "Max Power Injected": target_power})

        # results_df = pd.DataFrame(data_results)
        # results_df.to_excel(
        #     os.path.join(
        #         os.path.dirname(db_output_path),
        #         "power_injection_by_bus.xlsx",
        #     ),
        #     index=False,
        # )

        # # Guardar histórico global de sobrecargas
        # if self.overloading_history:
        #     df_overloading_history = pd.concat(self.overloading_history, ignore_index=True)

        #     df_overloading_history.to_excel(
        #         os.path.join(
        #             os.path.dirname(db_output_path),
        #             "historico_sobrecargas.xlsx",
        #         ),
        #         index=False,
        #     )

        return

    def inject_power_by_gen(
        self,
        bus,
        capacity,
        target_power,
        technology,
        db_output_path,
        dyr_file_path=None,
        end_bus=0,
    ):
        # type: (int, float, float, str, str, str|None, int) -> float
        # INYECCION MAXIMA DE CAPACIDAD POR BARRA - comentado para no hacer cambios en la red
        # self.psse.files_manager.load(db_output_path)

        # self.gen_utils = CreateGenerator(psse=self.psse)
        # self.gen_utils.create_generator(bus, id_=technology, max_power=capacity, tr2=True)

        # # Incrementar la potencia en bloques de 50 MW
        # gen = 0
        # while gen < target_power:
        #     gen = min(target_power, gen + 50)

        #     self.gen_utils.set_generator_power(bus + int(technology) + 100000, technology, gen)
        #     self.load_flow.run(min_iterations=10)

        # if bus != end_bus and end_bus != 0:
        #     return target_power

        # # Correr el análisis de contingencias
        # contingency_analysis = ContingencyAnalysis(self.psse, self.subsystem_filter)
        # contingency_analysis.contingency_results(
        #     db_output_path,
        #     reCreate=True,
        #     delete_files=False,
        #     load_db=False,
        # )

        # branches_overloading = pd.read_excel(
        #     contingency_analysis.xlsx_processed_file_path, sheet_name="Branches"
        # )

        # if not branches_overloading.empty and end_bus == 0:
        #     branches_overloading["Bus"] = bus
        #     branches_overloading["Potencia MW"] = gen

        #     self.overloading_history.append(branches_overloading.copy())

        #     target_power = max(0, target_power - 10)
        #     target_power = self.inject_power_by_gen(
        #         bus,
        #         capacity,
        #         target_power,
        #         technology,
        #         db_output_path,
        #     )

        return target_power

    def path_to_output(self):
        # INYECCION MAXIMA DE CAPACIDAD POR BARRA - comentado para no hacer cambios en la red
        # metadata_db = MetadataFileName(self.db_path)
        # main_dir = os.path.join(
        #     settings.POWER_DIRECTORY,
        #     metadata_db.file_name,
        # )
        # if os.path.exists(main_dir):
        #     shutil.rmtree(main_dir)
        # create_folder(main_dir)

        # db_output_path = os.path.join(
        #     main_dir,
        #     metadata_db.file_name + ".sav",
        # )
        # return db_output_path
        return ""
