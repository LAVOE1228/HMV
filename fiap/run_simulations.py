# -*- coding: utf-8 -*-
from .analyze_db import *
from .contingencies_cb import get_contingencies_cb
from .load_flow import get_load_flow_results
# INYECCION MAXIMA DE CAPACIDAD POR BARRA - comentado para no hacer cambios en la red
# from .max_capacity_bus import (
#     find_max_power_by_bus,
#     find_max_power_by_zone,
#     find_max_power_export_by_bus,
# )
# from .new_study_cases import create_new_study_cases
# from .injection_by_excel import power_by_bus
from .short_circuit import get_scr_levels
from .stability_voltage import get_curves_qv
from .dynamic import get_dynamic_data, change_dynamic_renewable_models


def run_simulations(subsystem_filter, buses, qv_nodes, years=None, demands=None, dynamic_data=None):
    """Convertir Bases de datos a versión 33 para luego correr los análisis"""
    # database_to_33V(years, demands)

    """Ver info de las bases de datos"""
    # demand_for_each_db(years, demands)
    # generator_for_each_db(years, demands)
    # database_for_each_db(years, demands)
    # get_inertia_cb(years, demands)

    """Flujo de carga - estado normal de operación"""
    get_load_flow_results(subsystem_filter, years, demands)

    """Analisis de contingencias"""
    #get_contingencies_cb(subsystem_filter, years, demands)

    """Análisis de estabilidad de tensión"""
    # get_curves_qv(qv_nodes, subsystem_filter, years, demands)

    """Análisis de estabilidad dinámica"""
    # change_dynamic_renewable_models(years, demands)
    # get_dynamic_data(dynamic_data, years, demands)

    """Encontrar la máxima potencia por bus"""
    # find_max_power_by_bus(subsystem_filter, buses, years, demands)  # Inyecta max potencia por barra
    # find_max_power_by_zone(subsystem_filter, buses, years, demands)
    # find_max_power_export_by_bus(subsystem_filter, buses, years, demands)

    # power_by_bus(subsystem_filter, years, demands)  # Inyecta potencia a partir de un excel

    """Nuevos casos de estudio"""
    # create_new_study_cases(years, demands)  # Nuevos Casos Bases con inyección de potencia

    return
