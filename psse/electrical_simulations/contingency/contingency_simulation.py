# -*- coding: utf-8 -*-
import os

from config import settings
from models import MetadataFileName
from utils import create_folder, save_lz4

from psse.api import Psse, Circuit
from psse.electrical_simulations.load_flow import LoadFlowAnalysis
from psse.electrical_simulations.auxiliary_files import AuxiliaryFiles
from .contingency_processing import ContingencyProcessing


class ContingencyAnalysis:

    def __init__(self, psse, subsystem_filter, dyr_file_path=None):
        # type: (Psse, dict, str|None) -> None
        self.psse = psse
        self.dyr_file_path = dyr_file_path

        self.subsystem_filter = subsystem_filter
        self.load_flow = LoadFlowAnalysis(psse)

        self.monitoring_file_path = r"./static/csv/monitoring.mon"
        self.contingency_file_path = r"./static/csv/contingency.con"

        self.output_directory = settings.CONTINGENCY_DIRECTORY
        create_folder(self.output_directory)

        self.circuit = Circuit(self.psse)

        self.auxiliary_files = AuxiliaryFiles(self.psse, self.subsystem_filter, self.dyr_file_path)

        return

    def contingency_results(
        self,
        db_path,
        reCreate=False,
        delete_files=False,
        load_db=True,
    ):
        # Cargar la bd al psse
        self.db_metadata = MetadataFileName(db_path)

        self.acc_file_path = db_path.replace(".sav", ".acc")
        self.mpk_lz4_file_path = db_path.replace(".sav", ".mpk.lz4")
        self.xlsx_processed_file_path = db_path.replace(".sav", "_process.xlsx")

        # TODO: Arreglar el .mpk.lz4 porque se está guardando con el _process
        if (
            os.path.exists(self.mpk_lz4_file_path.replace(".mpk.lz4", "_process.mpk.lz4"))
            and os.path.exists(self.xlsx_processed_file_path)
            and not reCreate
        ):
            return

        if load_db:
            self.psse.files_manager.load(db_path)

        # Correr los archivos auxiliares (dfx, inl, mon, con)
        self.auxiliary_files.create_auxiliary_files(self.db_metadata.dir, reCreate)

        # Correr y obtener resultados del archivo acc
        self.load_flow.run(min_iterations=20)
        self.run_acc_analysis()
        self.get_results_from_acc_file()

        if delete_files:
            os.remove(self.acc_file_path)
            os.remove(self.auxiliary_files.dfx_file_path)
            if self.auxiliary_files.inl_file_path:
                os.remove(self.auxiliary_files.inl_file_path)

        return

    def run_acc_analysis(self):
        # Generate acc file
        self.psse.psspy.accc_with_dsp_3(
            0.5,
            [1, 0, 0, 0, 0, 1, 0, 0, 0, 4, 0],
            r"DATABASE",
            self.auxiliary_files.dfx_file_path,
            self.acc_file_path,
            "",
            self.auxiliary_files.inl_file_path,
            "",
        )
        return

    def get_results_from_acc_file(self):
        metadata_results = self.psse.pssarrays.accc_summary(self.acc_file_path)

        if metadata_results["ierr"] != 0:
            print(metadata_results["ierr"])
            raise Exception("Error in contingency analysis. Check the .acc file")

        contingency_labels = metadata_results["colabel"]

        results_by_contingency = {}

        for contingency in contingency_labels:
            rlst = self.psse.pssarrays.accc_solution(
                self.acc_file_path,
                contingency,
            )
            results_by_contingency[contingency] = rlst

        self.save_file(results_by_contingency, metadata_results, local=False)

        return

    def save_file(self, results_by_contingency, metadata_results, local=False):
        # Save in msgpack and json format
        data = {
            "contingency": results_by_contingency,
            "metadata": metadata_results,
        }

        if local == True:
            save_lz4(data, self.mpk_lz4_file_path)
        else:
            contingency_processing = ContingencyProcessing(self.mpk_lz4_file_path, False, self.subsystem_filter)
            contingency_processing.export_results(reCreate=True, delete=False, current_project=data)

        return
