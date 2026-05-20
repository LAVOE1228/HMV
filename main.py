import sys
from models import *

if sys.version_info[0] >= 3:
    from fiap.run_simulations import run_simulations
else:
    from fiap.run_27_simulations import run_simulations


def main(years, demands=[]):

    buses = [
        6001,  # 	S/E PANAMA 230
        6005,  # 	S/E CHORRERA
        6011,  # 	S/E NANCE
        6182,  # 	S/E VELADERO
        6002,  # 	S/E PANAMA 115
        6004,  # 	S/E PANAMA II 115
        6018,  # 	S/E CASERES
        6173,  # 	S/E SANTA RITA
        6009,  # 	S/E LLANO SANCHEZ
        6004,  # 	S/E PANAMA II 115
    ]

    qv_nodes = [
        6001,  # 	S/E PANAMA 230
        6005,  # 	S/E CHORRERA
        6011,  # 	S/E NANCE
        6182,  # 	S/E VELADERO
        6002,  # 	S/E PANAMA 115
        6004,  # 	S/E PANAMA II 115
        6018,  # 	S/E CASERES
        6173,  # 	S/E SANTA RITA
        6009,  # 	S/E LLANO SANCHEZ
        6004,  # 	S/E PANAMA II 115
    ]

    subsystem_filter = {
        "ETESA": {
            "owner": [6020, 6102],
            "high_voltage": 600,
            "low_voltage": 110,
        },
    }

    deep_fault = [0, 50]

    dynamic_data = {
        "test": False,
        "deep_fault": deep_fault,
        "contingencies": [
            # lineas 230
            {
                Line.from_: 6182,
                Line.to: 6440,
                Line.id_: "5A",
                DynamicSim.type_elm: DynamicSim.line,
            },
            {
                Line.from_: 6008,
                Line.to: 6240,
                Line.id_: "3C",
                DynamicSim.type_elm: DynamicSim.line,
            },
            {
                Line.from_: 6460,
                Line.to: 6713,
                Line.id_: "2C",
                DynamicSim.type_elm: DynamicSim.line,
            },
            {
                Line.from_: 6005,
                Line.to: 6830,
                Line.id_: "9A",
                DynamicSim.type_elm: DynamicSim.line,
            },
            {
                Line.from_: 6460,
                Line.to: 6713,
                Line.id_: "2C",
                DynamicSim.type_elm: DynamicSim.line,
            },
            {
                Line.from_: 6001,
                Line.to: 6005,
                Line.id_: "3A",
                DynamicSim.type_elm: DynamicSim.line,
            },
            {
                Line.from_: 6713,
                Line.to: 6840,
                Line.id_: "2B",
                DynamicSim.type_elm: DynamicSim.line,
            },
            # lineas 115 kV
            {
                Line.from_: 6002,
                Line.to: 6055,
                Line.id_: "10",
                DynamicSim.type_elm: DynamicSim.line,
            },
            {
                Line.from_: 6002,
                Line.to: 6027,
                Line.id_: "22",
                DynamicSim.type_elm: DynamicSim.line,
            },
            {
                Line.from_: 6488,
                Line.to: 6956,
                Line.id_: "1",
                DynamicSim.type_elm: DynamicSim.line,
            },
            {
                Line.from_: 6018,
                Line.to: 6032,
                Line.id_: "8A",
                DynamicSim.type_elm: DynamicSim.line,
            },
            # transformadore
            {
                Tr2.from_: 6171,
                Tr2.to: 6172,
                Tr2.name: "",
                Tr2.id_: "T1",
                DynamicSim.type_elm: DynamicSim.tr2,
            },
            {
                Tr2.from_: 6057,
                Tr2.to: 6058,
                Tr2.name: "",
                Tr2.id_: "T1",
                DynamicSim.type_elm: DynamicSim.tr2,
            },
            {
                Tr3.from_: 6001,
                Tr3.to: 6002,
                Tr3.last: 6084,
                Tr3.name: "TRAFO3",
                Tr3.id_: "T3",
                DynamicSim.type_elm: DynamicSim.tr3,
            },
            {
                Tr3.from_: 6003,
                Tr3.to: 6004,
                Tr3.last: 6109,
                Tr3.name: "TRAFO3_2",
                Tr3.id_: "T3",
                DynamicSim.type_elm: DynamicSim.tr3,
            },
            # Generadores
            {
                Gen.bus: 6101,
                Gen.id_: "B1",
                DynamicSim.type_elm: DynamicSim.gen,
            },
            {
                Gen.bus: 6207,
                Gen.id_: "G1",
                DynamicSim.type_elm: DynamicSim.gen,
            },
            {
                Gen.bus: 6467,
                Gen.id_: "E5",
                DynamicSim.type_elm: DynamicSim.gen,
            },
            {
                Gen.bus: 6597,
                Gen.id_: "G1",
                DynamicSim.type_elm: DynamicSim.gen,
            },
            {
                Gen.bus: 6804,
                Gen.id_: "G1",
                DynamicSim.type_elm: DynamicSim.gen,
            },
            {
                Gen.bus: 6805,
                Gen.id_: "G2",
                DynamicSim.type_elm: DynamicSim.gen,
            },
            {
                Gen.bus: 6806,
                Gen.id_: "G3",
                DynamicSim.type_elm: DynamicSim.gen,
            },
        ],
        "elements_to_plot": [
            {
                Bus.number: 6002,
                DynamicSim.type_elm: DynamicSim.bus,
            },
            {
                Bus.number: 6004,
                DynamicSim.type_elm: DynamicSim.bus,
            },
            {
                Bus.number: 6001,
                DynamicSim.type_elm: DynamicSim.bus,
            },
            {
                Bus.number: 6005,
                DynamicSim.type_elm: DynamicSim.bus,
            },
            {
                Bus.number: 6011,
                DynamicSim.type_elm: DynamicSim.bus,
            },
            {
                Bus.number: 6182,
                DynamicSim.type_elm: DynamicSim.bus,
            },
            {
                Bus.number: 6018,
                DynamicSim.type_elm: DynamicSim.bus,
            },
            {
                Bus.number: 6173,
                DynamicSim.type_elm: DynamicSim.bus,
            },
            {
                Bus.number: 6009,
                DynamicSim.type_elm: DynamicSim.bus,
            },
        ],
    }

    run_simulations(subsystem_filter, buses, qv_nodes, years, demands, dynamic_data)

    return


