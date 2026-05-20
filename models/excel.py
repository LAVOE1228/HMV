# -*- coding: utf-8 -*-
import os


class ExcelColumns:
    country = "Pais"
    study_case = "Escenario"
    country_from = "Desde"
    country_to = "Hasta"
    year = "Año"
    season = "Temporada"
    demand = "Demanda"
    power_mw = "Potencia [MW]"
    bus = "Bus"
    name = "Nombre"
    id_ = "id"
    type_ = "type"
    p_max = "p_max"
    p_min = "p_min"
    q_max = "q_max"
    p_disponible = "p_disponible"
    upper_order = "orden_subida"
    lower_order = "orden_bajada"
    observ = "Observaciones"
    dx = "Variación"
    lim = "Power Limit"
    not_transfer = "NT"
    not_converge = "NC"

    @classmethod
    def columns_transfer_case(cls):
        return [
            cls.country_from,
            cls.country_to,
            cls.demand,
            cls.season,
            cls.year,
        ]

    @classmethod
    def get_demand_columns(cls):
        return [
            Demands.DMAX + "_" + cls.p_disponible,
            Demands.DMAX + "_" + cls.upper_order,
            Demands.DMAX + "_" + cls.lower_order,
            Demands.DMED + "_" + cls.p_disponible,
            Demands.DMED + "_" + cls.upper_order,
            Demands.DMED + "_" + cls.lower_order,
            Demands.DMIN + "_" + cls.p_disponible,
            Demands.DMIN + "_" + cls.upper_order,
            Demands.DMIN + "_" + cls.lower_order,
        ]

    @classmethod
    def get_main_columns(cls):
        return (
            [
                cls.bus,
                cls.name,
                cls.id_,
                cls.type_,
                cls.p_max,
                cls.p_min,
            ]
            + cls.get_demand_columns()
            + [cls.observ]
        )

    @classmethod
    def upper_order_col(cls):
        return [
            cls.year,
            cls.season,
            cls.country,
            cls.demand,
            cls.upper_order,
            cls.type_,
            cls.id_,
        ]

    @classmethod
    def lower_order_col(cls):
        return [
            cls.year,
            cls.season,
            cls.country,
            cls.demand,
            cls.lower_order,
            cls.type_,
            cls.id_,
        ]

    @classmethod
    def upper_ascending_col(cls):
        return [True] * 6 + [True]

    @classmethod
    def lower_ascending_col(cls):
        return [True] * 6 + [False]


class Seasons:
    VERANO = "Sec"
    INVIERNO = "Lluv"


class Demands:
    DMAX = "Max"
    DMED_AM = "MedAm"
    DMED_PM = "MedPm"
    DMED_NOCT = "MedNoct"
    DMIN = "Min"
    ORDER = [DMAX, DMED_AM, DMED_PM, DMED_NOCT, DMIN]


class Countries:
    GU = "GUATEMALA"
    ES = "EL SALVADOR"
    HO = "HONDURAS"
    NI = "NICARAGUA"
    CR = "COSTA RI"
    PA = "PANAMA"
    ME = "MEXICO"
    ALL = [GU, ES, HO, NI, CR, PA, ME]
    STUDY = [NI, CR, PA]
    ORDER = [
        CR + "-" + NI,
        CR + "-" + PA,
        NI + "-" + CR,
        PA + "-" + CR,
        NI + "-" + PA,
        PA + "-" + NI,
    ]


class ElementType:
    GEN = "GEN"
    LOAD = "LOAD"
    LINE = "LINE"
    TR2 = "TR2"
    TR3 = "TR3"


class Comment:
    _1 = "Demanda Media y Mínima: Pmax limitado para asegurar reserva rodante, siempre debe manterse en línea aunque sea al mínimo "
    _2 = "Demanda Media: Pmax limitado para asegurar reserva rodante, siempre debe manterse en línea aunque sea al mínimo "
    _3 = "Demanda Mínima: Pmax limitado para asegurar reserva rodante, siempre debe manterse en línea aunque sea al mínimo "
    _4 = " Pmax limitado para asegurar reserva rodante en todos los escenarios, siempre debe manterse en línea aunque sea al mínimo "
    _5 = "Demanda Media: Condensador Síncrono, no disponible para subir."
    _6 = "despacho minimo 70MW"
    _7 = "No disponible por mantenimiento"
    _8 = "RETIRO"


class CondensatorsSync:
    buses = [58120, 58121, 58122, 54270, 54271, 53220, 53872, 53873, 53874]
    gens = {
        58120: ("ANG-U1", 1, 36.00),
        58121: ("ANG-U2", 1, 36.00),
        58122: ("ANG-U3", 1, 36.00),
        54270: ("PIR-U1", 1, 52.50),
        54271: ("PIR-U2", 1, 52.50),
        53220: ("GAR-U12", 1, 14.00),
        53872: ("RMA-U3", 1, 22.50),
        53873: ("RMA-U4", 1, 22.50),
        53874: ("RMA-U5", 1, 32.10),
    }


class MetadataFileName:
    def __init__(self, path_or_filename):
        # Obtener solo el nombre del archivo si se le pasa un path
        path_or_filename = path_or_filename.replace(".mpk.lz4", ".sav")  # para compatibilidad
        self.dir = os.path.dirname(path_or_filename)
        split_dir = self.dir.split(os.sep)
        file_name = os.path.basename(path_or_filename)
        self.file_name = file_name.split(".")[0] if "." in file_name else file_name
        name_split = self.file_name.split("_")
        self.demand = self.get_att_from_class(Demands, self.file_name)
        self.season = self.get_att_from_class(Seasons, self.file_name)
        self.year = file_name[0:4]
        self.power = None

    def get_att_from_class(self, class_, file_name, index=0):
        att = [a for a in class_.__dict__.values() if a and isinstance(a, str) and a in file_name]
        if len(att) > 1:
            att = ordenar_por_aparicion(file_name, att)
        return att[index] if att else None

    def add_excel_metadata(self, df):
        """
        Agrega las columnas de metadata al DataFrame.
        """
        df_copy = df.copy()
        df_copy.insert(0, ExcelColumns.year, self.year) if self.year else None
        df_copy.insert(1, ExcelColumns.demand, self.demand) if self.demand else None
        df_copy.insert(2, ExcelColumns.season, self.season) if self.season else None
        df_copy.insert(3, ExcelColumns.power_mw, self.power) if self.power else None
        return df_copy


class SummaryCol:
    case = "Intercambio"
    inter_max = "Intercambio Máximo"
    cont_lim = "Contingencia Limitante"
    elm_lim = "Elemento Limitante"
    loading = "Cargabilidad %"
    voltage = "Voltaje [p.u]"

    @staticmethod
    def columns():
        return [
            SummaryCol.inter_max,
            SummaryCol.cont_lim,
            SummaryCol.elm_lim,
            SummaryCol.loading,
        ]


def ordenar_por_aparicion(texto, lista):
    # Creamos una lista de tuplas (elemento, índice)
    posiciones = []
    no_encontrados = []

    for elem in lista:
        idx = texto.find(elem)
        if idx != -1:
            posiciones.append((elem, idx))
        else:
            # Si no se encuentra, lo guardamos aparte
            no_encontrados.append(elem)

    # Ordenamos solo los encontrados por su índice
    posiciones.sort(key=lambda tupla: tupla[1])
    ordenados = [elem for (elem, _) in posiciones]

    # Dejamos los no encontrados al final (opcional)
    ordenados.extend(no_encontrados)
    return ordenados
