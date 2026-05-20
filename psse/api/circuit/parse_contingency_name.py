# -*- coding: utf-8 -*-

from models import Line, Bus, Contingency


def parse_contingency_name(contingency_name, buses_dict, dict_=True):

    cont_strip = contingency_name.strip()
    if cont_strip != Contingency.case_base:
        cont_without_singleln = cont_strip.split(" ")[-1]
    else:
        cont_without_singleln = cont_strip

    buses = cont_without_singleln.split("-")

    if len(buses) == 1:
        fromBus, toBus, lastBus = ["", "", ""]
        id_ = ""
    elif len(buses) == 2:
        [fromBus, toBus_id] = buses
        [toBus, id_] = toBus_id.split("(")
        lastBus = ""
    else:
        [fromBus, toBus, lastBus_id] = buses
        [lastBus, id_] = lastBus_id.split("(")

    fromBus = int(fromBus) if fromBus else ""
    toBus = int(toBus) if toBus else ""
    lastBus = int(lastBus) if lastBus else ""
    id_ = id_[:-1] if id_ != "" else ""
    id_ = int(id_) if id_.isdigit() else id_

    from_bus_dict = buses_dict[fromBus]
    to_bus_dict = buses_dict[toBus]
    last_bus_dict = buses_dict[lastBus]

    if dict_:
        return {
            Line.from_: fromBus,
            Line.from_name: from_bus_dict[Bus.name],
            Line.from_kv: from_bus_dict[Bus.vnom],
            Line.to: toBus,
            Line.to_name: to_bus_dict[Bus.name],
            Line.to_kv: to_bus_dict[Bus.vnom],
            Line.last: lastBus,
            Line.last_name: last_bus_dict[Bus.name],
            Line.last_kv: last_bus_dict[Bus.vnom],
            Line.id_: id_,
        }
    else:
        if contingency_name == Contingency.case_base:
            name = Contingency.case_base
        elif last_bus_dict[Bus.name]:
            name = "{}_{}_{}({})".format(
                from_bus_dict[Bus.name],
                to_bus_dict[Bus.name],
                last_bus_dict[Bus.name],
                id_,
            )
        else:
            name = "{}_{}({})".format(
                from_bus_dict[Bus.name],
                to_bus_dict[Bus.name],
                id_,
            )
        return name
