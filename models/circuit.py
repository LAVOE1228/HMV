# -*- coding: utf-8 -*-


class Bus:
    number = "Bus"
    name = "Nombre"
    area_number = "Area Num"
    area = "Area"
    zone_number = "Zona Num"
    zone = "Zona"
    owner_number = "Owner Num"
    owner = "Owner"
    type_ = "Tipo"
    vnom = "Vnom KV"
    vpu = "V p.u."
    sc_limit = "Imax [kA]"
    sc_1ph = "1f [kA]"
    sc_3ph = "3f [kA]"
    sc_1ph_mw = "1f [MVA]"
    sc_3ph_mw = "3f [MVA]"
    scr = "SCR"
    max_power_scr = "Pmax SCR"


class Line:
    area = "Area"
    zone = "Zona"
    owner = "Owner"
    owner_name = "Owner Nombre"
    status = "Status"
    from_ = "From"
    from_name = "From Nombre"
    from_kv = "From kV"
    to = "To"
    to_name = "To Nombre"
    to_kv = "To kV"
    last = "Last"
    last_name = "Last Nombre"
    last_kv = "Last kV"
    id_ = "id"
    rate_a = "Rating A MW"
    rate_c = "Rating C MW"
    loading_mva = "Loading MVA"
    loading_amp = "Loading A"
    loading_percent = "Loading %"
    loading_percent_c = "Loading % C"

    @staticmethod
    def get_name(dict_):
        """
        Get the name of the line from the dictionary.
        """
        return (
            str(dict_.get(Line.from_name, ""))
            + "_"
            + str(dict_.get(Line.to_name, ""))
            + " ("
            + str(dict_.get(Line.id_, ""))
            + ")"
        )


class Tr2(Line):
    name = "Nombre"
    from_ = "From"
    to = "To"
    id_ = "id"


class Tr3(Line):
    name = "Nombre"
    from_ = "From"
    to = "To"
    id_ = "id"
    last = "Last"


class SwitchedShunt:
    bus = "Bus"
    name = "Nombre"
    area_number = "Area Num"
    area = "Area"
    zone_number = "Zona Num"
    zone = "Zona"
    owner_number = "Owner Num"
    owner = "Owner"
    status = "Status"
    vnom = "Vnom KV"
    mvar = "Mvar"
    mvar_max = "Mvar Max"
    mvar_min = "Mvar Min"


class Contingency:
    alias = "Alias"
    name = "Contingencia"
    names = "Contingencias"
    type = "Tipo"
    is_generator = "is_generator"
    status = "Converge"
    case_base = "BASE CASE"
    method = "Método"


class ElementType:
    LINE = "Línea"
    TR2 = "Tr2"
    TR3 = "Tr3"


class Gen:
    status = "En Servicio"
    etesa_bus = "Bus ETESA"
    type_ = "Tipo"
    bus = "Bus"
    area = "Area"
    owner = "Owner"
    zone = "Zona"
    id_ = "id"
    name = "Nombre"
    p_gen = "Pgen"
    q_gen = "Qgen"
    p_max = "Pmax"
    p_min = "Pmin"
    q_max = "Qmax"
    q_min = "Qmin"
    p_base = "Pbase"
    v_spu = "SPoint"
    wmod = "WMod"
    inertia = "H [MWs]"
    inertia_s = "H [seg]"


class Load:
    bus = "Bus"
    area = "Area"
    owner = "Owner"
    zone = "Zona"
    status = "En Servicio"
    id_ = "id"
    name = "Nombre"
    p_load = "Pload"
    q_load = "Qload"
