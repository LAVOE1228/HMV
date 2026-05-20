# -*- coding: utf-8 -*-
import time
import os, io, re
from math import sqrt

import pandas as pd

from psse.api import Psse, Circuit
from models import Gen, Bus, Countries
from psse.electrical_simulations.load_flow import LoadFlowAnalysis
from psse.electrical_simulations.auxiliary_files import AuxiliaryFiles


class SensivityAnalysis:

    def __init__(self, psse, output_path):
        # type: (Psse, str) -> None
        """
        Initialize the SensivityAnalysis class.
        :param psse: Instance of Psse API.
        :param output_directory: Directory where auxiliary files will be saved.
        """
        self.psse = psse
        self.output_path = output_path
        output_directory = os.path.dirname(output_path)
        self.output_directory = output_directory
        self.load_flow = LoadFlowAnalysis(psse)
        self.type_sensibility = False
        return

    def run(
        self,
        subsystems_filer,
        buses_violated,
        reactive_buses,
        type_sensibility,
        dyr_file_path=None,
        debug=False,
    ):  # type: (dict[str,dict], list, list, bool, str, bool) -> pd.DataFrame
        """
        Run the sensitivity analysis and return a DataFrame con la sensibilidad.
        :param subsystem_filer: Dictionary with subsystem filters.
        :param dyr_file_path: Path to the DYR file, if available.
        :return: pandas.DataFrame con las columnas BusGen, NameGen, Buses sobre los cuales se calcularon la sensibilidad
        """
        self.type_sensibility = type_sensibility

        # Cargar la base de datos para no guardar el estado de PSS®E
        self.psse.files_manager.save(self.output_path)

        # Generar archivos auxiliares Dfx, sub, mon, con, subsystem
        self.auxiliary_files = AuxiliaryFiles(
            self.psse, self.output_directory, subsystems_filer, dyr_file_path
        )
        self.auxiliary_files.create_auxiliary_files(True)

        # Paso 3: ejecutar sensitivity_voltages y capturar la salida
        self.reactive_buses_list = reactive_buses
        self.violated_buses_list = buses_violated

        for bus in self.violated_buses_list:
            self.psse.psspy.bus_chng_4(
                bus,
                0,
                [1] + [self.psse._i] * 3,
                [self.psse._f] * 7,
                self.psse._s,
            )

        self.gap = {"both": 0.01, "gens": 0.00001, "switches": 0.02}[self.type_sensibility]
        df = self._capture_and_process_sensitivity()

        # Remove from the output directory files with the names: con.con, contingency.dfx, mon.mon, sensibilidad.txt, subsystem.sub
        for file_name in [
            "cont.con",
            "contingency.dfx",
            "monit.mon",
            "sensibilidad.txt",
            "subsystem.sub",
        ]:
            file_path = os.path.join(self.output_directory, file_name)
            if os.path.exists(file_path) and not debug:
                os.remove(file_path)

        self.psse.files_manager.load(self.output_path)

        return df

    def _capture_and_process_sensitivity(self):
        # 2) redirigimos el canal 2 (“report output”) a ese fichero
        self.load_flow.run(min_iterations=15)

        out_filename = os.path.join(self.output_directory, "sensibilidad.txt")
        self.psse.psspy.report_output(islct=2, filarg=out_filename, options=[0])

        if self.type_sensibility in ["both", "switches"]:
            conf = [1, 0, 0, 0, 0, 0, 0, 0, 0]
        else:
            conf = [0, 1, 0, 0, 0, 0, 0, 0, 0]

        try:
            # 3) ejecutamos la rutina que genera el texto
            self.psse.psspy.sensitivity_voltages(
                conf,
                [1, self.gap],
                ["DATABASE", "", "DATABASE"],
                self.auxiliary_files.dfx_file_path,
            )
        finally:
            # 4) cerramos el canal para que PSS®E deje de escribir en el fichero
            self.psse.psspy.report_output(islct=1, options=[0])

        # 5) leemos todo el fichero en una cadena
        with io.open(out_filename, "r", encoding="utf-8") as f:
            texto = f.read()

        # 6) procesamos esa cadena igual que antes
        return self._process_sensitivity_text(texto)

    def _process_sensitivity_text(self, texto):
        """
        Procesa el texto de salida de sensitivity_voltages y devuelve un DataFrame ancho:
        - Índice: BusGen, NameGen
        - Columnas: un BusAnalizado cada una, con valor ΔV/ΔQ (Sensibilidad)
        Aplica además:
        - Filtra columnas (buses) para quedarse solo con self.buses_list
        - Filtra filas (generadores) para quedarse solo con self.gen_list
        """
        filas = []
        bus_analizado = None

        for linea in texto.splitlines():
            # Detectar bloque: "AT THE BUS  4013..."
            mb = re.search(r"AT THE BUS\s+(\d+)", linea)
            if mb:
                bus_analizado = mb.group(1)
                continue

            # Detectar línea de generador con sensibilidad al final
            if self.type_sensibility in ["both", "switches"]:
                pattern = (
                    r"\s*(\d+)\s+(\S+)\s+(?:[+-]?\d+\.\d+)\s+([+-]?\d+\.\d+)\s+([+-]?\d+\.\d+)\s*$"
                )
                mg = re.match(pattern, linea)
            else:
                mg = re.match(
                    r"\s*(\d+)\s+(\S+).+?([+-]?\d+\.\d+)\s*$",
                    linea,
                )

            if mg and bus_analizado is not None:
                if self.type_sensibility in ["both", "switches"]:
                    # ahora group(3) = MW-SENS, group(4) = MVar-SENS
                    mw_sens = float(mg.group(3))
                    mvar_sens = float(mg.group(4))
                    sensibilidad = sqrt(mw_sens**2 + mvar_sens**2)
                else:
                    # comportamiento original
                    sensibilidad = float(mg.group(3))

                filas.append(
                    {
                        Gen.bus: mg.group(1),
                        Gen.name: mg.group(2),
                        "BusAnalizado": bus_analizado,
                        "Sensibilidad": sensibilidad,
                    }
                )

        # DataFrame “largo”
        df_largo = pd.DataFrame(filas, columns=[Gen.bus, Gen.name, "BusAnalizado", "Sensibilidad"])
        df_largo[Gen.bus] = df_largo[Gen.bus].astype(int)
        df_largo["BusAnalizado"] = df_largo["BusAnalizado"].astype(int)

        if df_largo.empty:
            # Si no hay datos, devolvemos un DataFrame vacío
            return pd.DataFrame(columns=[Gen.bus, Gen.name])

        # Pivot: de “largo” a “ancho”
        df_ancho = df_largo.pivot_table(
            index=[Gen.bus, Gen.name], columns="BusAnalizado", values="Sensibilidad"
        )

        # Filtrado de columnas: solo los buses que pidió el usuario
        cols_a_conservar = [c for c in df_ancho.columns if c in self.violated_buses_list]
        df_ancho = df_ancho[cols_a_conservar]

        # Reset de índice para que Gen.bus y Gen.name vuelvan a ser columnas
        df_ancho = df_ancho.reset_index()

        # Filtrado de filas: solo los generadores que pidió el usuario
        df_ancho = df_ancho[df_ancho[Gen.bus].isin(self.reactive_buses_list)].copy()

        # 7) Ordenar filas de mayor a menor según el **valor máximo** de sensibilidad en cada fila
        sens_cols = [c for c in df_ancho.columns if c not in {Gen.bus, Gen.name}]
        # calculamos el máximo
        df_ancho["_max_sens"] = df_ancho[sens_cols].max(axis=1)
        # ordenamos
        df_ancho = df_ancho.sort_values("_max_sens", ascending=False).drop(columns=["_max_sens"])

        area_number = lambda x: self.psse.psspy.busint(x, "AREA")[1]
        area_name = lambda x: self.psse.psspy.arenam(area_number(x))[1]
        df_ancho[Bus.area] = df_ancho[Gen.bus].apply(area_name)

        # 8) Reemplazar NaN por None
        df_ancho = df_ancho.where(pd.notnull(df_ancho), None)

        # Quitamos el nombre del eje de columnas
        df_ancho.columns.name = None

        return df_ancho
