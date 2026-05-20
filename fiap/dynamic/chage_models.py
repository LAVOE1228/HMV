import os
import warnings

from config import settings
from models import *
from psse import *
from psse.api import Psse
from utils import get_type_file_recursive, filter_by_match, create_folder


warnings.filterwarnings("ignore", module="pandas")


def change_dynamic_renewable_models(years, demands):
    # Bases de datos a ejecutar
    all_db_files = get_type_file_recursive(settings.DB_DIRECTORY, ["sav"])
    db_file = filter_by_match(all_db_files, years, demands)[0]

    # Incializar PSSE
    psse = Psse(is_open_psse=True)

    # Verificar si existe el archivo dinámico
    original_dyr_path = "./temp/00_bat/Dinamico PESIN2025-V3.dyr"

    if original_dyr_path and not os.path.exists(original_dyr_path):
        raise Exception("The dyr file does not exist")

    original_db_path = os.path.basename(db_file).replace(".sav", "")
    output_dir = os.path.join(settings.NEW_DYR_STABILITY_DIRECTORY)
    create_folder(output_dir)

    psse.files_manager.load(db_file)
    output_db_path = os.path.join(output_dir, original_db_path + ".sav")
    psse.files_manager.save(output_db_path)

    psse.psspy.dyre_new([1, 1, 1, 1], original_dyr_path, "", "", "")

    circuit = psse.circuit()
    circuit.add_gen_types()
    pan_generators = circuit.generators[circuit.generators[Gen.area] == Countries.PA]

    for _, gen in pan_generators.iterrows():

        bus_gen = circuit.buses_dict[gen[Gen.bus]]
        remote_bus = None

        if gen[Gen.type_] in ["Solar", "Eólica", "Eolica"]:
            tr2_connected = circuit.tr2[
                (circuit.tr2[Tr2.from_] == gen[Gen.bus]) | (circuit.tr2[Tr2.to] == gen[Gen.bus])
            ]

            if not tr2_connected.empty and bus_gen[Bus.vnom] < 30:
                from_bus = tr2_connected.iloc[0][Tr2.from_]
                to_bus = tr2_connected.iloc[0][Tr2.to]
                remote_bus = to_bus if from_bus == gen[Gen.bus] else from_bus

            elif bus_gen[Bus.vnom] >= 30:
                remote_bus = gen[Gen.bus]

            # if gen[Gen.p_max] < 100:
            # remote_bus = None

        if gen[Gen.type_] in ["Solar"]:
            add_solar_model(psse, gen[Gen.bus], gen[Gen.id_], remote_bus=remote_bus)

        elif gen[Gen.type_] == "Eólica" or gen[Gen.type_] == "Eolica":
            add_wind_model(psse, gen[Gen.bus], gen[Gen.id_], remote_bus=remote_bus)

        elif gen[Gen.bus] == 9999:  # Batería
            add_battery_model(psse, gen[Gen.bus], gen[Gen.id_], remote_bus=remote_bus)

    output_dyr_path = os.path.join(output_dir, "test.dyr")
    psse.psspy.dyda(0, 1, [2, 1, 0], 0, output_dyr_path)

    return


def add_solar_model(psse, bus, bus_id, remote_bus=None):
    # type: (Psse, int, str, None) -> None

    if bus in [6207, 6598, 6814, 6752, 6202]:
        params = [0.02, 3.0, 0.9, 0.5, 1.2, 1.3, 0.1, 0.01, -1.3, 0.02, 0.2, 999.0, -999.0, 0.9]
    else:
        params = [0.02, 10.0, 0.8, 0.79, 1.0, 2.0, 0.8, 0.0, -2.0, 0.02, 0.0, 2.0, -2.0, 0.9]

    psse.psspy.add_wind_model(bus, str(bus_id), 1, "REGCA1", 1, [1], [""], 14, params)
    psse.psspy.add_wind_model(
        bus,
        str(bus_id),
        2,
        "REECB1",
        5,
        [0, 0, 1, 0, 0],
        ["", "", "", "", ""],
        25,
        [
            0.9,
            1.17,
            0.02,
            0.0,
            0.0,
            2.0,
            1.0,
            -1.0,
            0.0,
            0.02,
            1.0,
            -1.0,
            1.2,
            -1.2,
            1.0,
            5.0,
            1.0,
            5.0,
            0.02,
            1.0,
            -1.0,
            1.0,
            -1.0,
            1.0,
            0.025,
        ],
    )
    if remote_bus is not None:
        psse.psspy.add_wind_model(
            bus,
            str(bus_id),
            7,
            "REPCA1",
            7,
            [0, 0, 0, 0, 0, 1, 1],
            ["", "1", "", "", "", "", ""],
            27,
            [
                0.02,
                1.0,
                0.8,
                0.0,
                0.1,
                0.0,
                0.0,
                0.0,
                0.0,
                0.1,
                -0.1,
                0.0,
                0.0,
                0.363,
                -0.363,
                1.0,
                0.8,
                0.02,
                0.0,
                0.0,
                10000.0,
                -10000.0,
                1.0,
                0.0,
                0.1,
                25.0,
                0.0,
            ],
        )

    return


