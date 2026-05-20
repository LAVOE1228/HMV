# *-* coding: utf-8 -*-
import itertools

import pandas as pd

from models import *
from psse.api import Psse

from psse.api import Psse
from psse.electrical_simulations.load_flow import LoadFlowAnalysis
from psse.electrical_simulations.curves_QV import CurveQvAnalysis
from utils import create_folder


class QvResultsAnalyzer:

    _OWNERS_OF_INTEREST = ["PA_ETESA", "PA_SPT"]

    def __init__(self, psse, db_path, results_file_path, dyr_file_path):
        # type: (Psse, str, str, str) -> None
        # Base de datos
        self.psse = psse
        self.db_path = db_path
        self.dyr_file_path = dyr_file_path
        self.results_original_file_path = results_file_path
        self.metadata = MetadataFileName(db_path)

        self.load_flow = LoadFlowAnalysis(psse)

        # Cargar los resultados de las curvas QV
        results = pd.ExcelFile(self.results_original_file_path)
        self.dir = os.path.dirname(self.results_original_file_path)
        self.reactives = results.parse("Reactivos")
        self.contingencies = results.parse("Convergencia")
        self.filter_by_owner_and_generator()
        self.critical_contingencies = self.get_critical_contingencies()

    def filter_by_owner_and_generator(self):
        """
        Keep only contingencies owned by PA_ETESA / PA_SPT or tied to a
        generator bus. Updates self.contingencies and self.reactives in place.
        """
        # Agregar donde owner sea nan
        mask = (
            self.contingencies[Bus.owner].isin(self._OWNERS_OF_INTEREST)
            | self.contingencies[Contingency.is_generator].astype(bool)
            | self.contingencies[Bus.owner].isna()
        )
        self.contingencies = self.contingencies[mask].copy()

        cont_names = set(self.contingencies[Contingency.alias])
        self.reactives = self.reactives[self.reactives[Contingency.name].isin(cont_names)].copy()

        return

    def get_critical_contingencies(self):
        # type: () -> pd.DataFrame
        """
        Return contingencies that meet any of:
          1. Did not converge (Converge == False).
          2. All Q values at V <= 1.0 pu are NaN across every row in reactives.
        """
        # Condition 1: did not converge
        not_converged_mask = ~self.contingencies[Contingency.status].astype(bool)

        # Condition 2: all Q values from column "1" backwards are NaN
        # Q columns start at index 7 (0-based); only consider those <= 1.0 pu
        q_cols = self.reactives.columns[7:].tolist()
        cols_le_1 = [f for f in q_cols if f <= 1.0]  # type: ignore[union-attr]

        if cols_le_1 and not self.reactives.empty:
            all_nan_mask = self.reactives[cols_le_1].isna().all(axis=1)
            all_nan_df = self.reactives[all_nan_mask]
            all_nan_set = set(zip(all_nan_df[Contingency.name], all_nan_df[Bus.number]))
        else:
            all_nan_set = set()

        empty_curve_mask = self.contingencies.apply(
            lambda row: (row[Contingency.alias], row[Bus.number]) in all_nan_set,
            axis=1,
        )

        # Condition 3: All Q values where the value in the colum 1.0 is greater than 300 Mvar
        col_1_mask = self.reactives[1.0] > 300  # type: ignore[union-attr]
        col_1_df = self.reactives[col_1_mask]
        col_1_set = set(zip(col_1_df[Contingency.name], col_1_df[Bus.number]))

        col_1_curve_mask = self.contingencies.apply(
            lambda row: (row[Contingency.alias], row[Bus.number]) in col_1_set,
            axis=1,
        )

        return self.contingencies[not_converged_mask | empty_curve_mask | col_1_curve_mask].copy()

    def apply_contingency(self, cont):
        # type: (pd.Series) -> None
        _i, _f, _s = self.psse._i, self.psse._f, self.psse._s

        tipo = cont[Contingency.type]
        circuit_id = str(cont[Line.id_])

        from_bus = cont[Line.from_]
        to_bus = cont[Line.to]
        last_bus = cont[Line.last]

        # Convert float bus numbers to int (PSSE expects integers)
        from_bus = int(from_bus) if pd.notna(from_bus) else None
        to_bus = int(to_bus) if pd.notna(to_bus) else None
        last_bus = int(last_bus) if pd.notna(last_bus) else None

        if tipo == ElementType.LINE:
            candidates = list(itertools.permutations([from_bus, to_bus]))
            for b1, b2 in candidates:
                ierr = self.psse.psspy.branch_chng_3(
                    b1, b2, circuit_id, [0] + [_i] * 5, [_f] * 12, [_f] * 12, _s
                )
                if ierr == 0 or ierr == -1:
                    break
            else:
                raise RuntimeError(
                    "branch_chng_3 failed for all bus permutations of contingency: {}_{} {} Error {}".format(
                        from_bus, to_bus, circuit_id, ierr
                    )
                )

        elif tipo == ElementType.TR2:
            candidates = list(itertools.permutations([from_bus, to_bus]))
            for b1, b2 in candidates:
                ierr, _ = self.psse.psspy.two_winding_chng_6(
                    b1, b2, circuit_id, [0] + [_i] * 15, [_f] * 21, [_f] * 12, _s, _s
                )
                if ierr == 0:
                    break
            else:
                raise RuntimeError(
                    "two_winding_chng_6 failed for all bus permutations of contingency: {}-{} {} Error {}".format(
                        from_bus, to_bus, circuit_id, ierr
                    )
                )

        elif tipo == ElementType.TR3:
            candidates = list(itertools.permutations([from_bus, to_bus, last_bus]))
            for b1, b2, b3 in candidates:
                ierr, _ = self.psse.psspy.three_wnd_imped_chng_4(
                    b1, b2, b3, circuit_id, [_i] * 7 + [0] + [_i] * 5, [_f] * 17, _s, _s
                )
                if ierr == 0:
                    break
            else:
                raise RuntimeError(
                    "three_wnd_imped_chng_4 failed for all bus permutations of contingency: {}_{}_{} {} Error {}".format(
                        from_bus, to_bus, last_bus, circuit_id, ierr
                    )
                )

        self.psse.psspy.tree(1, 0)
        self.psse.psspy.tree(2, 1)
        self.psse.psspy.tree(2, 1)

        return

    def run_not_converged_contingencies_qv(self):

        if self.critical_contingencies.empty:
            return

        new_dir = os.path.join(self.dir, "9999_NOTCONVERGED")
        self.new_path = os.path.join(new_dir, os.path.basename(self.db_path))
        self.results_file_path = self.new_path.replace(".sav", ".xlsx")

        # Si el archivo de resultados ya existe, no volver a correr las curvas QV
        if os.path.exists(self.results_file_path):
            results = pd.ExcelFile(self.results_file_path)
            reactives = results.parse("Reactivos")
            contingencies = results.parse("Convergencia")
            self._save_consolidated_results(reactives, contingencies)
            return

        create_folder(new_dir)
        self.psse.files_manager.load(self.db_path)
        self.psse.files_manager.save(self.new_path)

        curves_qv = CurveQvAnalysis(self.psse, {"X": {"area": [99]}}, self.dyr_file_path)
        curves_qv.auxiliary_files.create_auxiliary_files(new_dir, True, country=None)

        # Acumuladores propios (one_curve_result reinicia los del objeto en cada llamada)
        all_reactives = pd.DataFrame()
        all_convergencies = pd.DataFrame()

        for _, cont in self.critical_contingencies.iterrows():
            # Cargar la Base de datos
            self.psse.files_manager.load(self.new_path)

            # Aplicar la contingencia manualmente
            file_name = "{}_{}".format(cont[Bus.number], cont[Contingency.alias])
            file_name_path = os.path.join(new_dir, file_name)
            self.apply_contingency(cont)
            try:
                self.load_flow.run_with_inl_file(
                    curves_qv.auxiliary_files.inl_file_path, min_iterations=10, mismatch=0.5
                )
                curves_qv.one_curve_result(file_name_path, cont[Bus.number], dispatch_mode=0)

                # Guardar resultados
                cont[Contingency.status] = True
                cont[Contingency.method] = curves_qv.last_method
                curves_qv.results_reactives[Contingency.name] = cont[Contingency.alias]
                all_reactives = pd.concat(
                    [all_reactives, curves_qv.results_reactives], ignore_index=True
                )
                all_convergencies = pd.concat(
                    [all_convergencies, cont.to_frame().T], ignore_index=True
                )

            except Exception:
                # No convergió: registrar la fila en Convergencia con Converge=False
                cont[Contingency.status] = False
                cont[Contingency.method] = ""
                all_convergencies = pd.concat(
                    [all_convergencies, cont.to_frame().T], ignore_index=True
                )

        self._save_consolidated_results(all_reactives, all_convergencies)

        return

    def _save_consolidated_results(self, reactives_updated, convergencies_updated):
        # type: (pd.DataFrame, pd.DataFrame) -> None
        """
        1. Guarda un excel consolidado con los nuevos resultados en new_dir.
        2. Actualiza el excel original (results_file_path) reemplazando los
           registros de las contingencias re-ejecutadas en ambas hojas.
        """
        # ── 1. Excel consolidado de los nuevos resultados ──────────────────────
        col_float = [i for i in reactives_updated.columns if type(i) in [float, int]]
        col_str = [i for i in reactives_updated.columns if type(i) == str]
        col_float.sort()
        reactives_updated = reactives_updated[col_str + col_float]

        with pd.ExcelWriter(self.results_file_path) as writer:
            reactives_updated.to_excel(writer, sheet_name="Reactivos", index=False)
            convergencies_updated.to_excel(writer, sheet_name="Convergencia", index=False)

        # ── 2. Actualizar el excel original ────────────────────────────────────
        rerun_pairs = set(
            zip(convergencies_updated[Contingency.alias], convergencies_updated[Bus.number])
        )

        reactives_mask = self.reactives.apply(
            lambda row: (row[Contingency.name], row[Bus.number]) in rerun_pairs, axis=1
        )
        reactives = self.reactives[~reactives_mask]

        contingencies_mask = self.contingencies.apply(
            lambda row: (row[Contingency.alias], row[Bus.number]) in rerun_pairs, axis=1
        )
        contingencies = self.contingencies[~contingencies_mask]

        self.reactives = pd.concat([reactives, reactives_updated], ignore_index=True)
        self.contingencies = pd.concat([contingencies, convergencies_updated], ignore_index=True)

        with pd.ExcelWriter(self.results_original_file_path) as writer:
            self.reactives.to_excel(writer, sheet_name="Reactivos", index=False)
            self.contingencies.to_excel(writer, sheet_name="Convergencia", index=False)

        return
