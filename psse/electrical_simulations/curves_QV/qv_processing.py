# -*- coding: utf-8 -*-
import sys
import pandas as pd

from psse.api import Psse, Circuit
from models import Contingency, Bus, Line, Tr3, Gen, ElementType
from utils import load_lz4, str_to_number, decode_df_utf8


class CurvesQVProcessing:

    def __init__(self, qv_results_path, subsystem_filter):
        # type: (str, dict) -> None
        self.qv_lz4_results_path = qv_results_path

        self.owners = []
        for _, value in subsystem_filter.items():
            self.owners.extend(value.get("owner", []))

        self.psse = Psse(is_open_psse=True)
        self.circuit = Circuit(self.psse, load_data=True)
        self.buses_dict = self.circuit.buses_dict

        return

    def export_results(self, excel_path, data_results=None, method="step-full"):
        if data_results is None:
            data_results = load_lz4(self.qv_lz4_results_path)

        metadata = data_results["metadata"]  # type: ignore
        results_by_contingency = data_results["contingency"]  # type: ignore

        bus_gens = metadata["mgenbus"]  # type: ignore
        bus_mon = metadata["mvbuslabel"]  # type: ignore
        qvbus = self._parse_bus_names([metadata["qvbus"]])[Bus.number][0]  # type: ignore
        qvbus = int(qvbus)

        for cont in results_by_contingency:
            results_by_contingency[cont]["metadata"] = self.circuit.parse_contingency_name(cont)  # type: ignore

        convergence_results = self.convergence_results_df(results_by_contingency)  # type: ignore
        convergence_results.insert(0, Bus.number, qvbus)
        convergence_results.insert(1, Bus.name, self.buses_dict[qvbus][Bus.name])
        convergence_results.insert(2, Bus.vnom, self.buses_dict[qvbus][Bus.vnom])

        # volts_results = self.volts_df(buses_monit_string, results_by_contingency, "volts")
        convergence_to_analyze = convergence_results[Contingency.name].tolist()
        gen_results = self.extract_gen_volts_data(
            bus_gens,
            results_by_contingency,
            "mgenmvar",
            convergence_to_analyze,
        )
        gen_results = gen_results[gen_results[Bus.number] == qvbus]

        gen_results[Contingency.name] = gen_results[Contingency.name].apply(
            lambda x: self.circuit.parse_contingency_name(x, dict_=False)
        )

        # Asegurar espectro completo de tensiones (0.8 a 1.1 pu, paso 0.01)
        full_volts = [round(0.8 + i * 0.01, 2) for i in range(31)]
        for v in full_volts:
            if v not in gen_results.columns:
                gen_results[v] = float("nan")

        columns = gen_results.columns.tolist()
        col_str = [i for i in columns if isinstance(i, str)]
        col_volts = [i for i in columns if isinstance(i, float)]
        col_volts.sort()

        gen_results = decode_df_utf8(gen_results) if sys.version_info[0] < 3 else gen_results
        gen_results = gen_results[col_str + col_volts]
        convg_rst = convergence_results
        convg_rst = decode_df_utf8(convg_rst) if sys.version_info[0] < 3 else convg_rst
        convg_rst.insert(7, Contingency.method, method)

        with pd.ExcelWriter(excel_path) as writer:
            gen_results.to_excel(writer, sheet_name="Reactivos", index=False)
            convg_rst.to_excel(writer, sheet_name="Convergencia", index=False)

        return

    def extract_gen_volts_data(self, buses, results_by_contingency, key, contingency_names):
        base = self._parse_bus_names(buses)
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

            # if cont not in contingency_names:
            #     continue

            set_point_volts = [round(v, 2) for v in res["vsetpoint"]]
            df_volts = pd.DataFrame(list(zip(*res[key])), columns=set_point_volts)

            df = base.copy()
            df.insert(0, Contingency.name, cont)
            df_concat = pd.concat([df, df_volts], axis=1)
            frames.append(df_concat)

        df = pd.concat(frames, ignore_index=True)
        df.insert(1, Bus.area, df[Bus.number].map(lambda x: self.buses_dict[x][Bus.area]))

        return df

    def _get_owner_and_is_gen(self, contingency):
        # type: (dict) -> tuple
        """
        Identify the network element type (Line, Tr2, or Tr3) from the contingency
        metadata dict, return its owner name and whether any of its buses belongs
        to a generator. Bus order in the contingency name may differ from the
        dataframe, so all matches are order-independent.
        """
        from_ = contingency[Line.from_]
        to = contingency[Line.to]
        last = contingency[Line.last]
        id_ = str(contingency[Line.id_]).strip()

        def id_match(df, col):
            return df[col].astype(str).str.strip() == id_

        def buses_2_match(df):
            # Order-independent match for 2-bus elements
            return (
                ((df[Line.from_] == from_) & (df[Line.to] == to))
                | ((df[Line.from_] == to) & (df[Line.to] == from_))
            ) & id_match(df, Line.id_)

        def buses_3_match(df):
            # Order-independent match for 3-bus elements: every column
            # must be one of the three known buses (they are always distinct)
            bus_set = [from_, to, last]
            return (
                df[Tr3.from_].isin(bus_set)
                & df[Tr3.to].isin(bus_set)
                & df[Tr3.last].isin(bus_set)
                & id_match(df, Tr3.id_)
            )

        owner = ""
        element_type = ""
        buses = {from_, to}

        if last:
            # Three-winding transformer
            buses.add(last)
            match_df = self.circuit.tr3[buses_3_match(self.circuit.tr3)]
            if not match_df.empty:
                owner = match_df[Bus.owner].iloc[0]
                element_type = ElementType.TR3
        else:
            # Try transmission line first
            match_df = self.circuit.lines[buses_2_match(self.circuit.lines)]
            if not match_df.empty:
                owner = match_df[Bus.owner].iloc[0]
                element_type = ElementType.LINE
            else:
                # Fall back to two-winding transformer
                match_df = self.circuit.tr2[buses_2_match(self.circuit.tr2)]
                if not match_df.empty:
                    owner = match_df[Bus.owner].iloc[0]
                    element_type = ElementType.TR2

        gen_buses = set(self.circuit.generators[Gen.bus].tolist())
        is_generator = bool(buses & gen_buses)

        return owner, element_type, is_generator

    def convergence_results_df(self, results_by_contingency):
        # type: (dict) -> pd.DataFrame
        values = []
        for cont, res in results_by_contingency.items():
            contingency = res["metadata"]
            convergence_status = True if "Met convergence tolerances" in res["cnvcond"] else False
            area = self.buses_dict[contingency[Line.from_]].get(Bus.area, "")
            owner, element_type, is_generator = self._get_owner_and_is_gen(contingency)

            data_dict = {
                Contingency.alias: self.circuit.parse_contingency_name(cont, dict_=False),
                Contingency.name: cont,
                Bus.area: area,
                Bus.owner: owner,
                Contingency.type: element_type,
                Contingency.is_generator: is_generator,
                Contingency.status: convergence_status,
            }
            data_dict.update(contingency)
            values.append(data_dict)

        return pd.DataFrame(values)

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
