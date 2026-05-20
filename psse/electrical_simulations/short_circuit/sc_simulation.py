# coding=utf-8
import math
import os

import pandas as pd

from config import settings
from utils import ExcelFormatter
from psse.api import Psse, Circuit
from models import Bus, MetadataFileName, ExcelColumns
from .sc_processing import create_report


class ShortCircuitAnalysis:

    def __init__(self, psse, circuit, subsystem_filter):
        # type: (Psse, Circuit, dict) -> None
        self.psse = psse
        self.buses = circuit.buses
        self.owners = []
        for _, value in subsystem_filter.items():
            owner_values = value.get("owner", [])
            owner_values = [circuit.owner_number_to_name[o] for o in owner_values]
            self.owners.extend(owner_values)

    def run_short_circuit(self, db_path, reCreate=False):
        # type: (str, bool) -> None
        self.metadata = MetadataFileName(db_path)
        self.output_path = db_path.replace(".sav", "_sc.xlsx")
        self.output_path_txt = db_path.replace(".sav", "_sc.txt")

        if os.path.exists(self.output_path) and not reCreate:
            return

        self.psse.psspy.short_circuit_units(1)
        self.psse.psspy.short_circuit_coordinates(1)

        flt3ph = 1
        fltlg = 1

        results = self.psse.pssarrays.ascc_currents(
            sid=0,
            all=1,
            flt3ph=flt3ph,
            fltlg=fltlg,
        )

        df = create_report(
            self.psse,
            results,
            rptfile=self.output_path_txt,
            flt3ph=flt3ph,
            fltlg=fltlg,
        )
        lg_fault_currents = df[df["type"] == "LG"]
        lg_three_phase_fault_currents = df[df["type"] == "3PH"]

        results_sc_pd = self.add_fault_currents_to_bus(
            self.buses,
            lg_fault_currents,
            Bus.sc_1ph,
            Bus.sc_1ph_mw,
        )
        results_sc_pd = self.add_fault_currents_to_bus(
            results_sc_pd,
            lg_three_phase_fault_currents,
            Bus.sc_3ph,
            Bus.sc_3ph_mw,
        )

        # filter by area which is a list
        if self.owners:
            results_sc_pd = results_sc_pd[results_sc_pd[Bus.owner].isin(self.owners)]

        self.export_results(self.output_path, results_sc_pd)

        return

    def export_results(self, file_directory, results):
        maximum_level_sc = pd.read_excel(settings.MERIT_ORDER_PATH, sheet_name="Corto")
        maximum_level_sc = maximum_level_sc[[Bus.number, Bus.sc_limit]]

        results = results.merge(maximum_level_sc, on=Bus.number, how="left")
        results = results.sort_values(by=Bus.vnom, ascending=False)
        results = self.metadata.add_excel_metadata(results)

        ef = ExcelFormatter(file_directory)
        ef.add_sheet(results, ExcelColumns.bus, number_cols=[ExcelColumns.year])
        ef.save()

        return

    def add_fault_currents_to_bus(self, bus_df, df, currente_name, power_name):

        df = df.rename(columns={"bus": Bus.number})
        df = df.set_index(Bus.number)

        fault_currents = df["ia"]

        results_sc_pd = bus_df.merge(
            fault_currents.to_frame(), how="left", left_on="Bus", right_index=True
        )

        results_sc_pd[currente_name] = results_sc_pd["ia"] / 1000
        results_sc_pd = results_sc_pd.drop(columns=["ia"])

        results_sc_pd[power_name] = (
            results_sc_pd[currente_name] * results_sc_pd[Bus.vnom] * math.sqrt(3)
        )

        return results_sc_pd
