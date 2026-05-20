# -*- coding: utf-8 -*-
import os, sys
import shutil

from psse.api import Psse, Circuit
from models import Countries
from utils import create_folder
from .create_sub_file import create_sub_file_txt


class AuxiliaryFiles:

    def __init__(self, psse, subsystems_filer, dyr_file_path=None):
        # type: (Psse, dict[str, dict], str|None) -> None
        """
        Initialize the AuxiliaryFiles class.

        :param psse: Instance of Psse API.
        :param output_directory: Directory where auxiliary files will be saved.
        :param subsystem_filer: Dictionary with subsystem filters.
        :param dyr_file_path: Path to the DYR file, if available.

        Example of subsystem_filer:

            {
                "subsystem_example": {
                    "area": [1, 2, 3],
                    "owner": [10, 20],
                    "zone": [100, 200],
                    "bus": [1001, 1002],
                    "high_voltage": 500,
                    "low_voltage": 100,
                }
            }

        """
        self.psse = psse
        self.circuit = Circuit(self.psse)
        self.circuit.load_json_data()
        self.dyr_file_path = dyr_file_path

        self.subsystem_filter = subsystems_filer
        self.monitoring_file_path = r"./static/csv/monitoring.mon"
        self.contingency_file_path = r"./static/csv/contingency.con"

        return

    def create_auxiliary_files(self, output_directory, reCreate=False, country=Countries.PA):
        # type: (str, bool, str|None) -> None

        # Agregar generadores al filtro de subsistemas
        self.add_gens_to_subsystems(country=country)

        # Crear el directorio de salida
        create_folder(output_directory)

        # Save the files monitoring and contingency
        shutil.copyfile(self.monitoring_file_path, os.path.join(output_directory, "monit.mon"))
        shutil.copyfile(self.contingency_file_path, os.path.join(output_directory, "cont.con"))

        # Create subsystem file
        subsystem_file_path = create_sub_file_txt(output_directory, self.subsystem_filter)

        # Generate dfx
        self.dfx_file_path = os.path.join(output_directory, "contingency.dfx")
        if not os.path.exists(self.dfx_file_path) or reCreate:
            func = self.psse.psspy.dfax_2 if sys.version_info[0] >= 3 else self.psse.psspy.dfax
            func(
                [1, 1],
                subsystem_file_path,
                self.monitoring_file_path,
                self.contingency_file_path,
                self.dfx_file_path,
            )

        # Generate inl file
        self.inl_file_path = ""

        if self.dyr_file_path:
            self.psse.psspy.dyre_new(
                [1, 1, 1, 1],
                self.dyr_file_path,
                "",
                "",
                "",
            )
            self.inl_file_path = os.path.join(output_directory, "contingency.inl")
            self.psse.psspy.rwdy(
                [2, 0, 0],
                0,
                self.inl_file_path,
            )

        return

    def add_gens_to_subsystems(self, all_=False, country=Countries.PA):
        # type: (bool, str|None) -> None
        if not country:
            return

        self.circuit.load_json_data()
        self.subsystem_filter["gens"] = {
            "bus": self.circuit.activated_gens(all_=all_, country=country),
        }
        return
