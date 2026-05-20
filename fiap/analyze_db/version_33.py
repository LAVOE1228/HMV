# -*- coding: utf-8 -*-
import os
import pandas as pd
from psse.api import Psse, Circuit
from models import *

from config import settings
from models import MetadataFileName, Countries, Load, ExcelColumns
from utils import get_type_file_recursive, filter_by_match, create_folder, ExcelFormatter


def database_to_33V(years=None, demands=None):
    # Bases de datos a ejecutar
    all_db_files = get_type_file_recursive(settings.DB_DIRECTORY, ["sav"])
    db_files = filter_by_match(all_db_files, years, demands)

    # # Incializar PSSE
    psse = Psse(is_open_psse=True)

    create_folder(settings.VERSION33_DIRECTORY)

    # Correr contingencias
    for db in db_files:
        # Guardar copia de la base de datos carpeta
        psse.files_manager.load(db)

        metafile = MetadataFileName(db)
        file_name = metafile.file_name.replace(".sav", ".raw")
        new_filepath = os.path.join(settings.VERSION33_DIRECTORY, file_name)

        psse.files_manager.save33(new_filepath)

    return
