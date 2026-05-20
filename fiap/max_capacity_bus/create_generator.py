# # -*- coding: utf-8 -*-
# from psse.api import Psse, Circuit
# from models import Bus


# class CreateGenerator:

#     def __init__(self, psse):
#         # type: (Psse) -> None
#         self.psse = psse
#         self.circuit = Circuit(psse, load_data=True)

#         return

#     def create_generator(self, bus_num, id_="99", max_power=10000.0, tr2=False, fp=0.95):
#         # type: (int, str, float, bool, float) -> int
#         """
#         Crear un generador en el bus especificado
#         """
#         if tr2:
#             new_bus = self.create_generator_tr2(bus_num, id_, max_power, fp)
#             return new_bus

#         bus_voltage = round(self.bus_voltage(bus_num), 4)

#         self.psse.psspy.bus_chng_4(
#             bus_num,
#             0,
#             [2, self.psse._i, self.psse._i, self.psse._i],
#             [self.psse._f] * 7,
#             self.psse._s,
#         )  # Cambiar el tipo de Bus a Generator

#         self.psse.psspy.plant_data_4(
#             bus_num,
#             0,
#             [self.psse._i, self.psse._i],
#             [bus_voltage, self.psse._f],
#         )  # Agregar una planta

#         self.psse.psspy.machine_data_2(
#             bus_num,
#             id_,
#             [self.psse._i] * 5 + [2],
#             # [0, 0, 0, 0, 10000, 0] + [1000.0] + [self.psse._f] * 9 + [1],
#             [0, 0, 0, 0, max_power, 0] + [max_power] + [self.psse._f] * 9 + [fp],
#         )  # Agregar una maquina

#         return bus_num

#     def create_generator_tr2(self, bus_num, id_="99", max_power=10000.0, fp=0.95):
#         # type: (int, str, float, float) -> int
#         """
#         Crear un generador en el bus especificado
#         """
#         bus_new_num = bus_num + int(id_) + 100000
#         bus_voltage = round(self.bus_voltage(bus_num), 4)

#         self.psse.psspy.bus_data_4(
#             bus_new_num,
#             0,
#             [2, 6, 1, 1],  # code, area, zone, owner
#             [13.2, 1.0, 0.0, 1.1, 0.9, 1.1, 0.9],
#             str(bus_num) + "  " + str(id_),
#         )

#         self.psse.psspy.two_winding_data_6(
#             bus_new_num,
#             bus_num,
#             r"""1""",
#             [1, bus_new_num, 1, 0, 0, 0, 33, 0, bus_new_num, 0, 0, 1, 0, 1, 1, 1],
#             [
#                 0.0,
#                 0.0001,
#                 100.0,
#                 1.0,
#                 0.0,
#                 0.0,
#                 1.0,
#                 0.0,
#                 1.0,
#                 1.0,
#                 1.0,
#                 1.0,
#                 0.0,
#                 0.0,
#                 1.1,
#                 0.9,
#                 1.1,
#                 0.9,
#                 0.0,
#                 0.0,
#                 0.0,
#             ],
#             [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
#             "",
#             "",
#         )

#         self.psse.psspy.plant_data_4(
#             bus_new_num,
#             0,
#             [self.psse._i, self.psse._i],
#             [bus_voltage, self.psse._f],
#         )  # Agregar una planta

#         self.psse.psspy.machine_data_2(
#             bus_new_num,
#             id_,
#             [self.psse._i] * 5 + [2],
#             [0, 0, 0, 0, max_power, 0] + [max_power] + [self.psse._f] * 9 + [fp],
#         )  # Agregar una maquina

#         return bus_new_num

#     def set_generator_power(self, bus_num, bus_id="1", p_gen=0.0, status=1, p_max=None):
#         """
#         Cambiar la potencia de salida de un generador
#         """
#         # type: (int, str, float, int, float|None) -> None
#         if p_max == None:
#             p_max = self.psse._f

#         self.psse.psspy.machine_data_2(
#             bus_num,
#             bus_id,
#             [status] + [self.psse._i] * 5,
#             [p_gen, self.psse._f, self.psse._f, self.psse._f, p_max, self.psse._f, p_max]
#             + [self.psse._f] * 10,
#         )
#         return

#     def change_slack(self, bus_num: int, old_slack_bus: int = 6264):
#         """
#         Cambiar el generador slack al generador en el bus especificado
#         """
#         self.psse.psspy.bus_chng_4(
#             bus_num,
#             0,
#             [3, self.psse._i, self.psse._i, self.psse._i],
#             [self.psse._f] * 7,
#             self.psse._s,
#         )  # Cambiar el tipo de Bus a Generator

#         self.psse.psspy.bus_chng_4(
#             old_slack_bus,
#             0,
#             [2, self.psse._i, self.psse._i, self.psse._i],
#             [self.psse._f] * 7,
#             self.psse._s,
#         )  # Cambiar el tipo de Bus a Generator

#         return

#     def power(self, bus_num: int, gen_id: str = "1"):
#         _, power = self.psse.psspy.macdt2(bus_num, gen_id, "PQ")
#         return power.real

#     def min_power(self, bus_num: int, gen_id: str = "1"):
#         _, p_min = self.psse.psspy.macdat(bus_num, gen_id, "PMIN")
#         return p_min

#     def status(self, bus_num: int, gen_id: str = "1"):
#         _, status = self.psse.psspy.macint(bus_num, gen_id, "STATUS")
#         return status

#     def bus_name(self, bus_num: int):
#         return self.circuit.buses_dict[bus_num][Bus.name].strip()

#     def bus_area(self, bus_num: int):
#         return self.circuit.buses_dict[bus_num][Bus.area]

#     def bus_owner(self, bus_num: int):
#         return self.circuit.buses_dict[bus_num][Bus.owner]

#     def bus_zone(self, bus_num: int):
#         return self.circuit.buses_dict[bus_num][Bus.zone]

#     def bus_voltage(self, bus_num: int):
#         return self.circuit.buses_dict[bus_num][Bus.vpu]
