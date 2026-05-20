# -*- coding: utf-8 -*-
import os
import pandas as pd

from psse.api import Psse
from psse.electrical_simulations.load_flow import LoadFlowAnalysis
from config import settings
from models import Bus, Line, MetadataFileName
from utils import get_type_file_recursive, filter_by_match, create_folder, ExcelFormatter


_LOADING_A = "Loading % A"
_LOSSES_MW = "Perdidas MW"


def get_load_flow_results(subsystem_filter=None, years=None, demands=None):
    output_dir = os.path.join(settings.OUT_DIRECTORY, "Flujo_Carga")
    create_folder(output_dir)

    all_db_files = get_type_file_recursive(settings.DB_DIRECTORY, ["sav"])
    db_files = filter_by_match(all_db_files, years, demands)

    owners_of_interest = []
    if subsystem_filter:
        for filter_data in subsystem_filter.values():
            owners_of_interest.extend(filter_data.get("owner", []))

    psse = Psse(is_open_psse=True)
    lf = LoadFlowAnalysis(psse)

    all_branches = pd.DataFrame()
    all_buses = pd.DataFrame()

    for db in db_files:
        psse.files_manager.load(db)
        db_name = os.path.basename(db).replace(".sav", "")
        lf.run()

        owner_map = _get_owner_map(psse)
        branches = _get_branches(psse, owner_map, owners_of_interest)
        buses = _get_buses(psse, owner_map, owners_of_interest)

        metadata = MetadataFileName(db)
        all_branches = pd.concat(
            [all_branches, metadata.add_excel_metadata(branches)], ignore_index=True
        )
        all_buses = pd.concat(
            [all_buses, metadata.add_excel_metadata(buses)], ignore_index=True
        )

        _save_excel(os.path.join(output_dir, db_name + ".xlsx"), branches, buses)
        print("Flujo_Carga guardado: {}".format(db_name))

    _save_excel(
        os.path.join(output_dir, "Resultados_Consolidados.xlsx"), all_branches, all_buses
    )
    print("Consolidado guardado: Resultados_Consolidados.xlsx")


def _get_owner_map(psse):
    _, owner_numbers = psse.psspy.aownerint(-1, 2, "NUMBER")
    _, owner_names = psse.psspy.aownerchar(-1, 2, "OWNERNAME")
    names = [n.strip() for n in owner_names[0] if n is not None]
    return dict(zip(owner_numbers[0], names))


def _get_branches(psse, owner_map, owners_of_interest):
    _, brn_int = psse.psspy.abrnint(flag=2, string=["STATUS", "FROMNUMBER", "TONUMBER", "OWN1"])
    _, brn_char = psse.psspy.abrnchar(flag=2, string=["ID", "FROMNAME", "TONAME"])
    _, brn_real = psse.psspy.abrnreal(flag=2, string=["RATEA", "MVA"])

    lines = pd.DataFrame({
        "status": brn_int[0],
        "_owner_num": brn_int[3],
        Line.from_: brn_int[1],
        Line.from_name: [n.strip() for n in brn_char[1]],
        Line.to: brn_int[2],
        Line.to_name: [n.strip() for n in brn_char[2]],
        Line.id_: [i.strip() for i in brn_char[0]],
        Line.rate_a: brn_real[0],
        Line.loading_mva: brn_real[1],
    })
    lines = lines[lines["status"] == 1].drop(columns=["status"]).reset_index(drop=True)

    _, tr2_int = psse.psspy.atrnint(flag=2, string=["STATUS", "FROMNUMBER", "TONUMBER", "OWN1"])
    _, tr2_char = psse.psspy.atrnchar(flag=2, string=["ID", "FROMNAME", "TONAME"])
    _, tr2_real = psse.psspy.atrnreal(flag=2, string=["RATEA", "MVA"])

    trs = pd.DataFrame({
        "status": tr2_int[0],
        "_owner_num": tr2_int[3],
        Line.from_: tr2_int[1],
        Line.from_name: [n.strip() for n in tr2_char[1]],
        Line.to: tr2_int[2],
        Line.to_name: [n.strip() for n in tr2_char[2]],
        Line.id_: [i.strip() for i in tr2_char[0]],
        Line.rate_a: tr2_real[0],
        Line.loading_mva: tr2_real[1],
    })
    trs = trs[trs["status"] == 1].drop(columns=["status"]).reset_index(drop=True)

    branches = pd.concat([lines, trs], ignore_index=True)

    if owners_of_interest:
        branches = branches[branches["_owner_num"].isin(owners_of_interest)].reset_index(drop=True)

    branches.insert(0, Line.owner, branches["_owner_num"].map(lambda x: owner_map.get(x, str(x))))
    branches = branches.drop(columns=["_owner_num"])

    rate_a_safe = branches[Line.rate_a].replace(0, float("nan"))
    branches[_LOADING_A] = branches[Line.loading_mva] / rate_a_safe * 100

    # Pérdidas: brnflo devuelve P+jQ en el extremo from; losses = P_from + P_to
    losses_list = []
    for _, row in branches.iterrows():
        i = int(row[Line.from_])
        j = int(row[Line.to])
        ckt = str(row[Line.id_])
        _, flo_from = psse.psspy.brnflo(i, j, ckt)
        _, flo_to = psse.psspy.brnflo(j, i, ckt)
        if flo_from is not None and flo_to is not None:
            losses_list.append(flo_from.real + flo_to.real)
        else:
            losses_list.append(float("nan"))
    branches[_LOSSES_MW] = losses_list

    return branches


def _get_buses(psse, owner_map, owners_of_interest):
    _, bus_int = psse.psspy.abusint(-1, flag=2, string=["NUMBER", "OWNER"])
    _, bus_char = psse.psspy.abuschar(-1, flag=2, string=["NAME"])
    _, bus_real = psse.psspy.abusreal(-1, flag=2, string=["BASE", "PU"])

    buses = pd.DataFrame({
        "_owner_num": bus_int[1],
        Bus.number: bus_int[0],
        Bus.name: [n.strip() for n in bus_char[0]],
        Bus.vnom: bus_real[0],
        Bus.vpu: bus_real[1],
    })

    if owners_of_interest:
        buses = buses[buses["_owner_num"].isin(owners_of_interest)].reset_index(drop=True)

    buses.insert(0, Bus.owner, buses["_owner_num"].map(lambda x: owner_map.get(x, str(x))))
    buses = buses.drop(columns=["_owner_num"])

    return buses


def _save_excel(path, branches, buses):
    ef = ExcelFormatter(path)
    ef.add_sheet(
        branches,
        "Branches",
        float_cols=[Line.rate_a, Line.loading_mva, _LOADING_A, _LOSSES_MW],
    )
    ef.add_sheet(
        buses,
        "Buses",
        float_cols=[Bus.vnom, Bus.vpu],
        number_cols=[Bus.number],
    )
    ef.save()
