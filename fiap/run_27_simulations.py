# -*- coding: utf-8 -*-
from .analyze_db import *
from .short_circuit import get_scr_levels
from .stability_voltage import get_curves_qv


def run_simulations(subsystem_filter, buses, qv_nodes, years=None, demands=None, dynamic_data=None):
    """Ver info de las bases de datos"""
    # demand_for_each_db(years, demands)
    # generator_for_each_db(years, demands)
    # database_for_each_db(years, demands)
    # get_inertia_cb(years, demands)

    """Obtener resultados de cortocircuitos"""
    get_scr_levels(buses, subsystem_filter, years, demands)

    """Analisis de estabilidad de tensión"""
    # get_curves_qv(qv_nodes, subsystem_filter, years, demands)

    """Análisis de estabilidad dinámica"""
    # get_dynamic_data(dynamic_data, years, demands)

    return
