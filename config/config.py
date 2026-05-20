import os
from dotenv import load_dotenv


class Settings:

    load_dotenv()

    version34 = True
    PSSE_PATH = os.getenv("PSSE_PATH")
    PSSE_PATH_API = os.getenv("PSSE_PATH_API")

    STATIC_DIRECTORY = os.path.join("static")

    DB_DIRECTORY = os.getenv("DB_DIRECTORY", default="./temp/03_input_hmv")
    OUT_DIRECTORY = os.getenv("OUTPUT_DIRECTORY", default="./temp/03_output_hmv")
    # DB_DIRECTORY = os.getenv("DB_DIRECTORY", default="./temp/01_CP/01_input_sin_exportar")
    # OUT_DIRECTORY = os.getenv("OUTPUT_DIRECTORY", default="./temp/01_CP/01_output_sin_exportar")
    # DB_DIRECTORY = os.getenv("DB_DIRECTORY", default="./temp/01_CP/02_input_con_exportar")
    # OUT_DIRECTORY = os.getenv("OUTPUT_DIRECTORY", default="./temp/01_CP/02_output_con_exportar")

    # DB_DIRECTORY = os.getenv("DB_DIRECTORY", default="./temp/02_LP/00_input")
    # OUT_DIRECTORY = os.getenv("OUTPUT_DIRECTORY", default="./temp/02_LP/00_output")
    # DB_DIRECTORY = os.getenv("DB_DIRECTORY", default="./temp/02_LP/01_input_sin_exportar")
    # OUT_DIRECTORY = os.getenv("OUTPUT_DIRECTORY", default="./temp/02_LP/01_output_sin_exportar")
    # DB_DIRECTORY = os.getenv("DB_DIRECTORY", default="./temp/02_LP/02_input_con_exportar")
    # OUT_DIRECTORY = os.getenv("OUTPUT_DIRECTORY", default="./temp/02_LP/02_output_con_exportar")
    # DB_DIRECTORY = os.getenv("DB_DIRECTORY", default="./temp/02_LP/03_baterias_input")
    # OUT_DIRECTORY = os.getenv("OUTPUT_DIRECTORY", default="./temp/02_LP/03_baterias_output")

    # DB_DIRECTORY = os.getenv("DB_DIRECTORY", default="./temp/03_TEST/00_input")
    # DB_DIRECTORY = os.getenv("DB_DIRECTORY", default="./temp/03_TEST/01_input_sin_exportar")
    # DB_DIRECTORY = os.getenv("DB_DIRECTORY", default="./temp/03_TEST/02_input_con_exportar")
    # OUT_DIRECTORY = os.getenv("OUTPUT_DIRECTORY", default="./temp/03_TEST/output_test")

    # DB_DIRECTORY = os.getenv("DB_DIRECTORY", default="./temp/04_CAPACITACION/00_input")
    # OUT_DIRECTORY = os.getenv("OUT_DIRECTORY", default="./temp/04_CAPACITACION/00_output")
    # DYR_FILE_PATH = os.path.join(DB_DIRECTORY, "dinamico.dyr")

    DYR_FILE_PATH = os.path.join("./temp/00_bat", "Dinamico PESIN2025-V3.dyr")
    # DYR_FILE_PATH = "./temp/02_LP/02_output_con_exportar/04_new_dyr_stability/test.dyr"
    # DYR_FILE_PATH = os.path.join(OUT_DIRECTORY, "04_new_dyr_stability/test.dyr")
    DLL_FILE_PATH = os.path.join(DB_DIRECTORY, "PESIN2025-V3.dll")
    MERIT_ORDER_PATH = os.path.join(STATIC_DIRECTORY, "merit_order/merit_order.xlsx")
    INJECTION_BUSES_PATH = os.path.join(STATIC_DIRECTORY, "merit_order/power_buses.xlsx")

    # Directorios de analisis generales
    DB_INFO_DIRECTORY = os.path.join(OUT_DIRECTORY, "00_db_info")
    CONTINGENCY_DIRECTORY = os.path.join(OUT_DIRECTORY, "01_contingencias")
    CONTINGENCY_COMPLETE_DIRECTORY = os.path.join(OUT_DIRECTORY, "01_contingencias_completo")
    SHORT_CIRCUIT_DIRECTORY = os.path.join(OUT_DIRECTORY, "02_short_circuit")
    CURVES_QV_DIRECTORY = os.path.join(OUT_DIRECTORY, "03_curvas_qv")
    STABILITY_DIRECTORY = os.path.join(OUT_DIRECTORY, "04_stability")
    NEW_DYR_STABILITY_DIRECTORY = os.path.join(OUT_DIRECTORY, "04_new_dyr_stability")
    VERSION33_DIRECTORY = os.path.join(OUT_DIRECTORY, "05_version_33")

    # Directorios especifiocs
    MAX_INJECTION_DIRECTORY = os.path.join(OUT_DIRECTORY, "10_max_injection")
    MAX_INJECTION_EXPORT_DIRECTORY = os.path.join(OUT_DIRECTORY, "10_max_injection_export")
    MAX_INJECTION_ZONE_DIRECTORY = os.path.join(OUT_DIRECTORY, "10_max_injection_zone")
    MAX_INJECTION_EXPORT_ZONE_DIRECTORY = os.path.join(OUT_DIRECTORY, "10_max_injection_export_zone")
    POWER_DIRECTORY = os.path.join(OUT_DIRECTORY, "11_power_injection")
    NEW_DB_DIRECTORY = os.path.join(OUT_DIRECTORY, "12_new_case_bases")
    SCR_DIRECTORY = os.path.join(OUT_DIRECTORY, "13_short_circuit")


settings = Settings()
