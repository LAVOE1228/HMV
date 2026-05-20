# coding=utf-8
import os
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd


class DynamicViolationsAnalyzer:
    def __init__(
        self,
        contingency_time=1.0,
        fault_start_time_s=1.0,
        fault_end_time_s=1.067,
        min_voltage_pu=0.8,
        max_voltage_dip_duration_s=0.5,
        min_grid_voltage_pu=0.85,
        max_grid_voltage_pu=1.20,
        frequency_nominal_hz=60.0,
        min_frequency_hz=58.0,
        max_frequency_hz=62.0,
        max_steady_loading_pct=110.0,
    ):
        # type: (float, float, float, float, float, float, float, float, float, float, float) -> None
        self.contingency_time = contingency_time
        self.fault_start_time_s = fault_start_time_s
        self.fault_end_time_s = fault_end_time_s
        self.min_voltage_pu = min_voltage_pu
        self.max_voltage_dip_duration_s = max_voltage_dip_duration_s
        self.min_grid_voltage_pu = min_grid_voltage_pu
        self.max_grid_voltage_pu = max_grid_voltage_pu
        self.frequency_nominal_hz = frequency_nominal_hz
        self.min_frequency_hz = min_frequency_hz
        self.max_frequency_hz = max_frequency_hz
        self.max_steady_loading_pct = max_steady_loading_pct

    def analyze(
        self,
        results_excel_path,
        contingencies_excel_path,
        monitoring_excel_path=None,
        output_excel_path=None,
    ):
        # type: (str, str, Optional[str], Optional[str]) -> str
        if not os.path.exists(results_excel_path):
            raise FileNotFoundError("No existe el archivo de resultados: {}".format(results_excel_path))

        if not os.path.exists(contingencies_excel_path):
            raise FileNotFoundError(
                "No existe el archivo de contingencias: {}".format(contingencies_excel_path)
            )

        if monitoring_excel_path is None:
            monitoring_excel_path = results_excel_path.replace(".xlsx", "_monitoring.xlsx")

        if not os.path.exists(monitoring_excel_path):
            raise FileNotFoundError(
                "No existe el archivo de monitoreo: {}".format(monitoring_excel_path)
            )

        if output_excel_path is None:
            output_excel_path = results_excel_path.replace(".xlsx", "_violations.xlsx")

        contingencies_df = self._read_all_sheets(contingencies_excel_path)
        monitoring_df = self._read_all_sheets(monitoring_excel_path)

        contingencies_lookup = self._build_lookup(contingencies_df, "name_element")
        monitoring_lookup = self._build_lookup(monitoring_df, "name_element")

        results_xls = pd.ExcelFile(results_excel_path)
        all_violations = []  # type: List[Dict[str, Any]]
        analyzed_contingencies = []  # type: List[str]

        for sheet_name in results_xls.sheet_names:
            fault_df = pd.read_excel(results_excel_path, sheet_name=sheet_name)
            if fault_df.empty:
                continue

            time_col = self._find_time_column(fault_df.columns)
            if time_col is None:
                continue

            analyzed_contingencies.append(str(sheet_name))

            time_values = pd.to_numeric(fault_df[time_col], errors="coerce").to_numpy(dtype=float)
            contingency_info = self._get_contingency_info(str(sheet_name), contingencies_lookup)

            all_violations.extend(
                self._check_voltage_dip_0_8(
                    sheet_name=str(sheet_name),
                    df=fault_df,
                    time_values=time_values,
                    contingency_info=contingency_info,
                )
            )
            all_violations.extend(
                self._check_grid_voltage_band_115_230(
                    sheet_name=str(sheet_name),
                    df=fault_df,
                    time_values=time_values,
                    contingency_info=contingency_info,
                    monitoring_lookup=monitoring_lookup,
                )
            )
            all_violations.extend(
                self._check_frequency_range(
                    sheet_name=str(sheet_name),
                    df=fault_df,
                    time_values=time_values,
                    contingency_info=contingency_info,
                )
            )
            all_violations.extend(
                self._check_damping(
                    sheet_name=str(sheet_name),
                    df=fault_df,
                    time_values=time_values,
                    contingency_info=contingency_info,
                )
            )
            all_violations.extend(
                self._check_steady_overload(
                    sheet_name=str(sheet_name),
                    df=fault_df,
                    time_values=time_values,
                    contingency_info=contingency_info,
                    monitoring_lookup=monitoring_lookup,
                )
            )

        violations_df = pd.DataFrame(all_violations)
        summary_df = self._build_summary(violations_df, analyzed_contingencies)
        settings_df = self._build_settings_table()

        if violations_df.empty:
            violations_df = pd.DataFrame(
                columns=[
                    "contingency",
                    "contingency_type",
                    "rule_id",
                    "rule_description",
                    "element",
                    "signal",
                    "observed",
                    "limit",
                    "start_s",
                    "end_s",
                    "duration_s",
                    "details",
                ]
            )

        with pd.ExcelWriter(output_excel_path) as writer:
            violations_df.to_excel(writer, sheet_name="violations", index=False)
            summary_df.to_excel(writer, sheet_name="summary", index=False)
            settings_df.to_excel(writer, sheet_name="settings", index=False)

        return output_excel_path

    def _check_voltage_dip_0_8(self, sheet_name, df, time_values, contingency_info):
        # type: (str, pd.DataFrame, np.ndarray, Dict[str, Any]) -> List[Dict[str, Any]]
        violations = []
        in_fault_mask = self._in_fault_window(time_values)

        for col in df.columns:
            element_name, unit = self._split_signal_column(col)
            if unit != "V[P.U.]":
                continue
            if not element_name.startswith("BUS "):
                continue

            values = pd.to_numeric(df[col], errors="coerce").to_numpy(dtype=float)
            condition = values < self.min_voltage_pu
            condition[in_fault_mask] = False

            start_t, end_t, max_duration = self._max_contiguous_duration(
                time_values, condition, self.contingency_time
            )

            if max_duration > self.max_voltage_dip_duration_s:
                eval_mask = (
                    (time_values >= self.contingency_time)
                    & (~in_fault_mask)
                    & np.isfinite(values)
                )
                min_v = self._safe_nanmin(values[eval_mask])
                violations.append(
                    self._build_row(
                        contingency=sheet_name,
                        contingency_info=contingency_info,
                        rule_id="R1_VOLTAGE_0.8PU_500MS",
                        rule_description=(
                            "Ninguna barra debe permanecer por debajo de 0.8 pu por mas de 500 ms"
                        ),
                        element=element_name,
                        signal=str(col),
                        observed="Vmin={:.4f} pu".format(min_v),
                        limit="V >= 0.8 pu y duracion <= 0.5 s",
                        start_s=start_t,
                        end_s=end_t,
                        duration_s=max_duration,
                        details=(
                            "Tramo continuo por debajo de 0.8 pu "
                            "(excluyendo ventana de falla {:.3f}-{:.3f} s)".format(
                                self.fault_start_time_s, self.fault_end_time_s
                            )
                        ),
                    )
                )

        return violations

    def _check_grid_voltage_band_115_230(
        self,
        sheet_name,
        df,
        time_values,
        contingency_info,
        monitoring_lookup,
    ):
        # type: (str, pd.DataFrame, np.ndarray, Dict[str, Any], Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]
        violations = []
        window_end = self.contingency_time + 60.0
        in_fault_mask = self._in_fault_window(time_values)

        for col in df.columns:
            element_name, unit = self._split_signal_column(col)
            if unit != "V[P.U.]":
                continue
            if not element_name.startswith("BUS "):
                continue

            metadata = monitoring_lookup.get(self._norm_name(element_name), {})
            vnom = self._safe_float(metadata.get("Vnom KV"))
            if np.isnan(vnom):
                continue

            if not (abs(vnom - 115.0) < 1e-3 or abs(vnom - 230.0) < 1e-3):
                continue

            values = pd.to_numeric(df[col], errors="coerce").to_numpy(dtype=float)
            valid_window = (time_values >= self.contingency_time) & (time_values <= window_end)
            valid_window = valid_window & (~in_fault_mask)
            valid_window = valid_window & np.isfinite(values) & np.isfinite(time_values)
            if not np.any(valid_window):
                continue

            local_values = values[valid_window]
            min_v = self._safe_nanmin(local_values)
            max_v = self._safe_nanmax(local_values)
            out_of_range = (local_values < self.min_grid_voltage_pu) | (
                local_values > self.max_grid_voltage_pu
            )

            if np.any(out_of_range):
                times_local = time_values[valid_window]
                t0 = float(times_local[np.where(out_of_range)[0][0]])
                t1 = float(times_local[np.where(out_of_range)[0][-1]])
                available_window_s = float(times_local[-1] - times_local[0]) if len(times_local) > 1 else 0.0

                violations.append(
                    self._build_row(
                        contingency=sheet_name,
                        contingency_info=contingency_info,
                        rule_id="R2_VOLTAGE_115_230_BAND",
                        rule_description=(
                            "Barras de 115/230 kV deben permanecer entre 0.85 y 1.20 pu "
                            "durante un minuto despues de la contingencia"
                        ),
                        element=element_name,
                        signal=str(col),
                        observed="Vmin={:.4f} pu, Vmax={:.4f} pu".format(min_v, max_v),
                        limit="0.85 pu <= V <= 1.20 pu",
                        start_s=t0,
                        end_s=t1,
                        duration_s=float(t1 - t0),
                        details=(
                            "Ventana evaluada: {:.2f} s (objetivo: 60.00 s), "
                            "excluyendo falla {:.3f}-{:.3f} s".format(
                                available_window_s, self.fault_start_time_s, self.fault_end_time_s
                            )
                        ),
                    )
                )

        return violations

    def _check_frequency_range(self, sheet_name, df, time_values, contingency_info):
        # type: (str, pd.DataFrame, np.ndarray, Dict[str, Any]) -> List[Dict[str, Any]]
        violations = []
        for col in df.columns:
            element_name, unit = self._split_signal_column(col)
            if unit != "F[HZ]":
                continue

            raw_values = pd.to_numeric(df[col], errors="coerce").to_numpy(dtype=float)
            hz_values = self._to_hz(raw_values)

            post_mask = (
                (time_values >= self.contingency_time)
                & np.isfinite(time_values)
                & np.isfinite(hz_values)
            )
            if not np.any(post_mask):
                continue

            local = hz_values[post_mask]
            min_f = self._safe_nanmin(local)
            max_f = self._safe_nanmax(local)

            if min_f < self.min_frequency_hz or max_f > self.max_frequency_hz:
                violations.append(
                    self._build_row(
                        contingency=sheet_name,
                        contingency_info=contingency_info,
                        rule_id="R4_FREQUENCY_RANGE",
                        rule_description="La frecuencia debe permanecer entre 58 Hz y 62 Hz",
                        element=element_name,
                        signal=str(col),
                        observed="Fmin={:.4f} Hz, Fmax={:.4f} Hz".format(min_f, max_f),
                        limit="58 Hz <= F <= 62 Hz",
                        start_s=float(time_values[post_mask][0]),
                        end_s=float(time_values[post_mask][-1]),
                        duration_s=float(time_values[post_mask][-1] - time_values[post_mask][0]),
                        details="Canal convertido a Hz con factor nominal de 60 Hz",
                    )
                )

        return violations

    def _check_damping(self, sheet_name, df, time_values, contingency_info):
        # type: (str, pd.DataFrame, np.ndarray, Dict[str, Any]) -> List[Dict[str, Any]]
        violations = []
        valid_units = {"ANGLE[DEG]", "P[MW]", "V[P.U.]"}

        for col in df.columns:
            element_name, unit = self._split_signal_column(col)
            if unit not in valid_units:
                continue

            values = pd.to_numeric(df[col], errors="coerce").to_numpy(dtype=float)
            is_damped, amp_early, amp_late = self._is_signal_damped(time_values, values, unit)
            if is_damped is None or is_damped:
                continue

            violations.append(
                self._build_row(
                    contingency=sheet_name,
                    contingency_info=contingency_info,
                    rule_id="R3_DAMPING",
                    rule_description=(
                        "Oscilaciones de angulo de rotor, potencia y tension deben ser amortiguadas"
                    ),
                    element=element_name,
                    signal=str(col),
                    observed="Amp inicio={:.6f}, Amp final={:.6f}".format(amp_early, amp_late),
                    limit="Amp final debe decaer respecto a la inicial",
                    start_s=self.contingency_time,
                    end_s=float(np.nanmax(time_values)) if np.isfinite(np.nanmax(time_values)) else np.nan,
                    duration_s=float(np.nanmax(time_values) - self.contingency_time)
                    if np.isfinite(np.nanmax(time_values))
                    else np.nan,
                    details="Regla heuristica: posible oscilacion no amortiguada",
                )
            )

        return violations

    def _check_steady_overload(
        self,
        sheet_name,
        df,
        time_values,
        contingency_info,
        monitoring_lookup,
    ):
        # type: (str, pd.DataFrame, np.ndarray, Dict[str, Any], Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]
        violations = []

        for col in df.columns:
            element_name, unit = self._split_signal_column(col)
            if unit != "P[MW]":
                continue

            metadata = monitoring_lookup.get(self._norm_name(element_name), {})
            if not metadata:
                continue

            type_element = str(metadata.get("type_element", "")).upper()
            if ("LINEA" not in type_element) and ("TRANSFORMADOR BI" not in type_element) and (
                "TRANSFORMADOR TRI" not in type_element
            ):
                continue

            rate_c = self._safe_float(metadata.get("Rating C MW"))
            rate_a = self._safe_float(metadata.get("Rating A MW"))

            if np.isfinite(rate_c) and rate_c > 0:
                rate_limit = rate_c
                rate_source = "Rating C MW"
            elif np.isfinite(rate_a) and rate_a > 0:
                rate_limit = rate_a
                rate_source = "Rating A MW"
            else:
                continue

            values = pd.to_numeric(df[col], errors="coerce").to_numpy(dtype=float)
            post_mask = (
                (time_values >= self.contingency_time)
                & np.isfinite(time_values)
                & np.isfinite(values)
            )
            if not np.any(post_mask):
                continue

            time_post = time_values[post_mask]
            values_post = np.abs(values[post_mask])
            steady_values = self._steady_state_values(time_post, values_post)
            if steady_values.size == 0:
                continue

            steady_mw = float(np.nanmean(steady_values))
            loading_pct = 100.0 * steady_mw / rate_limit

            if loading_pct > self.max_steady_loading_pct:
                violations.append(
                    self._build_row(
                        contingency=sheet_name,
                        contingency_info=contingency_info,
                        rule_id="R5_STEADY_OVERLOAD",
                        rule_description=(
                            "Sobrecarga en lineas y transformadores no debe ser mayor al 110% "
                            "en estado estacionario"
                        ),
                        element=element_name,
                        signal=str(col),
                        observed="Carga estable={:.3f} MW ({:.2f}%)".format(steady_mw, loading_pct),
                        limit="Carga <= 110% de {}".format(rate_source),
                        start_s=float(time_post[-1]) if len(time_post) > 0 else np.nan,
                        end_s=float(time_post[-1]) if len(time_post) > 0 else np.nan,
                        duration_s=0.0,
                        details="Limite usado: {:.3f} MW ({})".format(rate_limit, rate_source),
                    )
                )

        return violations

    def _is_signal_damped(self, time_values, values, unit):
        # type: (np.ndarray, np.ndarray, str) -> Tuple[Optional[bool], float, float]
        mask = (
            (time_values >= self.contingency_time)
            & np.isfinite(time_values)
            & np.isfinite(values)
        )
        if np.sum(mask) < 20:
            return None, np.nan, np.nan

        t = time_values[mask]
        y = values[mask]

        if len(t) < 20:
            return None, np.nan, np.nan

        observation_window = float(t[-1] - t[0])
        if observation_window < 2.0:
            return None, np.nan, np.nan

        tail_n = max(5, int(0.1 * len(y)))
        steady_ref = float(np.nanmedian(y[-tail_n:]))
        dev = np.abs(y - steady_ref)

        local_window_s = min(5.0, max(2.0, observation_window * 0.25))
        early_mask = t <= (t[0] + local_window_s)
        late_mask = t >= (t[-1] - local_window_s)
        if not np.any(early_mask) or not np.any(late_mask):
            return None, np.nan, np.nan

        amp_early = float(np.nanmax(dev[early_mask]))
        amp_late = float(np.nanmax(dev[late_mask]))
        tolerance = self._damping_tolerance(unit, y)

        if amp_early <= tolerance:
            return True, amp_early, amp_late

        damped = amp_late <= max(tolerance, 0.70 * amp_early)
        return damped, amp_early, amp_late

    def _damping_tolerance(self, unit, signal_values):
        # type: (str, np.ndarray) -> float
        if unit == "ANGLE[DEG]":
            return 1.0
        if unit == "V[P.U.]":
            return 0.01
        if unit == "P[MW]":
            abs_max = self._safe_nanmax(np.abs(signal_values))
            return max(5.0, abs_max * 0.01)
        return 0.0

    def _steady_state_values(self, time_values, values):
        # type: (np.ndarray, np.ndarray) -> np.ndarray
        if len(time_values) < 3:
            return np.array([], dtype=float)

        span = float(time_values[-1] - time_values[0])
        steady_window_s = min(1.0, max(0.2, span * 0.2))
        mask = time_values >= (time_values[-1] - steady_window_s)
        return values[mask]

    def _max_contiguous_duration(self, time_values, condition_mask, start_time):
        # type: (np.ndarray, np.ndarray, float) -> Tuple[float, float, float]
        valid = (
            (time_values >= start_time)
            & np.isfinite(time_values)
            & np.asarray(condition_mask, dtype=bool)
        )

        idx = np.where(valid)[0]
        if len(idx) == 0:
            return np.nan, np.nan, 0.0

        split_points = np.where(np.diff(idx) > 1)[0]
        starts = np.insert(idx[split_points + 1], 0, idx[0])
        ends = np.append(idx[split_points], idx[-1])

        best_duration = 0.0
        best_start = np.nan
        best_end = np.nan

        for s, e in zip(starts, ends):
            duration = float(time_values[e] - time_values[s])
            if duration > best_duration:
                best_duration = duration
                best_start = float(time_values[s])
                best_end = float(time_values[e])

        return best_start, best_end, best_duration

    def _to_hz(self, signal_values):
        # type: (np.ndarray) -> np.ndarray
        valid = signal_values[np.isfinite(signal_values)]
        if len(valid) == 0:
            return signal_values
        median_abs = float(np.nanmedian(np.abs(valid)))
        if median_abs < 5.0:
            return (1.0 + signal_values) * self.frequency_nominal_hz
        return signal_values

    def _in_fault_window(self, time_values):
        # type: (np.ndarray) -> np.ndarray
        return (
            np.isfinite(time_values)
            & (time_values >= self.fault_start_time_s)
            & (time_values <= self.fault_end_time_s)
        )

    def _build_lookup(self, df, key_col):
        # type: (pd.DataFrame, str) -> Dict[str, Dict[str, Any]]
        lookup = {}  # type: Dict[str, Dict[str, Any]]
        if df.empty or key_col not in df.columns:
            return lookup

        for _, row in df.iterrows():
            key = self._norm_name(row.get(key_col))
            if not key:
                continue
            lookup[key] = row.to_dict()
        return lookup

    def _get_contingency_info(self, sheet_name, contingencies_lookup):
        # type: (str, Dict[str, Dict[str, Any]]) -> Dict[str, Any]
        key = self._norm_name(sheet_name)
        if key in contingencies_lookup:
            return contingencies_lookup[key]

        for k, value in contingencies_lookup.items():
            if k.startswith(key) or key.startswith(k):
                return value

        return {}

    def _read_all_sheets(self, excel_path):
        # type: (str) -> pd.DataFrame
        xls = pd.ExcelFile(excel_path)
        all_df = []

        for sheet_name in xls.sheet_names:
            df = pd.read_excel(excel_path, sheet_name=sheet_name)
            if df.empty:
                continue
            df = df.copy()
            df["source_sheet"] = sheet_name
            all_df.append(df)

        if not all_df:
            return pd.DataFrame()

        return pd.concat(all_df, ignore_index=True, sort=False)

    def _find_time_column(self, columns):
        # type: (Any) -> Optional[str]
        for col in columns:
            if str(col).strip().upper().startswith("TIME"):
                return str(col)
        return None

    def _split_signal_column(self, column_name):
        # type: (Any) -> Tuple[str, str]
        text = str(column_name).strip()
        if "_" not in text:
            return text, ""
        element_name, unit = text.rsplit("_", 1)
        return element_name.strip(), unit.strip().upper()

    def _norm_name(self, value):
        # type: (Any) -> str
        if value is None:
            return ""
        text = str(value).strip().upper()
        return " ".join(text.split())

    @staticmethod
    def _safe_float(value):
        # type: (Any) -> float
        try:
            if value is None or (isinstance(value, str) and value.strip() == ""):
                return np.nan
            return float(value)
        except (TypeError, ValueError):
            return np.nan

    @staticmethod
    def _safe_nanmin(values):
        # type: (np.ndarray) -> float
        if values.size == 0 or not np.any(np.isfinite(values)):
            return np.nan
        return float(np.nanmin(values))

    @staticmethod
    def _safe_nanmax(values):
        # type: (np.ndarray) -> float
        if values.size == 0 or not np.any(np.isfinite(values)):
            return np.nan
        return float(np.nanmax(values))

    @staticmethod
    def _build_row(
        contingency,
        contingency_info,
        rule_id,
        rule_description,
        element,
        signal,
        observed,
        limit,
        start_s,
        end_s,
        duration_s,
        details,
    ):
        # type: (str, Dict[str, Any], str, str, str, str, str, str, float, float, float, str) -> Dict[str, Any]
        return {
            "contingency": contingency,
            "contingency_type": contingency_info.get("type_element", ""),
            "rule_id": rule_id,
            "rule_description": rule_description,
            "element": element,
            "signal": signal,
            "observed": observed,
            "limit": limit,
            "start_s": start_s,
            "end_s": end_s,
            "duration_s": duration_s,
            "details": details,
        }

    def _build_summary(self, violations_df, contingencies):
        # type: (pd.DataFrame, List[str]) -> pd.DataFrame
        base = pd.DataFrame({"contingency": contingencies}).drop_duplicates()
        if violations_df.empty:
            base["total_violations"] = 0
            return base

        count_by_rule = (
            violations_df.groupby(["contingency", "rule_id"])
            .size()
            .unstack(fill_value=0)
            .reset_index()
        )
        summary = base.merge(count_by_rule, on="contingency", how="left").fillna(0)

        rule_cols = [c for c in summary.columns if c != "contingency"]
        for col in rule_cols:
            summary[col] = summary[col].astype(int)
        summary["total_violations"] = summary[rule_cols].sum(axis=1).astype(int)

        return summary

    def _build_settings_table(self):
        # type: () -> pd.DataFrame
        return pd.DataFrame(
            [
                {"parameter": "contingency_time_s", "value": self.contingency_time},
                {"parameter": "fault_start_time_s", "value": self.fault_start_time_s},
                {"parameter": "fault_end_time_s", "value": self.fault_end_time_s},
                {"parameter": "voltage_min_pu_rule1", "value": self.min_voltage_pu},
                {
                    "parameter": "voltage_max_duration_s_rule1",
                    "value": self.max_voltage_dip_duration_s,
                },
                {"parameter": "voltage_min_pu_rule2", "value": self.min_grid_voltage_pu},
                {"parameter": "voltage_max_pu_rule2", "value": self.max_grid_voltage_pu},
                {"parameter": "frequency_min_hz_rule4", "value": self.min_frequency_hz},
                {"parameter": "frequency_max_hz_rule4", "value": self.max_frequency_hz},
                {
                    "parameter": "max_steady_loading_pct_rule5",
                    "value": self.max_steady_loading_pct,
                },
            ]
        )


