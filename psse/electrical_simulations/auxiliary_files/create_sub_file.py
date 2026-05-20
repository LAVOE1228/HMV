import os


def text_for_each_item(key, area_filter, complete_text):
    area_text = ["      {} {}\n".format(key.upper(), area) for area in area_filter]
    complete_text += area_text if area_text else []

    return complete_text


def create_txt_by_group(subsystem_filter, number_group):
    text_by_group = []
    group = "   JOIN 'GROUP_{}'\n".format(number_group)
    text_by_group.append(group)

    area = subsystem_filter.get("area", [])
    owner = subsystem_filter.get("owner", [])
    zone = subsystem_filter.get("zone", [])
    buses = subsystem_filter.get("bus", [])

    text_by_group = text_for_each_item("area", area, text_by_group)
    text_by_group = text_for_each_item("owner", owner, text_by_group)
    text_by_group = text_for_each_item("zone", zone, text_by_group)
    text_by_group = text_for_each_item("bus", buses, text_by_group)

    high_voltage = subsystem_filter.get("high_voltage", None)
    low_voltage = subsystem_filter.get("low_voltage", None)
    if high_voltage and low_voltage:
        voltage_text = "      KVRANGE {:.3f} {:.3f}\n".format(low_voltage, high_voltage)
        text_by_group.append(voltage_text)

    text_by_group.append("   END\n")
    return text_by_group


def create_sub_file_txt(dir_path_export, subsystem_filters):
    # read subsystem base
    with open(r"./static/csv/subsystem.sub", "r") as file:
        base_content_file_sub = file.readlines()

    number_group = 1

    for subsystem_filter in subsystem_filters.values():
        text_by_group = create_txt_by_group(subsystem_filter, number_group)
        base_content_file_sub += text_by_group
        number_group += 1
    end_line = "END\n"
    base_content_file_sub.append(end_line)
    base_content_file_sub.append(end_line)
    base_content_file_sub = "".join(base_content_file_sub)

    dir_file_sub = os.path.join(dir_path_export, "subsystem.sub")
    with open(dir_file_sub, "w") as new_file:
        new_file.write(base_content_file_sub)

    return dir_file_sub


# subsystem_filter_2 = {
# 'area': [],
# 'owner': [],
# 'zone': [],
# 'high_voltage': None,
# 'low_voltage': None,
# 'buses': [3268, 3277],
# }