def add_wind_model(psse, bus, bus_id, remote_bus=None):
    # type: (Psse, int, str, None) -> None

    if bus in [6463, 6473]:
        params = [0.02, 3.0, 0.9, 0.5, 1.23, 1.2, 0.1, 0.01, -1.3, 0.02, 0.5, 999.0, -999.0, 0.9]
    else:
        params = [0.02, 3.0, 0.9, 0.5, 1.23, 1.2, 0.1, 0.01, -1.3, 0.02, 0.2, 999.0, -999.0, 0.9]

    psse.psspy.add_wind_model(bus, str(bus_id), 1, "REGCA1", 1, [1], [""], 14, params)
    psse.psspy.add_wind_model(
        bus,
        bus_id,
        2,
        "REECA1",
        6,
        [0, 0, 1, 1, 0, 0],
        ["", "", "", "", "", ""],
        45,
        [
            -99.0,
            99.0,
            0.02,
            -0.05,
            0.05,
            0.0,
            1.05,
            -1.05,
            0.0,
            0.15,
            0.0,
            0.0,
            0.05,
            0.4359,
            -0.4359,
            1.1,
            0.9,
            0.0,
            0.41,
            1.0,
            60.0,
            0.0,
            0.02,
            99.0,
            -99.0,
            1.12,
            0.04,
            1.5,
            0.02,
            0.5,
            0.99,
            0.9,
            0.54,
            1.1,
            0.54,
            1.25,
            1.26,
            0.0,
            0.0,
            0.5,
            0.0,
            0.9,
            1.23,
            1.0,
            1.107,
        ],
    )
    if remote_bus is not None:
        psse.psspy.add_wind_model(
            bus,
            bus_id,
            7,
            "REPCTA1",
            7,
            [0, 0, 0, 0, 0, 1, 0],
            ["", "1", "", "", "", "", ""],
            27,
            [
                0.5,
                1.0,
                0.8,
                0.02,
                0.25,
                0.7,
                0.0,
                0.0,
                0.0037614,
                0.1,
                -0.1,
                0.0,
                0.0,
                0.4359,
                -0.4359,
                1.2,
                0.14,
                0.1,
                -0.000283,
                0.000283,
                999.0,
                -999.0,
                0.9,
                0.0,
                0.25,
                20.0,
                0.0,
            ],
        )
    psse.psspy.add_wind_model(bus, bus_id, 3, "WTDTA1", 0, [], [], 5, [3.19, 0.0, 0.01, 1.88, 1.5])
    psse.psspy.add_wind_model(
        bus,
        bus_id,
        4,
        "WTPTA1",
        0,
        [],
        [],
        10,
        [50.0, 200.0, 0.0, 0.0, 0.0, 0.3, 27.0, 0.0, 10.0, -10.0],
    )
    psse.psspy.add_wind_model(bus, bus_id, 5, "WTARA1", 0, [], [], 2, [0.007, 0.0])

    return


def add_battery_model(psse, bus, bus_id, remote_bus=None):
    # type(psse, int, str, int, str)

    psse.psspy.add_wind_model(
        bus,
        str(bus_id),
        1,
        "REGCA1",
        1,
        [1],
        [""],
        14,
        [0.02, 10.0, 0.8, 0.79, 1.0, 2.0, 0.8, 0.0, -2.0, 0.02, 0.0, 2.0, -2.0, 0.9],
    )
    psse.psspy.add_wind_model(
        bus,
        str(bus_id),
        2,
        "REECCU1",
        5,
        [0, 0, 1, 0, 1],
        ["", "", "", "", ""],
        45,
        [
            0.9,
            1.1,
            0.05,
            -0.01,
            0.1,
            2.0,
            0.12,
            -0.01,
            0.0,
            0.05,
            0.4331,
            -0.4331,
            1.1,
            0.9,
            1.0,
            1.0,
            0.9,
            100.0,
            0.1,
            99.0,
            -99.0,
            1.0,
            -1.0,
            1.2,
            0.2,
            0.45,
            0.1,
            0.47,
            0.8,
            0.895,
            0.8,
            0.91,
            1.0,
            0.45,
            0.1,
            0.47,
            0.8,
            0.895,
            0.8,
            0.91,
            1.0,
            0.1e06,
            0.8,
            1.0,
            0.0,
        ],
    )
    psse.psspy.add_wind_model(
        bus,
        str(bus_id),
        7,
        "REPCA1",
        7,
        [0, 0, 0, 0, 0, 1, 1],
        ["", "1", "", "", "", "", ""],
        27,
        [
            0.2,
            1.0,
            0.8,
            0.0,
            0.15,
            -1.0,
            0.0,
            0.0,
            0.0,
            999.0,
            -999.0,
            0.0,
            0.0,
            0.4331,
            -0.4331,
            4.0,
            0.8,
            0.25,
            -0.0005,
            0.0005,
            999.0,
            -999.0,
            1.0,
            -1.0,
            0.1,
            1000,
            1000,
        ],
    )

    return
