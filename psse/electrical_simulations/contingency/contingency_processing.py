# -*- coding: utf-8 -*-
import os
import pandas as pd

from psse.api import Circuit, Psse
from models import Contingency, Line, Bus, Countries
from utils import save_lz4, load_lz4, str_to_number, ExcelFormatter


class ContingencyProcessing:

    def __init__(self, contingency_result_path, export_all=False, subsystem_filter=None):
        # type: (str, bool, dict|None) -> None
        self.contingency_result_path = contingency_result_path
        self.output_path = self.contingency_result_path.replace(".mpk.lz4", "_process.mpk.lz4")
        self.export_all = export_all
        self.excel_path = self.contingency_result_path.replace(".mpk.lz4", "_process.xlsx")

        self.psse = Psse(is_open_psse=True)
        self.circuit = Circuit(self.psse, load_data=True)
        self.buses_dict = self.circuit.buses_dict
        self.owner_to_name = self.circuit.owner_number_to_name

        self.owners_of_interest = []
        if subsystem_filter:
            for filter_data in subsystem_filter.values():
                self.owners_of_interest.extend(filter_data.get("owner", []))

        return

    def export_results(self, reCreate=True, delete=True, current_project={}, only_analyze=False):
        if not reCreate and os.path.exists(self.output_path):
            return

        if current_project == {}:
            contingency_file = load_lz4(self.contingency_result_path)
        else:
            contingency_file = current_project

        metadata = contingency_file["metadata"]  # type: ignore
        results_by_contingency = contingency_file["contingency"]  # type: ignore

        branch_names = metadata["melement"]  # type: ignore
        rating_a = metadata["rating"]["a"]  # type: ignore
        rating_c = metadata["rating"]["c"]  # type: ignore
        bus_names = metadata["mvbuslabel"]  # type: ignore

        for cont in results_by_contingency:
            results_by_contingency[cont]["metadata"] = self.circuit.parse_contingency_name(cont)  # type: ignore

        convergence_results = self.convergence_results_df(results_by_contingency)  # type: ignore

        branch_results = self.branch_results_df(
            branch_names,  # type: ignore
            results_by_contingency,  # type: ignore
            rating_a,  # type: ignore
            rating_c,  # type: ignore
        )

        bus_results = (
            self.bus_results_df(bus_names, results_by_contingency)  # type: ignore
            if not only_analyze
            else pd.DataFrame()
        )

        branch_results = self._rename_contingency(branch_results)
        bus_results = self._rename_contingency(bus_results)
        convergence_results = self._rename_contingency(convergence_results)
        save_lz4(
            {
                "Branches": branch_results.to_dict(orient="records"),
                "Buses": bus_results.to_dict(orient="records"),
                "Convergence": convergence_results.to_dict(orient="records"),
            },
            self.output_path,
        )

        self.export_to_excel(branch_results, bus_results, convergence_results)

        if delete:
            os.remove(self.contingency_result_path)

        return

    def export_to_excel(self, branch_results, bus_results, convergence_results):
        # type: (pd.DataFrame, pd.DataFrame, pd.DataFrame) -> None
        ep = ExcelFormatter(self.excel_path)
        ep.add_sheet(
            branch_results,
            "Branches",
            float_cols=[
                Line.loading_mva,
                Line.loading_percent_c,
            ],
        )
        ep.add_sheet(bus_results, "Buses", float_cols=[Bus.vpu])
        ep.add_sheet(convergence_results, "Convergence")
        ep.save()

        return

    def branch_results_df(self, branch_names, results_by_contingency, rateA, rateC):
        # type: (list[str], dict, list[float], list[float]) -> pd.DataFrame

        base = self._parse_branch_names(branch_names, rateA, rateC)
        for column, type_ in zip(
            [Line.from_, Line.to, Line.from_kv, Line.to_kv, Line.id_],
            [int, int, float, float, int],
        ):
            base[column] = base[column].apply(str_to_number, column_type=type_)

        base.insert(0, Bus.area, base[Line.from_].map(lambda x: self.buses_dict[x][Bus.area]))
        base.insert(1, Line.owner, base.apply(self._set_owner_to_branches, axis=1))
        base.insert(2, Line.owner_name, base[Line.owner].map(lambda x: self.owner_to_name[x]))
        base.insert(3, Bus.zone, base[Line.from_].map(lambda x: self.buses_dict[x][Bus.zone]))

        frames = []  # type: list
        for cont, res in results_by_contingency.items():
            # Descartar contingencias que no convergen
            convergence_status = True if "Met convergence tolerances" in res["cnvcond"] else False
            if not convergence_status:
                continue

            df = base.copy()
            df.insert(0, Contingency.name, cont)
            df[Line.loading_mva] = res["mvaflow"]
            df[Line.loading_percent_c] = res["ampflow"] / df[Line.rate_c] * 100

            if self.owners_of_interest:
                # Mostrar todas las líneas del propietario sin filtrar por sobrecarga
                df = df[df[Line.owner].isin(self.owners_of_interest)].reset_index(drop=True)
            else:
                # Dejar solo las sobrecargas de las líneas
                df = self._limit_branch_by_loading(df, cont)

            frames.append(df)

        df = pd.concat(frames, ignore_index=True)

        return df

    def bus_results_df(self, bus_names, results_by_contingency):
        # type: (list[str], dict) -> pd.DataFrame
        base = self._parse_bus_names(bus_names)
        for column, type_ in zip([Bus.number, Bus.vnom], [int, float]):
            base[column] = base[column].apply(str_to_number, column_type=type_)

        frames = []

        base.insert(0, Bus.owner, base[Bus.number].map(lambda x: self.buses_dict[x][Bus.owner]))
        base.insert(1, Bus.zone, base[Bus.number].map(lambda x: self.buses_dict[x][Bus.zone]))

        for cont, res in results_by_contingency.items():
            # Descartar contingencias que no convergen
            convergence_status = True if "Met convergence tolerances" in res["cnvcond"] else False
            if not convergence_status:
                continue

            df = base.copy()
            df.insert(0, Contingency.name, cont)
            df[Bus.vpu] = res["volts"]
            df = self._limit_bus_by_voltage(df, cont)

            frames.append(df)

        df = pd.concat(frames, ignore_index=True)
        df.insert(1, Bus.area, df[Bus.number].map(lambda x: self.buses_dict[x][Bus.area]))

        return df

    def convergence_results_df(self, results_by_contingency):
        # type: (dict) -> pd.DataFrame
        values = []
        for cont, res in results_by_contingency.items():
            contingency = res["metadata"]
            convergence_status = True if "Met convergence tolerances" in res["cnvcond"] else False
            area = self.buses_dict[contingency[Line.from_]].get(Bus.area, "")
            data_dict = {
                Contingency.name: cont,
                Bus.area: area,
                Contingency.status: convergence_status,
            }
            data_dict.update(contingency)
            values.append(data_dict)

        return pd.DataFrame(values)

    def _parse_branch_names(self, raw_names, rateA, rateC):
        # type: (list[str], list[float], list[float]) -> pd.DataFrame
        _FIELD_SLICES = (
            slice(0, 6),
            slice(6, 23),
            slice(23, 29),
            slice(29, 36),
            slice(36, 53),
            slice(53, 59),
            slice(59, None),
        )
        parsed = [
            [name[s].strip() for s in _FIELD_SLICES] + [rateC[i]]
            for i, name in enumerate(raw_names)
        ]

        return pd.DataFrame(
            parsed,
            columns=[
                Line.from_,
                Line.from_name,
                Line.from_kv,
                Line.to,
                Line.to_name,
                Line.to_kv,
                Line.id_,
                Line.rate_c,
            ],
        )

    def _parse_bus_names(self, raw_names):
        # type: (list[str]) -> pd.DataFrame
        _FIELD_SLICES = (
            slice(0, 6),
            slice(6, 23),
            slice(23, 29),
        )
        parsed = [[name[s].strip() for s in _FIELD_SLICES] for name in raw_names]

        return pd.DataFrame(
            parsed,
            columns=[
                Bus.number,
                Bus.name,
                Bus.vnom,
            ],
        )

    def _limit_bus_by_voltage(self, df, contingency_name):
        # type: (pd.DataFrame, str) -> pd.DataFrame
        if self.export_all:
            return df

        df = df[df[Bus.vnom] > 110]
        df = df[df[Bus.vpu] > 0.1]

        # Límites de tensión según nivel de voltaje
        # 500 kV: 0.9 – 1.1 | Resto: 0.95 – 1.05 (base) / 0.93 – 1.07 (contingencia)
        is_500kv = df[Bus.vnom] > 230

        # if contingency_name == "BASE CASE":
        #     mask = ((~is_500kv) & ((df[Bus.vpu] < 0.95) | (df[Bus.vpu] > 1.05))) | (
        #         (is_500kv) & ((df[Bus.vpu] < 0.90) | (df[Bus.vpu] > 1.10))
        #     )
        # else:
        #     mask = ((~is_500kv) & ((df[Bus.vpu] < 0.93) | (df[Bus.vpu] > 1.07))) | (
        #         (is_500kv) & ((df[Bus.vpu] < 0.90) | (df[Bus.vpu] > 1.10))
        #     )
        # df = df[mask]

        return df

    def _limit_branch_by_loading(self, df, contingency_name):
        # type: (pd.DataFrame, str) -> pd.DataFrame
        if self.export_all:
            return df

        df = df[df[Line.loading_percent_c] != float("inf")]
        df = df[df[Line.loading_percent_c] > 100]

        return df

    def _rename_contingency(self, df):
        # type: (pd.DataFrame) -> pd.DataFrame
        """
        Rename the contingency name to a more readable format.
        """
        if df.empty:
            return df
        df[Contingency.name] = df[Contingency.name].apply(
            lambda x: self.circuit.parse_contingency_name(x, dict_=False)
        )
        return df

    def _set_owner_to_branches(self, row):
        if row[Line.to] == "3WNDTR":
            owner = self.psse.psspy.busint(row[Line.from_], "OWNER")
        else:
            owner = self.psse.psspy.brnint(
                row[Line.from_],
                row[Line.to],
                str(row[Line.id_]),
                "OWN1",
            )
        return owner[1]
