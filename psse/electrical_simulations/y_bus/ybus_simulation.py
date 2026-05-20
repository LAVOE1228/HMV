# -*- coding: utf-8 -*-
import os

import numpy as np
import pandas as pd
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from psse.api import Psse, Circuit


class YBusAnalyzer:
    """
    Procesa un archivo de matriz Y en texto plano para calcular distancias eléctricas
    y rankings de influencia de generadores sobre buses de interés.
    """

    def __init__(self, psse, output_directory, slack_bus=14319):  # type: (Psse, str, int) -> None
        # Crear el archivo de ou
        output_path = os.path.join(output_directory, "y_matrix.txt")
        psse.psspy.output_y_matrix(0, 1, 1, 0, output_path)

        self.y_df, self.zero_impedance = self._parse_y_matrix(output_path)

        # 2) Fusionar buses de impedancia cero y guardar rep_map
        self.rep_map = self._apply_zero_impedance()

        # 3) Construir Ybus simétrico
        self.Ybus, self.buses, self.bus_to_idx = self._build_ybus()

        # 4) Construir bus_to_idx_full que incluye todos los buses originales
        self.bus_to_idx_full = {bus: self.bus_to_idx[rep] for bus, rep in self.rep_map.items()}

        # 5) Calcular Zbus reducido en la componente del slack
        self.Z_red, self.slack_red_idx = self._compute_zbus(slack_bus)

    def _parse_y_matrix(self, path):
        entries, zeros = [], []
        in_zero = False
        with open(path, "r") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                if line.upper().startswith("ZERO IMPEDANCE"):
                    in_zero = True
                    continue
                if not in_zero:
                    parts = [p.strip() for p in line.split(",")]
                    if len(parts) >= 4:
                        entries.append(
                            {
                                "bus_i": int(parts[0]),
                                "bus_j": int(parts[1]),
                                "real": float(parts[2]),
                                "imag": float(parts[3]),
                            }
                        )
                else:
                    nums = [p.strip() for p in line.split(",") if p.strip()]
                    if nums:
                        zeros.append([int(n) for n in nums])
        return pd.DataFrame(entries), zeros

    def _apply_zero_impedance(self):
        """
        Fusiona en un mismo nodo todos los buses conectados por impedancia cero.
        Devuelve un diccionario rep_map: cada bus original → representante final.
        """
        # Lista de todos los buses que aparecen en datos o en los grupos ZERO
        buses_all = set(self.y_df.bus_i) | set(self.y_df.bus_j)
        for grp in self.zero_impedance:
            buses_all.update(grp)

        # Union-Find para agrupar
        parent = {}

        def find(x):
            parent.setdefault(x, x)
            if parent[x] != x:
                parent[x] = find(parent[x])
            return parent[x]

        def union(a, b):
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[rb] = ra

        # Unir cada grupo de impedancia cero
        for grp in self.zero_impedance:
            base = grp[0]
            for bus in grp[1:]:
                union(base, bus)

        # Construir el mapa final
        rep_map = {}
        for bus in buses_all:
            rep_map[bus] = find(bus)

        # Aplicar el mapeo en el dataframe y reagrupar admitancias
        self.y_df["bus_i"] = self.y_df.bus_i.map(rep_map)
        self.y_df["bus_j"] = self.y_df.bus_j.map(rep_map)
        self.y_df = self.y_df.groupby(["bus_i", "bus_j"], as_index=False).agg(
            {"real": "sum", "imag": "sum"}
        )

        return rep_map

    def _build_ybus(self):
        """
        Simetriza y arma la Ybus en formato CSR.
        """
        # 1) Duplicar off-diagonales para simetría
        df_sym = pd.concat(
            [self.y_df, self.y_df.rename(columns={"bus_i": "bus_j", "bus_j": "bus_i"})],
            ignore_index=True,
            sort=False,
        )

        df_sym = df_sym.groupby(["bus_i", "bus_j"], as_index=False).agg(
            {"real": "sum", "imag": "sum"}
        )

        # 2) Índices de fila/columna
        buses = np.unique(np.concatenate([df_sym.bus_i.values, df_sym.bus_j.values]))
        bus_to_idx = {bus: i for i, bus in enumerate(buses)}
        rows = [bus_to_idx[b] for b in df_sym.bus_i]
        cols = [bus_to_idx[b] for b in df_sym.bus_j]
        data = df_sym.real.values + 1j * df_sym.imag.values

        # 3) Ensamblar CSR
        Ybus = coo_matrix((data, (rows, cols)), shape=(len(buses), len(buses))).tocsr()
        return Ybus, buses, bus_to_idx

    def _compute_zbus(self, slack_bus):
        """
        Kron-reduce e invierte sólo la componente conectada que contiene el slack.
        """
        # El índice global del slack (tras colapsar impedancias cero)
        slack_rep = self.rep_map[slack_bus]
        slack_idx = self.bus_to_idx[slack_rep]

        # Detectar componentes conectadas
        n_comp, labels = connected_components(self.Ybus, directed=False)
        comp_label = labels[slack_idx]

        # Tomar sólo los nodos de la componente del slack
        nodes = np.where(labels == comp_label)[0]
        local_slack = np.where(nodes == slack_idx)[0][0]

        # Extraer la submatriz y remover slack
        Ysub = self.Ybus[nodes][:, nodes].toarray()
        mask = np.arange(Ysub.shape[0]) != local_slack
        Ysub = Ysub[mask][:, mask]

        # Invertir (ya no es singular)
        Z_red = np.linalg.inv(Ysub)
        return Z_red, local_slack

    def compute_distances(self, gen_buses, int_buses):
        """
        Calcula el DataFrame de distancias eléctricas:
          d_{g,i} = |Z_gg + Z_ii - 2 Z_gi|
        Mapea automáticamente buses en zero_impedance a su representante.
        """

        def idx_full(bus):
            # mapea el bus original al índice en Z_red/score
            return self.bus_to_idx_full[bus] - (
                1 if self.bus_to_idx_full[bus] > self.slack_red_idx else 0
            )

        data = []
        for g in gen_buses:
            igr = idx_full(g)
            Zgg = self.Z_red[igr, igr]
            row = []
            for i in int_buses:
                iir = idx_full(i)
                Zii = self.Z_red[iir, iir]
                Zij = self.Z_red[igr, iir]
                row.append(abs(Zgg + Zii - 2 * Zij))
            data.append(row)

        df = pd.DataFrame(data, index=gen_buses, columns=int_buses)
        return self.rank_influence(df)

    def rank_influence(self, df, summary="mean"):
        cols = df.columns.tolist()
        df["score"] = df[cols].mean(axis=1) if summary == "mean" else df[cols].sum(axis=1)
        df["rank"] = df["score"].rank(method="dense", ascending=True).astype(int)
        return df.sort_values("rank")