if __name__ == "__main__":

    #years, demands = ["2028"], ["ModMax_Lluv"]  # type: ignore
    # years, demands = ["2031"], ["Max", "MedAm", "MedPm"]  # type:ignore
    # years, demands = ["2031", "2034", "2038"], ["Max", "MedAm", "MedPm"]  # type:ignore
    years, demands = None, None

    main(years, demands)

    # OPEN LINE FROM BUS   6008 TO BUS   6520 CKT 4A  / PI=   33.5362 'LSA230      230.00' TO 'SBA230      230.00'
    # OPEN LINE FROM BUS   6008 TO BUS   6240 CKT 3C  / PI=   33.2239 'LSA230      230.00' TO 'EHIG230     230.00'
    # OPEN LINE FROM BUS   6008 TO BUS   6885 CKT 5A  / PI=   33.3632 'LSA230      230.00' TO 'LHU230      230.00'
    # OPEN LINE FROM BUS   6008 TO BUS   6182 CKT 51  / PI=   33.1050 'LSA230      230.00' TO 'VEL230      230.00'
    # OPEN LINE FROM BUS   6182 TO BUS   6440 CKT 5A  / PI=   33.5362 'VEL230      230.00' TO 'DOM230      230.00'
    # OPEN LINE FROM BUS   6011 TO BUS   6182 CKT 5D  / PI=   33.3826 'MDN230      230.00' TO 'VEL230      230.00'
    # OPEN LINE FROM BUS   6005 TO BUS   6596 CKT 0A  / PI=   33.1939 'CHO230      230.00' TO 'SCR230      230.00'
    # OPEN LINE FROM BUS   6001 TO BUS   6005 CKT 3A  / PI=   33.5532 'PAN230      230.00' TO 'CHO230      230.00'
    # OPEN LINE FROM BUS   6460 TO BUS   6713 CKT 2C  / PI=   33.1374 'ECO230      230.00' TO 'BUR230      230.00'
    # OPEN LINE FROM BUS   6096 TO BUS   6179 CKT 18  / PI=   33.4209 'FOR230      230.00' TO 'GUA230      230.00'
    # OPEN LINE FROM BUS   6260 TO BUS   6263 CKT 0B  / PI=   33.1172 'CHA230      230.00' TO 'ESP230      230.00'
    # OPEN LINE FROM BUS   6713 TO BUS   6840 CKT 2B  / PI=   33.0042 'BUR230      230.00' TO 'PAN3 230    230.00'
    # OPEN LINE FROM BUS   6002 TO BUS   6018 CKT 37  / PI=   33.0476 'PAN115      115.00' TO 'CAC115      115.00'
    # OPEN LINE FROM BUS   6002 TO BUS   6036 CKT 7   / PI=   35.8208 'PAN115      115.00' TO 'SMA115      115.00'
    # OPEN LINE FROM BUS   6002 TO BUS   6210 CKT 9   / PI=   33.1465 'PAN115      115.00' TO 'TIN115      115.00'
