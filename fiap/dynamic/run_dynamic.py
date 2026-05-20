import os
import warnings
from math import acos, tan

from config import settings
from models import *
from psse import *
from psse.api import Psse
from psse.electrical_simulations.load_flow import LoadFlowAnalysis
from psse.electrical_simulations.dynamic import (
    DynamicSimulation,
    PlotCurvesDynamic,
    PlotCurvesByUnit,
    DynamicViolationsAnalyzer,
)
from utils import get_type_file_recursive, filter_by_match, create_folder


warnings.filterwarnings("ignore", module="pandas")


def get_dynamic_data(dynamic_data, years, demands):
    # Bases de datos a ejecutar
    all_db_files = get_type_file_recursive(settings.DB_DIRECTORY, ["sav"])
    db_files = filter_by_match(all_db_files, years, demands)

    # Incializar PSSE
    psse = Psse(is_open_psse=True)

    # Verificar si existe el archivo dinámico
    original_dyr_path = r"C:\Users\juano\OneDrive - PHC SERVICIOS INTEGRADOS\Escritorio\Juan Camilo\00_proyectos\09_FIIAP\00_codigos\max_power_psse\temp\02_LP\01_output_sin_exportar\04_stability\2038CA_ModMax_Sec_01_CostaNorte_227MW\2038CA_ModMax_Sec.dyr"

    if original_dyr_path and not os.path.exists(original_dyr_path):
        raise Exception("The dyr file does not exist")

    test = dynamic_data.get("test", False)
    deep_fault = dynamic_data.get("deep_fault", False)

    for db in db_files:
        # Cargar la base de datos
        db_name = os.path.basename(db).replace(".sav", "")
        output_dir = os.path.join(settings.STABILITY_DIRECTORY, db_name)
        create_folder(output_dir)

        psse.files_manager.load(db)
        new_output_db_path = os.path.join(output_dir, db_name + ".sav")
        change_dynamic_renewable_control_mode(psse, new_output_db_path)
        # delete_synchronous_compensator(psse)
        psse.files_manager.save(new_output_db_path)

        # Cargar el archivo dinámico
        psse.psspy.dyre_new([1, 1, 1, 1], original_dyr_path, "", "", "")
        new_output_dyr_path = os.path.join(output_dir, db_name + ".dyr")
        psse.psspy.dyda(0, 1, [2, 1, 0], 0, new_output_dyr_path)

        # Dynamic Stability Analysis
        simulation_dyn = DynamicSimulation(
            psse,
            new_output_dyr_path,
            deep_fault,
            dynamic_data["contingencies"],
            dynamic_data["elements_to_plot"],
        )
        simulation_dyn.dynamic_analysis(new_output_db_path, test=test)

        # Plot curves by unit
        curves_by_unit = PlotCurvesByUnit()
        curves_by_unit.export_interactive_report(
            new_output_db_path.replace(".sav", ".xlsx"), db_name
        )

        # Analyze dynamic violations
        # analyzer = DynamicViolationsAnalyzer()
        # analyzer.analyze(
        #     new_output_db_path.replace(".sav", ".xlsx"),
        #     new_output_db_path.replace(".sav", "_contingencies.xlsx"),
        #     new_output_db_path.replace(".sav", "_monitoring.xlsx"),
        # )

    return


def change_dynamic_renewable_control_mode(psse, output_dir):
    # type: (Psse, str) -> None
    circuit = psse.circuit()

    for _, gen in circuit.generators.iterrows():
        if gen[Gen.wmod] == 0:
            continue

        # q_max será igual a la Pmax
        qmax = gen[Gen.p_max] * tan(acos(0.95))
        qmax = max(qmax, gen[Gen.q_max])
        # qmax = gen[Gen.q_max]

        psse.psspy.machine_chng_2(
            gen[Gen.bus],
            str(gen[Gen.id_]),
            [psse._i] * 5 + [1],
            [psse._f] * 2 + [qmax, -qmax] + [psse._f] * 13,
        )

        try:
            LoadFlowAnalysis(psse).run(min_iterations=1)
        except Exception as e:
            pass

    return


def delete_synchronous_compensator(psse):
    # type: (Psse) -> None

    # COMPENSACION SINCRONA - comentado para no hacer cambios en la red
    # psse.psspy.purgmac(6885, r"""1""")
    # psse.psspy.purgmac(6843, r"""1""")
    # psse.psspy.purgbrn(6843, 6844, r"""1""")
    # psse.psspy.bsysinit(1)
    # psse.psspy.bsyso(1, 6843)
    # psse.psspy.extr(1, 0, [0, 0])
    # LoadFlowAnalysis(psse).run(min_iterations=10)

    # psse.psspy.machine_chng_2(
    #     106281, r"""99""", [psse._i] * 6, [psse._f] * 8 + [9999] + [psse._f] * 7
    # )
    # psse.psspy.machine_chng_2(
    #     106104, r"""99""", [psse._i] * 6, [psse._f] * 8 + [9999] + [psse._f] * 7
    # )

    return
