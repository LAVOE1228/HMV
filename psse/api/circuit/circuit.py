# -*- coding: utf-8 -*-
import json
import pandas as pd

from models import *
from config import settings
from utils import str_to_number
from .parse_contingency_name import parse_contingency_name


class Circuit:

    def __init__(self, psse, load_data=False):
        """
        psse: Psse object
        """
        self.psse = psse

        if load_data:
            self.load_json_data()

        return

    def get_metadata(self, from_dict=None):
        if from_dict is not None:
            self.area_name_to_number = from_dict["name_to_number"]
            self.area_number_to_name = from_dict["number_to_name"]
            self.owner_name_to_number = from_dict["owner_name_to_number"]
            self.owner_number_to_name = from_dict["owner_number_to_name"]
            self.zone_name_to_number = from_dict["zone_name_to_number"]
            self.zone_number_to_name = from_dict["zone_number_to_name"]
        else:
            self.area_name_to_number, self.area_number_to_name = self.get_areas()
            self.owner_name_to_number, self.owner_number_to_name = self.get_owners()
            self.zone_name_to_number, self.zone_number_to_name = self.get_zones()
        return

    def get_areas(self):
        # Retrieve area numbers
        _, area_numbers = self.psse.psspy.aareaint(-1, 2, "NUMBER")
        _, area_names = self.psse.psspy.aareachar(-1, 2, "AREANAME")

        area_name = [area_name.strip() for area_name in area_names[0] if area_name is not None]

        return dict(zip(area_name, area_numbers[0])), dict(zip(area_numbers[0], area_name))

    def get_owners(self):
        # Retrieve area numbers
        _, owner_numbers = self.psse.psspy.aownerint(-1, 2, "NUMBER")
        _, owner_names = self.psse.psspy.aownerchar(-1, 2, "OWNERNAME")

        owner_name = [area_name.strip() for area_name in owner_names[0] if area_name is not None]

        return dict(zip(owner_name, owner_numbers[0])), dict(zip(owner_numbers[0], owner_name))

    def get_zones(self):
        """
        Get all zones in the circuit.
        """
        # Zones
        __, zones_num = self.psse.psspy.azoneint(-1, 2, "NUMBER")
        __, zones_names = self.psse.psspy.azonechar(-1, 2, "ZONENAME")

        zone_name_strip = [name.strip() for name in zones_names[0] if name is not None]

        return dict(zip(zone_name_strip, zones_num[0])), dict(zip(zones_num[0], zone_name_strip))

    def get_buses(self):
        """
        Get all buses in the circuit.
        """
        # Buses
        __, couple_buses_int = self.psse.psspy.abusint(
            -1, flag=2, string=["NUMBER", "AREA", "ZONE", "OWNER", "TYPE"]
        )
        __, couple_buses_name = self.psse.psspy.abuschar(-1, flag=2, string=["NAME"])
        __, couple_buses_values = self.psse.psspy.abusreal(-1, flag=2, string=["BASE", "PU"])

        bus_name_strip = [name.strip() for name in couple_buses_name[0] if name is not None]

        buses_data = {
            Bus.number: couple_buses_int[0],
            Bus.area: [self.area_number_to_name[num] for num in couple_buses_int[1]],
            Bus.owner: [self.owner_number_to_name[num] for num in couple_buses_int[3]],
            Bus.zone: [self.zone_number_to_name[num] for num in couple_buses_int[2]],
            Bus.type_: couple_buses_int[4],
            Bus.name: bus_name_strip,
            Bus.vnom: couple_buses_values[0],
            Bus.vpu: couple_buses_values[1],
        }

        # Por facilidad en el llamado de cada método, lo inicializo de una vez
        self.buses_dict = self.get_buses_dict(buses_data)

        return buses_data

    def get_loads(self):
        __, couple_load_int = self.psse.psspy.aloadint(
            flag=4, string=["STATUS", "NUMBER", "AREA", "OWNER", "ZONE"]
        )
        __, couple_load_name = self.psse.psspy.aloadchar(flag=4, string=["ID", "NAME"])
        __, couple_load_real = self.psse.psspy.aloadcplx(flag=4, string=["MVAACT"])

        load_name = [name.strip() for name in couple_load_name[1] if name is not None]
        load_id = [
            str_to_number(id_.strip(), int) for id_ in couple_load_name[0] if id_ is not None
        ]

        power_values = [complex_val.real for complex_val in couple_load_real[0]]
        reactive_values = [complex_val.imag for complex_val in couple_load_real[0]]

        return {
            Load.status: couple_load_int[0],
            Load.bus: couple_load_int[1],
            Load.area: [self.area_number_to_name[num] for num in couple_load_int[2]],
            Load.owner: [self.owner_number_to_name[num] for num in couple_load_int[3]],
            Load.zone: [self.zone_number_to_name[num] for num in couple_load_int[4]],
            Load.id_: load_id,
            Load.name: load_name,
            Load.p_load: power_values,
            Load.q_load: reactive_values,
        }

    def get_generators(self):
        __, couple_machines_int = self.psse.psspy.amachint(
            flag=4, string=["STATUS", "NUMBER", "OWN1", "WMOD"]
        )
        __, couple_machines_name = self.psse.psspy.amachchar(flag=4, string=["ID", "NAME"])
        __, couple_machines_real = self.psse.psspy.amachreal(
            flag=4, string=["PGEN", "QGEN", "PMAX", "PMIN", "QMAX", "QMIN", "MBASE"]
        )
        gen_name = [name.strip() for name in couple_machines_name[1] if name is not None]
        gen_id = [
            str_to_number(id_.strip(), int) for id_ in couple_machines_name[0] if id_ is not None
        ]

        v_spu = []
        for bus, id_ in zip(couple_machines_int[1], couple_machines_name[0]):
            __, v_spu_value = self.psse.psspy.macdat(bus, id_, "VSCHED")
            v_spu.append(v_spu_value)

        return {
            Gen.status: couple_machines_int[0],
            Gen.area: [self.buses_dict[bus][Bus.area] for bus in couple_machines_int[1]],
            Gen.owner: [self.owner_number_to_name[num] for num in couple_machines_int[2]],
            Gen.zone: [self.buses_dict[bus][Bus.zone] for bus in couple_machines_int[1]],
            Gen.bus: couple_machines_int[1],
            Gen.id_: gen_id,
            Gen.name: gen_name,
            Gen.v_spu: v_spu,
            Gen.p_gen: couple_machines_real[0],
            Gen.q_gen: couple_machines_real[1],
            Gen.p_max: couple_machines_real[2],
            Gen.p_min: couple_machines_real[3],
            Gen.q_max: couple_machines_real[4],
            Gen.q_min: couple_machines_real[5],
            Gen.p_base: couple_machines_real[6],
            Gen.wmod: couple_machines_int[3],
        }

    def get_switched_shunts(self):
        """
        Get all switched shunts in the circuit.
        """
        # Swithched shunts
        __, couple_switches_int = self.psse.psspy.aswshint(
            -1, flag=2, string=["NUMBER", "AREA", "STATUS"]
        )
        __, couple_switches_name = self.psse.psspy.aswshchar(-1, flag=2, string=["NAME"])
        __, couple_switches_values = self.psse.psspy.aswshreal(
            -1, flag=2, string=["BASE", "BSWACT", "BSWMAX", "BSWMIN", "BSWMAX", "BSWMIN"]
        )

        bus_name_strip = [name.strip() for name in couple_switches_name[0] if name is not None]
        current_mvar = [-v for v in couple_switches_values[1]]

        return {
            SwitchedShunt.bus: couple_switches_int[0],
            SwitchedShunt.name: bus_name_strip,
            SwitchedShunt.area: [self.area_number_to_name[num] for num in couple_switches_int[1]],
            SwitchedShunt.status: couple_switches_int[2],
            SwitchedShunt.vnom: couple_switches_values[0],
            SwitchedShunt.mvar: current_mvar,
            SwitchedShunt.mvar_max: couple_switches_values[2],
            SwitchedShunt.mvar_min: couple_switches_values[3],
        }

    def get_lines(self):
        _, couple_lines_int = self.psse.psspy.abrnint(
            flag=2, string=["STATUS", "FROMNUMBER", "TONUMBER", "OWN1"]
        )
        _, couple_lines_name = self.psse.psspy.abrnchar(flag=2, string=["ID", "FROMNAME", "TONAME"])
        _, couple_lines_values = self.psse.psspy.abrnreal(flag=2, string=["RATEA", "RATEC"])

        from_name = [name.strip() for name in couple_lines_name[1] if name is not None]
        to_name = [name.strip() for name in couple_lines_name[2] if name is not None]

        return {
            Line.status: couple_lines_int[0],
            Line.area: [self.buses_dict[bus][Bus.area] for bus in couple_lines_int[1]],
            Line.owner: [self.owner_number_to_name[num] for num in couple_lines_int[3]],
            Line.zone: [self.buses_dict[bus][Bus.zone] for bus in couple_lines_int[1]],
            Line.id_: couple_lines_name[0],
            Line.from_: couple_lines_int[1],
            Line.from_kv: [self.buses_dict[bus][Bus.vnom] for bus in couple_lines_int[1]],
            Line.from_name: from_name,
            Line.to: couple_lines_int[2],
            Line.to_name: to_name,
            Line.to_kv: [self.buses_dict[bus][Bus.vnom] for bus in couple_lines_int[2]],
            Line.rate_a: couple_lines_values[0],
            Line.rate_c: couple_lines_values[1],
        }

    def get_tr2(self):
        _, couple_tr2_int = self.psse.psspy.atrnint(
            flag=2, string=["STATUS", "FROMNUMBER", "TONUMBER", "OWN1"]
        )
        _, couple_tr2_name = self.psse.psspy.atrnchar(
            flag=2, string=["ID", "FROMNAME", "TONAME", "XFRNAME"]
        )
        _, couple_tr2_values = self.psse.psspy.atrnreal(flag=2, string=["RATEA", "RATEC"])

        from_name = [name.strip() for name in couple_tr2_name[1] if name is not None]
        to_name = [name.strip() for name in couple_tr2_name[2] if name is not None]

        return {
            Tr2.status: couple_tr2_int[0],
            Tr2.area: [self.buses_dict[bus][Bus.area] for bus in couple_tr2_int[1]],
            Tr2.owner: [self.owner_number_to_name[num] for num in couple_tr2_int[3]],
            Tr2.zone: [self.buses_dict[bus][Bus.zone] for bus in couple_tr2_int[1]],
            Tr2.name: couple_tr2_name[3],
            Tr2.id_: couple_tr2_name[0],
            Tr2.from_: couple_tr2_int[1],
            Tr2.from_kv: [self.buses_dict[bus][Bus.vnom] for bus in couple_tr2_int[1]],
            Tr2.from_name: from_name,
            Tr2.to: couple_tr2_int[2],
            Tr2.to_name: to_name,
            Tr2.to_kv: [self.buses_dict[bus][Bus.vnom] for bus in couple_tr2_int[2]],
            Tr2.rate_a: couple_tr2_values[0],
            Tr2.rate_c: couple_tr2_values[1],
        }

    def get_tr3(self):
        _, couple_tr3_int = self.psse.psspy.atr3int(
            flag=2, string=["STATUS", "WIND1NUMBER", "WIND2NUMBER", "WIND3NUMBER", "OWN1"]
        )
        _, couple_tr3_name = self.psse.psspy.atr3char(
            flag=2, string=["ID", "WIND1NAME", "WIND2NAME", "WIND3NAME", "XFRNAME"]
        )

        from_name = [name.strip() for name in couple_tr3_name[1] if name is not None]
        to_name = [name.strip() for name in couple_tr3_name[2] if name is not None]
        last_name = [name.strip() for name in couple_tr3_name[3] if name is not None]

        return {
            Tr3.status: couple_tr3_int[0],
            Tr3.area: [self.buses_dict[bus][Bus.area] for bus in couple_tr3_int[1]],
            Tr3.owner: [self.owner_number_to_name[num] for num in couple_tr3_int[4]],
            Tr3.zone: [self.buses_dict[bus][Bus.zone] for bus in couple_tr3_int[1]],
            Tr3.name: couple_tr3_name[4],
            Tr3.id_: couple_tr3_name[0],
            Tr3.from_: couple_tr3_int[1],
            Tr3.from_kv: [self.buses_dict[bus][Bus.vnom] for bus in couple_tr3_int[1]],
            Tr3.from_name: from_name,
            Tr3.to: couple_tr3_int[2],
            Tr3.to_name: to_name,
            Tr3.to_kv: [self.buses_dict[bus][Bus.vnom] for bus in couple_tr3_int[2]],
            Tr3.last: couple_tr3_int[3],
            Tr3.last_name: last_name,
            Tr3.last_kv: [self.buses_dict[bus][Bus.vnom] for bus in couple_tr3_int[3]],
        }

    def save_json_data(self, file_path=None):
        """
        Export the circuit data to a JSON file.
        """
        # Get the circuit data
        self.get_metadata()
        circuit_data = {
            "metadata": {
                "name_to_number": self.area_name_to_number,
                "number_to_name": self.area_number_to_name,
                "owner_name_to_number": self.owner_name_to_number,
                "owner_number_to_name": self.owner_number_to_name,
                "zone_name_to_number": self.zone_name_to_number,
                "zone_number_to_name": self.zone_number_to_name,
            },
            "loads": self.get_loads(),
            "buses": self.get_buses(),
            "generators": self.get_generators(),
            "switched_shunts": self.get_switched_shunts(),
        }

        # Save the data to a JSON file
        if file_path is None:
            file_name, _ = self.psse.psspy.sfiles()
            if not file_name:
                raise ValueError("No file loaded in PSS-E. Please load a file before exporting.")
            self.file_path = file_name.replace(".sav", ".json")

        with open(self.file_path, "w") as json_file:
            json.dump(circuit_data, json_file, indent=2)

        return

    def load_json_data(self, file_path=None):
        """
        Load the circuit data from a JSON file or from the current load db.

        attributes:
            file_path: str, optional
                Path to the JSON file. If None, it will use the current load db file.
        """
        if file_path is None:
            self.get_metadata()
            circuit_data = {
                "metadata": {
                    "name_to_number": self.area_name_to_number,
                    "number_to_name": self.area_number_to_name,
                    "owner_name_to_number": self.owner_name_to_number,
                    "owner_number_to_name": self.owner_number_to_name,
                    "zone_name_to_number": self.zone_name_to_number,
                    "zone_number_to_name": self.zone_number_to_name,
                },
                "buses": self.get_buses(),
                "loads": self.get_loads(),
                "lines": self.get_lines(),
                "tr2": self.get_tr2(),
                "tr3": self.get_tr3(),
                "generators": self.get_generators(),
                "switched_shunts": self.get_switched_shunts(),
            }
        else:
            # Load the data from a JSON file
            with open(file_path, "r") as json_file:
                circuit_data = json.load(json_file)
            self.get_metadata(circuit_data["metadata"])

        # Set the circuit data
        self.buses_dict = self.get_buses_dict(circuit_data["buses"])
        self.buses = pd.DataFrame(circuit_data["buses"])
        self.generators = pd.DataFrame(circuit_data["generators"])
        self.loads = pd.DataFrame(circuit_data.get("loads", {}))
        self.switched_shunts = pd.DataFrame(circuit_data.get("switched_shunts", {}))
        self.lines = pd.DataFrame(circuit_data.get("lines", {}))
        self.tr2 = pd.DataFrame(circuit_data.get("tr2", {}))
        self.tr3 = pd.DataFrame(circuit_data.get("tr3", {}))

        # update with a key empty string
        self.buses_dict[""] = {
            Bus.area_number: "",
            Bus.zone_number: "",
            Bus.owner_number: "",
            Bus.name: "",
            Bus.vnom: None,
        }

        return

    def get_buses_dict(self, buses):
        df = pd.DataFrame(buses)
        return df.set_index(Bus.number).to_dict(orient="index")

    def add_gen_types(self):
        """Agregar el tipo del generador al DataFrame de generadores"""
        # Obtener la generación renovable por bus ETESA
        gen_reference_etesa = pd.read_excel(settings.MERIT_ORDER_PATH, sheet_name="Generadores")
        gen_reference_etesa = gen_reference_etesa[[Gen.bus, Gen.etesa_bus, Gen.id_, Gen.type_]]

        # quitar tildes en columna type_
        gen_reference_etesa[Gen.type_] = (
            gen_reference_etesa[Gen.type_]
            .str.normalize("NFKD")
            .str.encode("ascii", errors="ignore")
            .str.decode("utf-8")
        )

        # merge with the column type_
        self.generators = self.generators.merge(
            gen_reference_etesa,
            on=[Gen.bus, Gen.id_],
            how="left",
        )

        cols = self.generators.columns.tolist()
        cols.insert(2, cols.pop(cols.index(Gen.etesa_bus)))
        cols.insert(6, cols.pop(cols.index(Gen.type_)))
        self.generators = self.generators[cols]

        return

    def activated_gens(self, all_=False, country="PANAMA"):
        # type: (Circuit, bool, str) -> list
        gens = self.generators.copy()
        gens = gens[gens[Gen.status] == 1] if not all_ else gens
        gens = gens[gens[Gen.p_gen] >= 50]
        # No tener en cuenta los Gen Ficticios que se pueden crear como en FIAP
        gens = gens[gens[Gen.bus] <= 100000]
        gens[Bus.area] = gens[Gen.bus].apply(lambda x: self.buses_dict[x][Bus.area])

        activated_gens = list(gens[gens[Bus.area] != "MEXICO"][Gen.bus].unique())
        if country:
            activated_gens = list(gens[gens[Bus.area] == country][Gen.bus].unique())

        return activated_gens

    def parse_contingency_name(self, contingency_name, dict_=True):
        return parse_contingency_name(contingency_name, self.buses_dict, dict_=dict_)
