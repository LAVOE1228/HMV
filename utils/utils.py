# -*- coding: utf-8 -*-
import os
import re
import shutil
import pickle
import gzip
import msgpack
import lz4.frame
import pandas as pd
from models import Bus


def str_to_number(s, column_type):
    try:
        if column_type == int:
            int_value = int(s)
            return int_value
        elif column_type == float:
            float_value = float(s)
            return float_value
    except (ValueError, TypeError):
        return s
    return


def create_folder(path):
    """
    Create a folder if it does not exist
    """
    if not os.path.exists(path):
        os.makedirs(path)

    return path


def clear_folder_contents(path):
    # type: (str) -> str
    """
    Remove all files/subfolders inside `path` while keeping the root folder.
    Creates the folder if it does not exist.
    """
    create_folder(path)
    for entry_name in os.listdir(path):
        entry_path = os.path.join(path, entry_name)
        if os.path.isfile(entry_path) or os.path.islink(entry_path):
            os.unlink(entry_path)
        elif os.path.isdir(entry_path):
            shutil.rmtree(entry_path)
    return path


def get_type_file_recursive(path, types, filter_by_name=None):
    files = []
    for root, _, filenames in os.walk(path):
        for filename in filenames:
            extension = filename.split(".")[-1]
            if extension in types:
                files.append(os.path.join(root, filename))

    if filter_by_name:
        files = [file for file in files if filter_by_name in os.path.basename(file)]
    return files


def decode(obj):
    if isinstance(obj, dict):
        return {decode(key): decode(value) for key, value in obj.items()}
    elif isinstance(obj, list):
        return [decode(element) for element in obj]
    elif isinstance(obj, bytes):
        return obj.decode("utf-8")
    else:
        return obj


def save_lz4(data, output_path):
    packed = msgpack.packb(data, use_bin_type=True)
    compressed = lz4.frame.compress(packed)
    with gzip.open(output_path, "wb") as f:
        f.write(compressed)
    return output_path


def load_lz4(file_path):
    with gzip.open(file_path, "rb") as f:
        compressed = f.read()
    packed = lz4.frame.decompress(compressed)
    data = msgpack.unpackb(packed, raw=False, strict_map_key=False)
    return decode(data)


def is_float_string(s):
    try:
        float(s)
        return True
    except:
        return False


def decode_df_utf8(df):
    # Columnas
    """Decode byte-string columns to unicode for Python 2.7 / xlsxwriter compatibility."""
    result = df.copy()
    for col in result.columns:
        if result[col].dtype == object:
            result[col] = result[col].apply(
                lambda v: v.decode("utf-8") if isinstance(v, str) else v
            )
    return result


def ensure_encode_utf8(df):
    # Columnas
    df.columns = [col.encode("utf-8") if isinstance(col, unicode) else col for col in df.columns]

    for col in df.columns:
        if df[col].dtype == object:
            df[col] = df[col].apply(lambda x: x.encode("utf-8") if isinstance(x, unicode) else x)

    return df


def reorder_df_power(df, cols_to_order=[], ascending=True):
    # type: (pd.DataFrame, list, bool) -> pd.DataFrame
    columns_power = df.columns.tolist()
    columns_power = [str(col[1]) + " [MW]" for col in columns_power]

    df.columns = df.columns.droplevel(0)
    df.columns = columns_power
    df = df.reset_index()

    df = df.dropna(subset=columns_power, how="all")

    df.sort_values(
        cols_to_order + columns_power,
        ascending=ascending,
        inplace=True,
        ignore_index=True,
    )

    return df


def filter_paths(paths, ignore_string, *lists_substrings):
    # type: (list[str], str, list[list[str]]) -> list[str]
    filt = []
    # filtro de ignore_string, si aplica
    if ignore_string:
        filt.append(lambda p, ig=ignore_string: ig not in p)
    # un filtro por cada lista de substrings
    for subs in lists_substrings:
        filt.append(lambda p, subs=subs: any(s in p for s in subs))

    # comprehension que aplica todos los filtros
    return [p for p in paths if all(f(p) for f in filt)]


def value_perc(minimo, maximo, porcentaje):
    """
    Devuelve el valor que está en la posición 'porcentaje'%
    del intervalo [minimo, maximo].

    Parámetros:
    - minimo: extremo inferior del intervalo.
    - maximo: extremo superior del intervalo.
    - porcentaje: porcentaje (0–100) dentro del intervalo.

    Retorna:
    - Un float con el valor correspondiente.
    """
    # Aseguramos que porcentaje esté en [0, 100]
    if porcentaje < 0:
        porcentaje = 0
    elif porcentaje > 100:
        porcentaje = 100

    return minimo + (maximo - minimo) * (porcentaje / 100.0)


def has_minimum_errors(file):
    error_file = file.replace(".xlsx", "_error.txt")

    if not os.path.exists(file):
        return False
    elif os.path.exists(error_file):
        return False
    else:
        excel_buses = pd.read_excel(file, sheet_name="Buses")
        out_of_limits = excel_buses[~excel_buses[Bus.vpu].between(0.95, 1.05)]
        is_out_of_limits = 1 if not out_of_limits.empty else 0
        return is_out_of_limits


def filter_by_match(main_list, *other_lists):
    """
    Filtra la lista principal manteniendo solo los elementos que tienen al menos
    un carácter que coincida con algún elemento completo de las otras listas.
    Los filtros se aplican de manera concatenada: la salida de un filtro es la entrada del siguiente.

    Args:
        main_list: Lista de strings a filtrar
        *other_lists: Una o más listas de strings para comparar

    Returns:
        Lista filtrada con elementos de main_list que cumplen la condición
    """
    if not other_lists:
        return main_list

    # Filtrar con la primera lista
    current_list = other_lists[0]
    if not current_list:
        return filter_by_match(main_list, *other_lists[1:])

    result = []
    for main_element in main_list:
        for other_element in current_list:
            if str(other_element).upper() in main_element.upper():
                result.append(main_element)
                break

    # Aplicar recursivamente el resto de listas
    return filter_by_match(result, *other_lists[1:])


class DictWrapper(object):
    def __init__(self, obj):
        self._obj = obj

    def __getitem__(self, key):
        keys = key.split(".")
        val = self._obj
        for k in keys:
            try:
                val = getattr(val, k)
            except AttributeError:
                raise KeyError("'{}' no existe".format(k))
        if hasattr(val, "__dict__"):
            return DictWrapper(val)
        return val

    def __setitem__(self, key, value):
        # Soporta claves anidadas: rlst['qvsize.ncase'] = 5
        keys = key.split(".")
        obj = self._obj
        # Navega hasta el penúltimo nivel
        for k in keys[:-1]:
            try:
                obj = getattr(obj, k)
            except AttributeError:
                raise KeyError("'{}' no existe".format(k))
        # Asigna en el último nivel
        setattr(obj, keys[-1], value)

    def __getattr__(self, key):
        if key == "_obj":
            raise AttributeError(key)
        return getattr(self._obj, key)
