# -*- coding: utf-8 -*-
import os, sys
import shutil
import pandas as pd

from psse.api import Psse, Circuit
from psse.electrical_simulations.load_flow import LoadFlowAnalysis
from psse.electrical_simulations.auxiliary_files import AuxiliaryFiles
from utils import create_folder, save_lz4, DictWrapper
from models import MetadataFileName, Bus, Contingency

from .qv_processing import CurvesQVProcessing
from .qv_zero_impedance import manage_error_zero_impedance


class CurveQvAnalysis:

    def __init__(self, psse, subsystem_filter, dyr_file_path=None):
        # type: (Psse, dict, str|None) -> None
        self.psse = psse
        self.dyr_file_path = dyr_file_path
        self.subsystem_filter = subsystem_filter

        self.monitoring_file_path = r"./static/csv/monitoring.mon"
        self.contingency_file_path = r"./static/csv/contingency.con"

        self.circuit = Circuit(self.psse)
        self.load_flow = LoadFlowAnalysis(self.psse)
        self.auxiliary_files = AuxiliaryFiles(psse, subsystem_filter, dyr_file_path)

        self.options = {
            "lock-full": [0, 0, 0, 0, 0, 0, 0, 1, 1, 1],
            "lock-decoup": [0, 0, 0, 0, 0, 0, 0, 0, 1, 1],
            "step-full": [1, 0, 0, 0, 0, 0, 0, 1, 1, 1],
            "step-decoup": [1, 0, 0, 0, 0, 0, 0, 0, 1, 1],
        }

        return

    def curves_results(self, db_path, buses_for_analysis, reCreate=False):
        # Cargar la bd al psse
        self.db_metadata = MetadataFileName(db_path)
        self.xlsx_processed_file_path = db_path.replace(".sav", "_curves_qv_results.xlsx")

        # Eliminar archivos anteriores de resultados
        if reCreate:
            shutil.rmtree(self.db_metadata.dir) if os.path.exists(self.db_metadata.dir) else None
            create_folder(self.db_metadata.dir)

        if os.path.exists(self.xlsx_processed_file_path) and not reCreate:
            return

        self.results_reactives = pd.DataFrame()
        self.results_contingencies = pd.DataFrame()

        # Correr y obtener resultados del archivo qv
        create_auxiliary_files = False
        method = "lock-decoup"
        for bus in buses_for_analysis:

            self.psse.files_manager.load(db_path)
            self.circuit.load_json_data()
            self.load_flow.run(min_iterations=10)
            manage_error_zero_impedance(self.psse)

            if bus not in self.circuit.buses_dict:
                continue

            # Crear carpetas de salida para el bus
            bus_name = str(bus) + "_" + self.circuit.buses_dict[bus][Bus.name]
            bus_output_directory = os.path.join(self.db_metadata.dir, bus_name)

            qv_file_path = os.path.join(bus_output_directory, bus_name + ".qv")
            qv_excel_file_path = qv_file_path.replace(".qv", "_process.xlsx")
            lz4_mpk_file_path = os.path.join(bus_output_directory, bus_name + ".mpk.lz4")

            if os.path.exists(qv_excel_file_path) and not reCreate:
                self._concat_all_results(qv_excel_file_path)
                continue

            if create_auxiliary_files == False:
                # Crear archivos auxiliares (dfx, inl, mon, con)
                self.auxiliary_files.create_auxiliary_files(self.db_metadata.dir, True)
                create_auxiliary_files = True

            # Crear carpetas de salida
            create_folder(bus_output_directory)

            self._run_qv_analysis(bus, qv_file_path, method=method)

            self._get_results_from_qv_file(
                qv_file_path, lz4_mpk_file_path, qv_excel_file_path, method=method
            )

        # Guardar resultados consolidados
        with pd.ExcelWriter(self.xlsx_processed_file_path) as writer:
            self.results_reactives.to_excel(writer, sheet_name="Reactivos", index=False)
            self.results_contingencies.to_excel(writer, sheet_name="Convergencia", index=False)

        return

    def one_curve_result(self, file_name_path, bus, dispatch_mode=4):
        # type: (str, int, int) -> None
        """
        Ejecuta la curva QV iterando sobre las opciones de solución disponibles.
        Se detiene en la primera opción que produzca resultados sin converger y sin curvas completamente nulas
        (desde el primer nivel de tensión hasta 1.0 pu). Si ninguna opción cumple, se usa la de mejor score.
        El método elegido queda en self.last_method.
        """
        qv_file_path = file_name_path + ".qv"
        qv_excel_file_path = file_name_path + ".xlsx"
        lz4_mpk_file_path = file_name_path + ".mpk.lz4"

        self.circuit.load_json_data()
        manage_error_zero_impedance(self.psse)

        best_reactives = pd.DataFrame()
        best_contingencies = pd.DataFrame()
        best_method = ""
        best_score = None

        for option_key in self.options:
            self.results_reactives = pd.DataFrame()
            self.results_contingencies = pd.DataFrame()

            try:
                self._run_qv_analysis(
                    bus, qv_file_path, dispatch_mode=dispatch_mode, method=option_key
                )
                self._get_results_from_qv_file(
                    qv_file_path, lz4_mpk_file_path, qv_excel_file_path, method=option_key
                )
            except Exception:
                continue

            not_converged, null_curves = self._evaluate_qv_quality()

            # Resultado perfecto: usar esta opción directamente
            if not_converged == 0 and null_curves == 0:
                self.last_method = option_key
                return

            # Guardar si es el mejor hasta ahora
            score = (not_converged, null_curves)
            if best_score is None or score < best_score:
                best_score = score
                best_method = option_key
                best_reactives = self.results_reactives.copy()
                best_contingencies = self.results_contingencies.copy()

        # Usar el mejor resultado disponible
        if not best_reactives.empty:
            self.results_reactives = best_reactives
            self.results_contingencies = best_contingencies
            self.last_method = best_method
        else:
            raise Exception("QV analysis failed for all solver options on bus " + str(bus))

        return

    def _run_qv_analysis(
        self, bus, output_path, end_set_point=1.1, dispatch_mode=4, method="lock-full"
    ):
        # Generate acc file
        error = self.psse.psspy.qv_engine_4(
            self.options[method] + [int(bus), dispatch_mode, 0],
            [1, end_set_point, 0.8, 0.01],
            r"DATABASE",
            self.auxiliary_files.dfx_file_path,
            "",
            "",
            output_path,
            "",
        )

        if error != 0:
            end_set_point -= 0.01
            if end_set_point < 0.8:
                raise Exception("Error in QV analysis. Check the .qv file " + str(error))
            self._run_qv_analysis(
                bus,
                output_path,
                end_set_point=end_set_point - 0.01,
                method=method,
            )

        return

    def _get_results_from_qv_file(
        self,
        results_path,
        lz4_output_path,
        excel_path,
        local=False,
        method="lock-full",
    ):
        metadata_results = self.psse.pssarrays.qv_summary(results_path)
        metadata_results = (
            DictWrapper(metadata_results) if sys.version_info[0] < 3 else metadata_results
        )

        if metadata_results["ierr"] != 0:
            print(metadata_results["ierr"])
            raise Exception("Error in contingency analysis. Check the .acc file")

        contingency_labels = metadata_results["colabel"]

        results_by_contingency = {}

        for contingency in contingency_labels:
            rlst = self.psse.pssarrays.qv_solution(results_path, contingency)
            rlst = DictWrapper(rlst) if sys.version_info[0] < 3 else rlst
            results_by_contingency[contingency] = rlst

        # Save in msgpack and json format
        data = {
            "contingency": results_by_contingency,
            "metadata": metadata_results,
        }
        if local == True:
            save_lz4(data, lz4_output_path)
        else:
            qv_processing = CurvesQVProcessing(lz4_output_path, self.subsystem_filter)
            qv_processing.export_results(excel_path, data, method=method)
            self._concat_all_results(excel_path)

        return

    def _concat_all_results(self, excel_path):
        results = pd.ExcelFile(excel_path)
        reactivos = results.parse("Reactivos")
        contingencies = results.parse("Convergencia")
        self.results_reactives = pd.concat([self.results_reactives, reactivos], ignore_index=True)
        self.results_contingencies = pd.concat(
            [self.results_contingencies, contingencies], ignore_index=True
        )
        return

    def _evaluate_qv_quality(self):
        # type: () -> tuple
        """
        Evalúa la calidad de los resultados QV.
        Retorna (no_converged, null_curves) donde:
          - no_converged: número de contingencias que no convergieron
          - null_curves: número de curvas con todos los valores nulos desde el
            primer nivel de tensión hasta 1.0 pu
        """
        not_converged = 0
        if not self.results_contingencies.empty:
            not_converged = int(
                (~self.results_contingencies[Contingency.status].astype(bool)).sum()
            )

        null_curves = 0
        if not self.results_reactives.empty:
            q_cols = [c for c in self.results_reactives.columns if type(c) in [int, float]]
            cols_le_1 = sorted([c for c in q_cols if c <= 1])  # type: ignore
            if cols_le_1:
                null_curves = int(self.results_reactives[cols_le_1].isna().all(axis=1).sum())
                null_curves += int((self.results_reactives[1.0] > 300).fillna(False).sum())

        return not_converged, null_curves
