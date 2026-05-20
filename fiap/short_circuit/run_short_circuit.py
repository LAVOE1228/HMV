# -*- coding: utf-8 -*-
import os
import pandas as pd

from psse.api import Psse, Circuit
from config import settings
from models import *
from utils import get_type_file_recursive, filter_by_match, create_folder, ExcelFormatter

from psse.electrical_simulations.short_circuit import ShortCircuitAnalysis


def get_scr_levels(buses, subsystem_filter, years=None, demands=None):
    # Bases de datos a ejecutar
    all_db_files = get_type_file_recursive(settings.DB_DIRECTORY, ["sav", "raw"])
    db_files = filter_by_match(all_db_files, years, demands)

    # # Incializar PSSE
    psse = Psse(is_open_psse=True)
    circuit = Circuit(psse)

    results = pd.DataFrame()
    results_sc_levels = pd.DataFrame()

    original_buses = [i for i in buses]

    for db in db_files:
        psse.files_manager.load(db)
        circuit.load_json_data()

        added_buses = []
        for bus in original_buses:
            bus_data = circuit.buses_dict[bus]
            bus_data[Bus.number] = bus
            bus_data[Bus.area] = circuit.area_name_to_number[bus_data[Bus.area]]
            bus_data[Bus.zone] = circuit.zone_name_to_number[bus_data[Bus.zone]]
            bus_data[Bus.owner] = circuit.owner_name_to_number[bus_data[Bus.owner]]

            added_buses.extend(create_bus_115(psse, bus_data, 115))

        buses += added_buses

        db_name = os.path.basename(db).replace(".raw", "").replace(".sav", "")
        db_name = db_name.replace(".sav", "")
        output_dir = os.path.join(settings.SCR_DIRECTORY, db_name)
        create_folder(output_dir)
        output_path = os.path.join(output_dir, db_name + ".sav")
        psse.files_manager.save(output_path)

        # Cargar el archivo de sequencia
        # psse.files_manager.load_sequence(settings.SEQ_FILE_PATH)

        circuit.load_json_data()
        short_circuit_analysis = ShortCircuitAnalysis(psse, circuit, subsystem_filter)
        short_circuit_analysis.run_short_circuit(output_path, reCreate=True)

        short_circuit_results = pd.read_excel(
            short_circuit_analysis.output_path,
            sheet_name=ExcelColumns.bus,
        )

        """Para cualquier tipo"""
        # short_circuit_results = results_sc_levels
        # results = pd.concat([results, short_circuit_results], ignore_index=True)
        results_sc_levels = pd.concat([results_sc_levels, short_circuit_results], ignore_index=True)

        """Para FIIAP"""
        short_circuit_results = short_circuit_results[short_circuit_results[Bus.number].isin(buses)]

        circuit.add_gen_types()
        gen_db = circuit.generators
        gen_db = gen_db[
            (gen_db[Gen.area] == Countries.PA)
            & (gen_db[Gen.status] == 1)
            & (gen_db[Gen.type_].isin(["Solar", "Eolica"]))
        ]

        gen_groups = gen_db.groupby([Gen.etesa_bus], as_index=False).agg({Gen.p_gen: "sum"})
        gen_groups.rename(columns={Gen.etesa_bus: Gen.bus}, inplace=True)  # type:ignore
        gen_groups[Gen.bus] = gen_groups[Gen.bus].astype(int)

        merge_scr_renewable = pd.merge(
            short_circuit_results,
            gen_groups,
            how="left",
            on=Gen.bus,
        )

        merge_scr_renewable[Gen.p_gen].fillna(0, inplace=True)
        merge_scr_renewable[Bus.scr] = merge_scr_renewable.apply(get_scr, axis=1)
        merge_scr_renewable[Bus.max_power_scr] = merge_scr_renewable.apply(
            get_max_power_scr, axis=1
        )

        results = pd.concat([results, merge_scr_renewable], ignore_index=True)

    # quitar las columnas innecesarias
    results.drop(
        [
            Bus.sc_1ph,
            Bus.sc_1ph_mw,
            Bus.sc_3ph,
            Bus.type_,
            Bus.sc_limit,
        ],
        axis=1,
        inplace=True,
    )

    output_path = os.path.join(settings.SCR_DIRECTORY, "SCR_Levels.xlsx")
    ef = ExcelFormatter(output_path)
    ef.add_sheet(
        results,
        sheet_name="SCR_Levels",
        float_cols=[Bus.scr, Bus.max_power_scr],
        number_cols=[ExcelColumns.year],
    )
    ef.add_sheet(
        results_sc_levels,
        sheet_name="SC_Levels",
        float_cols=[Bus.sc_3ph_mw],
        number_cols=[ExcelColumns.year],
    )
    ef.save()

    return


def get_scr(row):
    if row[Gen.p_gen] > 0:
        power = row[Gen.p_gen]
    else:
        power = 1  # Evitar división por cero
    return row[Bus.sc_3ph_mw] / power


def get_max_power_scr(row):
    return (row[Bus.sc_3ph_mw] - 5 * row[Gen.p_gen]) / 5


def create_bus_115(psse, bus, new_voltage, old_voltage="230"):
    # type: (Psse, dict, float, str) -> list

    new_bus = bus[Bus.number] + 1000
    new_name = bus[Bus.name].replace(old_voltage, str(new_voltage))

    psse.psspy.bus_data_3(
        new_bus,
        [1, bus[Bus.area], bus[Bus.zone], bus[Bus.owner]],
        [new_voltage, 1.0, 0.0, 1.1, 0.9, 1.1, 0.9],
        new_name,
    )

    psse.psspy.two_winding_data_4(
        new_bus,
        bus[Bus.number],
        "1",
        [1, new_bus, 1, 0, 0, 0, 33, 0, new_bus, 0, 1, 0, 1, 1, 1],
        [
            0.0,
            0.01,
            100.0,
            1.0,
            0.0,
            0.0,
            1.0,
            0.0,
            0.0,
            0.0,
            0.0,
            1.0,
            1.0,
            1.0,
            1.0,
            0.0,
            0.0,
            1.1,
            0.9,
            1.1,
            0.9,
            0.0,
            0.0,
            0.0,
        ],
        ["", ""],
    )

    if new_voltage <= 34.5:
        return [new_bus, new_bus - 1000]

    else:
        new_bus = {
            Bus.number: new_bus,
            Bus.name: new_name,
            Bus.area: bus[Bus.area],
            Bus.zone: bus[Bus.zone],
            Bus.owner: bus[Bus.owner],
        }

        return create_bus_115(psse, new_bus, 34.5, "115")
