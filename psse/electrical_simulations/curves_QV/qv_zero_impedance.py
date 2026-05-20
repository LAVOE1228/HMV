# -*- coding: utf-8 -*-

from psse.api import Psse
from psse.electrical_simulations.load_flow import LoadFlowAnalysis


def manage_error_zero_impedance(psse):
    """
    Agregar una impedancia a las barras que están conectadas a otra barra con una línea de impedancia cero.
    """
    # type: (Psse, str) -> None

    """Líneas para Costa Rica"""
    try:
        add_impedance(psse, 50050, 50052, "1", 0.00011)
        add_impedance(psse, 50000, 50002, "1", 0.00011)
        add_impedance(psse, 56100, 56102, "1", 0.00011)
        add_impedance(psse, 56100, 56102, "1", 0.00011)
        add_impedance(psse, 6550, 6551, "40", 0.00011)
        LoadFlowAnalysis(psse).run(min_iterations=10)
    except Exception as e:
        print("Error al agregar impedancia: ".format(e))
    return


def add_impedance(psse, from_bus, to_bus, id_, x_value):
    """
    Agregar una línea de impedancia entre dos barras.
    """
    # type: (Psse, int, int, str, float) -> None
    psse.psspy.branch_data_3(
        from_bus,
        to_bus,
        id_,
        [psse._i] * 6,
        [psse._f, x_value] + [psse._f] * 10,
        [psse._f] * 12,
        psse._s,
    )
    return