if __name__ == "__main__":
    results_path = (
        r"C:\Users\juano\OneDrive - PHC SERVICIOS INTEGRADOS\Escritorio\Juan Camilo"
        r"\00_proyectos\09_FIIAP\00_codigos\max_power_psse\temp\02_LP\00_output"
        r"\04_stability\2038CA_ModMax_Sec\2038CA_ModMax_Sec.xlsx"
    )
    contingencies_path = (
        r"C:\Users\juano\OneDrive - PHC SERVICIOS INTEGRADOS\Escritorio\Juan Camilo"
        r"\00_proyectos\09_FIIAP\00_codigos\max_power_psse\temp\02_LP\00_output"
        r"\04_stability\2038CA_ModMax_Sec\2038CA_ModMax_Sec_contingencies.xlsx"
    )
    monitoring_path = (
        r"C:\Users\juano\OneDrive - PHC SERVICIOS INTEGRADOS\Escritorio\Juan Camilo"
        r"\00_proyectos\09_FIIAP\00_codigos\max_power_psse\temp\02_LP\00_output"
        r"\04_stability\2038CA_ModMax_Sec\2038CA_ModMax_Sec_monitoring.xlsx"
    )

    analyzer = DynamicViolationsAnalyzer()
    output = analyzer.analyze(
        results_excel_path=results_path,
        contingencies_excel_path=contingencies_path,
        monitoring_excel_path=monitoring_path,
    )
    print("Reporte de violaciones generado en:", output)
