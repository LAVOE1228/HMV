# coding=utf-8
import os

import pandas as pd

from psse import *
from config import settings
from psse.api import Psse, Circuit
from utils import clear_folder_contents
from models import *


class DynamicSimulation:

    def __init__(
        self,
        psse,
        dyr_file_path,
        deep_fault,
        contingencies=[],
        elements_to_plot=[],
    ):
        # type: (Psse, str, str, list, list) -> None
        self.dyr_file_path = dyr_file_path
        self.contingencies = contingencies
        self.elements_to_plot = elements_to_plot
        self.gens_panama = []
        self.loads_panama = []

        self.time_fault = 10
        self.duration_fault = (float(1) / 60) * 4  # 4 cycles
        self.time_simulation = 10
        self.results = {}
        self.deep_fault = deep_fault

        self.psse = psse
        self.output_directory = settings.STABILITY_DIRECTORY
        self.circuit = Circuit(self.psse)

        return

    def dynamic_analysis(self, db_path, load_db=True, test=False):
        # Limpiar el contenido de la carpeta de salida sin eliminar la carpeta
        output_dir = os.path.dirname(db_path)
        clear_folder_contents(output_dir)

        if load_db:
            # Guarday y cargar la BD
            self.psse.files_manager.save(db_path)
            self.psse.files_manager.load(db_path)
            # Guardary y cargar los modelos dinámicos
            self.psse.psspy.dyda(0, 1, [2, 1, 0], 0, self.dyr_file_path)
            self.psse.psspy.dyre_new([1, 1, 1, 1], self.dyr_file_path, "", "", "")
            # Cargar datos de la red
            self.circuit.load_json_data()

        if not test:
            self.setup_top_elements(n_top=10)
            # self.agg_all_gens_and_demands()
        else:
            self.time_simulation = 25
            self.elements_to_plot = self.contingencies + self.elements_to_plot
            self.contingencies = self.contingencies[:1]
            self.setup_top_elements(n_top=20, test=True)
            # self.agg_all_gens_and_demands(max_gens=10, max_loads=10)
            # self.agg_all_gens_and_demands()

        self.elements_to_plot = self.contingencies + self.elements_to_plot

        self.contingencies = [self.get_element_in_db(i) for i in self.contingencies]
        self.elements_to_plot = [self.get_element_in_db(i) for i in self.elements_to_plot]

        for index, fault in enumerate(self.contingencies):
            self.psse.files_manager.load(db_path)

            name_fault = f"{index:02d}_{fault[DynamicSim.elm_name]}"
            self.output_path = os.path.join(output_dir, name_fault + ".out")
            self.output_path_snp = os.path.join(output_dir, name_fault + ".snp")

            self.psse.psspy.dyre_new([1, 1, 1, 1], self.dyr_file_path, "", "", "")

            # Set parameters
            self.prepared_file_case()
            self.dynamic_conditions()
            self.create_snp_file()
            self.add_channels_to_results()
            self.run_simulation(fault)
            self.get_data_from_out_file(self.output_path, fault)

        self.excel_path = db_path.replace(".sav", ".xlsx")
        self.export_results_to_excel(self.excel_path)
        self.export_cont_or_mont_to_excel(db_path, self.contingencies, excel_name="contingencies")
        self.export_cont_or_mont_to_excel(db_path, self.elements_to_plot, excel_name="monitoring")

        return

    def prepared_file_case(self):
        """Se prepara el caso para convertir las cargas, ordernar y factorizar la matriz de operaciones"""
        # Convertir loads y generadores
        self.psse.psspy.cong(0)
        self.psse.psspy.conl(0, 1, 1, [0, 0], [70.0, 30.0, 0.0, 100.0])
        self.psse.psspy.conl(0, 1, 2, [0, 0], [70.0, 30.0, 0.0, 100.0])
        self.psse.psspy.conl(0, 1, 3, [0, 0], [70.0, 30.0, 0.0, 100.0])

        # Ordenar la matriz de operaciones
        self.psse.psspy.ordr(0)

        # Factorizar la matriz de operaciones
        self.psse.psspy.fact()
        self.psse.psspy.tysl(0)
        return

    def dynamic_conditions(self):
        """
        Se definen las condiciones de simulación, como el paso de tiempo, archivo de salida, etc.
        """

        int_ = self.psse._i
        float_ = self.psse._f

        # Dinamic parameters
        self.psse.psspy.dynamics_solution_param_2(
            [500, int_, int_, int_, int_, int_, int_, int_],
            [0.5, float_, 0.002, 0.008, float_, float_, float_, float_],
        )

        self.psse.psspy.change_channel_out_file(self.output_path)

        # Dinamic simulation
        gen_1 = self.circuit.generators[self.circuit.generators[Gen.bus] == 6264]
        # gen_1 = self.circuit.generators[self.circuit.generators[Gen.bus] == 206]
        if gen_1.empty:
            raise Exception("The slack generator bus 6264 does not exist in the database")

        bus_slack = gen_1[Gen.bus].values[0]
        gen_id = gen_1[Gen.id_].values[0]

        self.psse.psspy.set_relang(
            1,
            bus_slack,
            str(gen_id),
        )

        return

    def create_snp_file(self):
        self.psse.psspy.snap(
            [
                self.psse._i,
                self.psse._i,
                self.psse._i,
                self.psse._i,
                self.psse._i,
            ],
            self.output_path_snp,
        )
        return

    def run_simulation(self, fault):
        # type(dict) -> None
        self.psse.psspy.strt_2([1, 1], self.output_path)

        # Run simulation from 0 to 1
        self.psse.psspy.run(0, self.time_fault, 100, 0, 1)

        # Add faults to the system
        self.add_fault_to_system(fault)

        # Run simulation from 1 to self.time_fault
        time_fault = self.time_fault + self.duration_fault
        self.psse.psspy.run(0, time_fault, 100, 0, 1)
        self.psse.psspy.dist_clear_fault(1)

        # Disconnect elements belong to the fault
        try:
            self.disconnect_element_to_system(fault)
        except Exception as e:
            if not "ierr=4" in str(e):  # ierr=4 means that the element is already disconnected
                raise Exception(str(e))

        # Run simulation from self.time_fault to 10
        self.psse.psspy.run(0, self.time_simulation, 100, 0, 1)

        return

    def add_fault_to_system(self, fault):
        # type(dict) -> None

        element_type = fault[DynamicSim.type_elm]

        if not self.deep_fault:
            raise Exception("The deep_fault value is not defined")

        type_value = 3  # 1: MVA, 2: MOhms, 3: Ohms

        # Añadir falla de una línea
        if element_type == DynamicSim.line:
            nominal_voltage = fault[Line.from_kv]

            self.psse.psspy.dist_branch_fault(
                fault[Line.from_],
                fault[Line.to],
                str(fault[Line.id_]),
                type_value,
                nominal_voltage,
                self.deep_fault,
            )

        # Añadir falla de un transformador bidevanado
        elif element_type == DynamicSim.tr2:
            nominal_voltage_from = fault[Tr2.from_kv]
            nominal_voltage_to = fault[Tr2.to_kv]

            bus_voltage_value = max(nominal_voltage_from, nominal_voltage_to)

            # Añadir falla si existe el transformador
            self.psse.psspy.dist_branch_fault(
                fault[Tr2.from_],
                fault[Tr2.to],
                str(fault[Tr2.id_]),
                type_value,
                bus_voltage_value,
                self.deep_fault,
            )

        # Añadir falla de un transformador tridevanado
        elif element_type == DynamicSim.tr3:
            nominal_voltage_from = fault[Tr3.from_kv]
            nominal_voltage_to = fault[Tr3.to_kv]
            nominal_voltage_last = fault[Tr3.last_kv]
            bus_voltage_value = max(nominal_voltage_from, nominal_voltage_to, nominal_voltage_last)

            # Añadir falla si existe el transformador tridevanado
            self.psse.psspy.dist_3wind_fault(
                fault[Tr3.from_],
                fault[Tr3.to],
                fault[Tr3.last],
                str(fault[Tr3.id_]),
                type_value,
                bus_voltage_value,
                self.deep_fault,
            )

        # Añadir falla a la barra del generador o carga
        elif element_type == DynamicSim.gen or element_type == DynamicSim.load:
            bus = fault[Gen.bus] if element_type == DynamicSim.gen else fault[Load.bus]
            nominal_voltage = self.circuit.buses_dict[bus][Bus.vnom]
            self.psse.psspy.dist_bus_fault(
                bus,
                type_value,
                nominal_voltage,
                self.deep_fault,
            )

        return

    def disconnect_element_to_system(self, fault):
        element_type = fault[DynamicSim.type_elm]

        # Desconectar falla de una línea o de un transformador
        if element_type == DynamicSim.line or element_type == DynamicSim.tr2:
            self.psse.psspy.dist_branch_trip(
                fault[Line.from_],
                fault[Line.to],
                str(fault[Line.id_]),
            )

        # Desconectar falla de un transformador trievanado
        elif element_type == DynamicSim.tr3:
            self.psse.psspy.dist_3wind_trip(
                fault[Tr3.from_],
                fault[Tr3.to],
                fault[Tr3.last],
                str(fault[Tr3.id_]),
            )

        # Desconectar falla de un generador
        elif element_type == DynamicSim.gen:
            self.psse.psspy.dist_machine_trip(
                fault[Gen.bus],
                str(fault[Gen.id_]),
            )

        # Desconectar falla de una carga
        elif element_type == DynamicSim.load:
            self.psse.psspy.dist_bus_trip(fault[Load.bus])

        return

    def add_channels_to_results(self):
        """Agregar canales de monitoreo a la simulación dinámica"""

        for element in self.elements_to_plot:
            elm_type = element[DynamicSim.type_elm]

            if elm_type == DynamicSim.bus:
                plot_name = element[DynamicSim.elm_name] + "_F[hz]"
                self.psse.psspy.bus_frequency_channel([-1, element[Bus.number]], plot_name)

                plot_name = element[DynamicSim.elm_name] + "_v[p.u.]"
                self.psse.psspy.voltage_channel([-1, -1, -1, element[Bus.number]], plot_name)

            elif elm_type == DynamicSim.gen:
                type_ = element[Gen.type_]
                if type_ not in ["Solar", "Eolica"]:
                    plot_name = element[DynamicSim.elm_name] + "_Angle[deg]"
                    self.psse.psspy.machine_array_channel(
                        [-1, 1, element[Gen.bus]], str(element[Gen.id_]), plot_name
                    )
                plot_name = element[DynamicSim.elm_name] + "_Pelec[pu]"
                self.psse.psspy.machine_array_channel(
                    [-1, 2, element[Gen.bus]], str(element[Gen.id_]), plot_name
                )
                plot_name = element[DynamicSim.elm_name] + "_Qelec[pu]"
                self.psse.psspy.machine_array_channel(
                    [-1, 3, element[Gen.bus]], str(element[Gen.id_]), plot_name
                )

            elif elm_type == DynamicSim.load:
                plot_name = element[DynamicSim.elm_name] + "_Pload[pu]"
                self.psse.psspy.load_array_channel(
                    [-1, 1, element[Load.bus]], str(element[Load.id_]), plot_name
                )

            elif elm_type == DynamicSim.line or elm_type == DynamicSim.tr2:
                if element[Line.from_] in [6811, 6820, 6821, 6816]:
                    plot_name_1 = element[DynamicSim.elm_name] + "_"
                    plot_name_2 = element[DynamicSim.elm_name] + "_Q[MVar]"
                    plot_name_2 = plot_name_2[4:]
                    self.psse.psspy.branch_p_and_q_channel(
                        [-1, -1, -1, element[Line.to], element[Line.from_]],
                        str(element[Line.id_]),
                        [plot_name_1, plot_name_2],
                    )
                else:
                    plot_name = element[DynamicSim.elm_name] + "_P[MW]"
                    self.psse.psspy.branch_p_channel(
                        [-1, -1, -1, element[Line.to], element[Line.from_]],
                        str(element[Line.id_]),
                        plot_name,
                    )

            elif elm_type == DynamicSim.tr3:
                plot_name = element[DynamicSim.elm_name] + "_P[MW]"
                self.psse.psspy.three_wnd_p_channel(
                    [
                        -1,
                        -1,
                        -1,
                        element[Tr3.from_],
                        element[Tr3.to],
                        element[Tr3.last],
                    ],
                    str(element[Tr3.id_]),
                    plot_name,
                )

        for i, gen in enumerate(self.gens_panama):
            gen_name = str(gen.get(Gen.name, "")).strip()
            gen_id = str(gen.get(Gen.id_, "")).strip()
            type_ = gen.get(Gen.type_, "")

            plot_name = f"G{i + 1:03d}_{gen_name}({gen_id})_Pelec[pu]"
            self.psse.psspy.machine_array_channel([-1, 2, gen[Gen.bus]], gen_id, plot_name)

        for i, load in enumerate(self.loads_panama):
            load_name = str(load.get(Load.name, "")).strip()
            load_id = str(load.get(Load.id_, "")).strip()

            plot_name = f"P{i + 1:03d}_{load_name}({load_id})_Pload[pu]"
            self.psse.psspy.load_array_channel([-1, 1, load[Load.bus]], load_id, plot_name)

        return

    def get_data_from_out_file(self, ouput_path, fault):

        outfile = self.psse.dyntools.CHNF(ouput_path)

        __, chanid_dict, chandata_dict = outfile.get_data()

        results = {}
        for key, value in chanid_dict.items():
            data = chandata_dict[key]
            results[value] = data

        self.results[fault[DynamicSim.elm_name]] = results

        return

    @staticmethod
    def _build_name(prefix: str, names: list, sep: str, suffix: str, max_len: int = 24) -> str:
        """Construye el nombre del elemento truncando las partes variables si supera max_len."""
        full = prefix + sep.join(names) + suffix
        if len(full) <= max_len:
            return full
        available = max_len - len(prefix) - len(suffix) - len(sep) * (len(names) - 1)
        if available <= 0:
            return full[:max_len]
        total_len = sum(len(n) for n in names)
        truncated = [n[: max(1, round(available * len(n) / total_len))] for n in names]
        return prefix + sep.join(truncated) + suffix

    @staticmethod
    def _get_row_value(row, key) -> str:
        """Obtiene un valor escalar desde una fila aunque existan columnas duplicadas."""
        value = row[key]
        if isinstance(value, pd.Series):
            value = value.iloc[0]
        return "" if pd.isna(value) else str(value).strip()

    def get_element_in_db(self, data) -> dict:
        """
        Obtiene el diccionario que representa el elemento de los dataframes consutruidos en self.circuit
        arg:
            data: dict con los datos del elemento a buscar en la base de datos
        returns:
            dict con los datos del elemento encontrado en la base de datos
        """
        # type: (dict) -> dict

        # Obtener elemento de la base de datos
        element_type = data[DynamicSim.type_elm]

        if element_type == DynamicSim.line:
            elm_df = self.circuit.lines[
                (self.circuit.lines[Line.from_] == data[Line.from_])
                & (self.circuit.lines[Line.to] == data[Line.to])
                & (
                    self.circuit.lines[Line.id_].astype(str).str.strip()
                    == str(data[Line.id_]).strip()
                )
            ].copy()
            elm_df.loc[:, DynamicSim.elm_name] = elm_df.apply(
                lambda r: self._build_name(
                    "LN ",
                    [
                        self._get_row_value(r, Line.from_name),
                        self._get_row_value(r, Line.to_name),
                    ],
                    "-",
                    f"({self._get_row_value(r, Line.id_)})",
                ),
                axis=1,
            )

        elif element_type == DynamicSim.tr2:
            elm_df = self.circuit.tr2[
                (self.circuit.tr2[Tr2.from_] == data[Tr2.from_])
                & (self.circuit.tr2[Tr2.to] == data[Tr2.to])
                & (self.circuit.tr2[Tr2.id_].astype(str).str.strip() == str(data[Tr2.id_]).strip())
            ].copy()
            elm_df.loc[:, DynamicSim.elm_name] = elm_df.apply(
                lambda r: self._build_name(
                    "TR2 ",
                    [
                        self._get_row_value(r, Tr2.from_name),
                        self._get_row_value(r, Tr2.to_name),
                    ],
                    "-",
                    f"({self._get_row_value(r, Tr2.id_)})",
                ),
                axis=1,
            )

        elif element_type == DynamicSim.tr3:
            elm_df = self.circuit.tr3[
                (self.circuit.tr3[Tr3.from_] == data[Tr3.from_])
                & (self.circuit.tr3[Tr3.to] == data[Tr3.to])
                & (self.circuit.tr3[Tr3.last] == data[Tr3.last])
                & (
                    self.circuit.tr3[Tr3.name].astype(str).str.strip()
                    == str(data[Tr3.name]).strip()
                )
                & (self.circuit.tr3[Tr3.id_].astype(str).str.strip() == str(data[Tr3.id_]).strip())
            ].copy()
            elm_df.loc[:, DynamicSim.elm_name] = elm_df.apply(
                lambda r: self._build_name(
                    "TR3 ",
                    [
                        self._get_row_value(r, Tr3.from_name),
                        self._get_row_value(r, Tr3.to_name),
                        self._get_row_value(r, Tr3.last_name),
                    ],
                    "-",
                    f"({self._get_row_value(r, Tr3.id_)})",
                ),
                axis=1,
            )

        elif element_type == DynamicSim.gen:
            elm_df = self.circuit.generators[
                (self.circuit.generators[Gen.bus] == data[Gen.bus])
                & (
                    self.circuit.generators[Gen.id_].astype(str).str.strip()
                    == str(data[Gen.id_]).strip()
                )
            ].copy()
            elm_df.loc[:, DynamicSim.elm_name] = elm_df.apply(
                lambda r: self._build_name(
                    "GEN ",
                    [self._get_row_value(r, Gen.name)],
                    "",
                    f"({self._get_row_value(r, Gen.id_)})",
                ),
                axis=1,
            )

        elif element_type == DynamicSim.load:
            elm_df = self.circuit.loads[
                (self.circuit.loads[Load.bus] == data[Load.bus])
                & (self.circuit.loads[Load.id_] == (data[Load.id_]))
            ].copy()

            elm_df.loc[:, DynamicSim.elm_name] = elm_df.apply(
                lambda r: self._build_name(
                    "LOAD ",
                    [self._get_row_value(r, Load.name)],
                    "",
                    f"({self._get_row_value(r, Load.id_)})",
                ),
                axis=1,
            )

        elif element_type == DynamicSim.bus:
            elm_df = self.circuit.buses[self.circuit.buses[Bus.number] == data[Bus.number]].copy()
            elm_df.loc[:, DynamicSim.elm_name] = elm_df.apply(
                lambda r: self._build_name("BUS ", [self._get_row_value(r, Bus.name)], "", ""),
                axis=1,
            )

        if elm_df.empty:
            raise Exception("The element {} does not exist in the database".format(data))

        elm_dict = elm_df.to_dict(orient="records")[0]  # type:ignore
        elm_dict[DynamicSim.type_elm] = element_type

        return elm_dict

    def setup_top_elements(self, n_top=5, test=False):
        """Agrega los generadores con mayor generación a contingencias y monitoreo, y las cargas con mayor demanda a monitoreo."""
        self.circuit.add_gen_types()

        panama_gens = self.circuit.generators[
            (self.circuit.generators[Gen.area] == Countries.PA)
            & (self.circuit.generators[Gen.status] == 1)
            & (self.circuit.generators[Gen.bus] < 100000)
        ]

        panama_loads = self.circuit.loads[
            (self.circuit.loads[Load.area] == Countries.PA) & (self.circuit.loads[Load.status] == 1)
        ]

        top_gens = panama_gens.nlargest(n_top, Gen.p_gen)
        for position, idx in enumerate(reversed(top_gens.index)):
            gen_dict = top_gens.loc[idx].to_dict()
            gen_dict[DynamicSim.type_elm] = DynamicSim.gen
            if not test and position < 3:
                self.contingencies.insert(0, gen_dict)
            self.elements_to_plot.insert(0, gen_dict)

        top_loads = panama_loads.nlargest(10, Load.p_load)
        for idx in reversed(top_loads.index):
            load_dict = top_loads.loc[idx].to_dict()
            load_dict[DynamicSim.type_elm] = DynamicSim.load
            self.elements_to_plot.insert(0, load_dict)

        return

    def agg_all_gens_and_demands(self, max_gens=None, max_loads=None):
        panama_gens = self.circuit.generators[
            (self.circuit.generators[Gen.area] == Countries.PA)
            & (self.circuit.generators[Gen.status] == 1)
        ]

        panama_loads = self.circuit.loads[
            (self.circuit.loads[Load.area] == Countries.PA) & (self.circuit.loads[Load.status] == 1)
        ]

        if max_gens is not None:
            panama_gens = panama_gens.iloc[:max_gens]

        if max_loads is not None:
            panama_loads = panama_loads.iloc[:max_loads]

        for idx in panama_gens.index:
            gen_dict = panama_gens.loc[idx].to_dict()
            gen_dict[DynamicSim.type_elm] = DynamicSim.gen
            self.gens_panama.append(gen_dict)

        for idx in panama_loads.index:
            load_dict = panama_loads.loc[idx].to_dict()
            load_dict[DynamicSim.type_elm] = DynamicSim.load
            self.loads_panama.append(load_dict)

        return

    def export_results_to_excel(self, excel_ouput_path):

        with pd.ExcelWriter(excel_ouput_path) as writer:
            for key, value in self.results.items():
                df = pd.DataFrame(value)
                df.to_excel(writer, sheet_name=key, index=False)

        return

    def export_cont_or_mont_to_excel(self, db_path, info, excel_name="contingencies"):
        """Exporta las contingencias realizadas a un Excel con hojas por tipo de elemento"""

        # Agrupar contingencias por tipo
        elements_by_type = {
            "Generadores": [],
            "Lineas": [],
            "Transformadores_2D": [],
            "Transformadores_3D": [],
            "Cargas": [],
            "Buses": [],
        }

        for contingency in info:
            type_ = contingency[DynamicSim.type_elm]

            if type_ == DynamicSim.gen:
                elements_by_type["Generadores"].append(contingency)
            elif type_ == DynamicSim.line:
                elements_by_type["Lineas"].append(contingency)
            elif type_ == DynamicSim.tr2:
                elements_by_type["Transformadores_2D"].append(contingency)
            elif type_ == DynamicSim.tr3:
                elements_by_type["Transformadores_3D"].append(contingency)
            elif type_ == DynamicSim.load:
                elements_by_type["Cargas"].append(contingency)
            elif type_ == DynamicSim.bus:
                elements_by_type["Buses"].append(contingency)

        # Crear archivo Excel
        excel_path = db_path.replace(".sav", "_{}.xlsx".format(excel_name))

        with pd.ExcelWriter(excel_path) as writer:
            for sheet_name, data in elements_by_type.items():
                if data:  # Solo crear hoja si hay datos
                    df = pd.DataFrame(data)
                    df.to_excel(writer, sheet_name=sheet_name, index=False)

        return excel_path
