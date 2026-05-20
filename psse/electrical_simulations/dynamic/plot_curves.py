# coding=utf-8
import os
import time
import shutil
from multiprocessing import Pool

import pandas as pd
import plotly.graph_objects as go
from PyPDF2 import PdfMerger  # type: ignore

from utils import create_folder, COLORS
from psse import *
from models import *


class PlotCurvesDynamic(object):

    def __init__(self, project_name):
        # type: (str) -> None
        self.project_name = project_name
        return

    def export_plots(self, excel_path_results, db_name, use_multiprocessing=False):
        # type: (str, str, bool) -> None
        """
        Exporta gráficos desde un archivo Excel con resultados dinámicos.

        Args:
            excel_path_results: Ruta al archivo Excel con los resultados
            db_name: Nombre de la base de datos
            use_multiprocessing: Si True, usa multiprocessing (puede causar problemas con Kaleido)
                                Si False, procesa secuencialmente (más estable)
        """
        self.db_name = db_name
        excel_file = pd.ExcelFile(excel_path_results)
        sheet_names = excel_file.sheet_names

        self.output_dir = os.path.dirname(excel_path_results)
        if not os.path.exists(excel_path_results):
            return

        if use_multiprocessing:
            # Reducir número de procesos para evitar sobrecarga de Kaleido
            num_processes = min(5, len(sheet_names))  # Máximo 5 procesos
            with Pool(processes=num_processes) as pool:
                pool.starmap(
                    self._process_sheet, [(sheet, excel_path_results) for sheet in sheet_names]
                )
        else:
            # Procesamiento secuencial (RECOMENDADO para estabilidad)
            for sheet in sheet_names:
                self._process_sheet(str(sheet), excel_path_results)

        self.create_pdf_report(excel_path_results.replace(".xlsx", ".pdf"))

        return

    def _process_sheet(self, sheet, excel_path_results):
        # type: (str, str) -> None
        """Procesa una hoja del Excel y genera los gráficos"""
        output_directory = os.path.join(self.output_dir, str(sheet))
        create_folder(output_directory)

        fault_results_df = pd.read_excel(excel_path_results, sheet_name=sheet)

        # iterate over monitoring elements
        time = fault_results_df["Time(s)"].values

        for column_name in fault_results_df.columns:

            if column_name == "Time(s)":
                continue

            # No sobrescribir gráficos ya existentes
            svg_output_path = os.path.join(output_directory, column_name + ".svg")
            if os.path.exists(svg_output_path):
                continue

            print(f"Exportando gráfico: {svg_output_path}")

            # Separar el nombre del elemento y la unidad
            monitoring_element, unit = column_name.rsplit("_", 1)

            metadata_db = MetadataFileName(self.db_name)
            title = "<b><span style='font-size:20px'>{} {} {}</span></b><br><span style='font-size:16px'>Contingencia: {}<br>Elemento Monitoreado: {}</span>".format(
                metadata_db.year.upper(),
                metadata_db.demand.upper(),  # type: ignore
                metadata_db.season.upper(),  # type: ignore
                sheet,
                monitoring_element,
            )

            data = {
                "time": time,
                "data": fault_results_df[column_name].values,
                "title": title,
                "title_y": self.change_unit_names(unit),
                "title_x": "Tiempo (s)",
            }

            self.export_image(data, svg_output_path, "HZ" in unit.upper())

        return

    def export_image(self, data, output_path, is_frecuency=False):
        # type: (dict, str, bool) -> None
        """
        Crea y exporta un gráfico SVG/PDF a partir de los datos proporcionados.

        Args:
            data: Diccionario con keys: 'time', 'data', 'title', 'title_y', 'title_x'
            output_path: Ruta donde se guardará el archivo SVG
            is_frecuency: Si es True, ajusta los valores de frecuencia sumando 60
        """
        # Usar el método unificado para crear la figura
        fig = self._create_figure(data, is_frecuency)

        # Guardar con manejo mejorado de errores para evitar "unclean kill browser"
        max_retries = 3
        retry_delay = 0.5  # segundos

        for attempt in range(max_retries):
            try:
                # Añadir pequeño delay para evitar sobrecarga de Kaleido
                if attempt > 0:
                    time.sleep(retry_delay * attempt)

                # Guardar SVG
                fig.write_image(output_path, engine="kaleido")

                # Guardar PDF
                pdf_path = output_path.replace(".svg", ".pdf")
                fig.write_image(pdf_path, engine="kaleido")

                # Éxito - salir del loop
                break

            except Exception as e:
                if attempt < max_retries - 1:
                    print(
                        f"⚠️ Intento {attempt + 1}/{max_retries} falló para {output_path}: {str(e)}"
                    )
                    print(f"   Reintentando en {retry_delay * (attempt + 1)} segundos...")
                else:
                    print(
                        f"❌ Error al guardar imagen {output_path} después de {max_retries} intentos: {str(e)}"
                    )

        # Liberar recursos explícitamente
        fig.data = []
        del fig

        # Pequeña pausa para permitir que Kaleido limpie recursos
        time.sleep(0.1)

        return

    def create_pdf_report(self, output_pdf):
        # type: (str) -> None
        """
        Combina todos los archivos PDF del directorio en un solo archivo PDF.
        El nombre del PDF final es el nombre de la base de datos (nombre del directorio).
        """
        if os.path.exists(output_pdf):
            return

        # Obtener todos los archivos PDF en el directorio
        pdf_files = self.find_pdfs(os.path.dirname(output_pdf))

        if not pdf_files:
            print("No se encontraron archivos PDF para combinar")
            return

        # Crear el merger y combinar todos los PDFs
        merger = PdfMerger()

        for pdf_file in pdf_files:
            # Evitar agregar el reporte final si ya existe
            if pdf_file != output_pdf:
                merger.append(pdf_file)

        # Guardar el PDF combinado
        merger.write(output_pdf)
        merger.close()

        return

    def find_pdfs(self, root_dir):
        pdf_files = []
        for root, _, files in os.walk(root_dir):
            for name in files:
                if name.lower().endswith(".pdf"):
                    pdf_files.append(os.path.join(root, name))
        return pdf_files

    def export_html_report(self, excel_path_results, db_name):
        # type: (str, str) -> None
        """
        Exporta todas las gráficas en un solo archivo HTML interactivo.

        Args:
            excel_path_results: Ruta al archivo Excel con los resultados
            db_name: Nombre de la base de datos
        """
        output_path = excel_path_results.replace(".xlsx", ".html")

        if not os.path.exists(excel_path_results):
            # Si existen solo dos archivos dentro del directorio, eliminarlo
            if len(os.listdir(os.path.dirname(excel_path_results))) <= 2:
                shutil.rmtree(os.path.dirname(excel_path_results))
            return

        # if os.path.exists(output_path):
        # return

        self.db_name = db_name
        excel_file = pd.ExcelFile(excel_path_results)
        sheet_names = excel_file.sheet_names
        self.output_dir = os.path.dirname(excel_path_results)

        # Construir navegación
        nav_links = " ".join(
            ['<a href="#sheet_{}">{}</a>'.format(i, sheet) for i, sheet in enumerate(sheet_names)]
        )

        # Abrir archivo para escritura incremental (soluciona MemoryError)
        with open(output_path, "w", encoding="utf-8") as f:
            # Escribir encabezado HTML
            f.write(self._build_html_header(db_name, nav_links))

            # Contador para IDs únicos de gráficas
            plot_id = 0

            # Procesar cada hoja (contingencia)
            for sheet_idx, sheet in enumerate(sheet_names):
                print(f"Procesando contingencia: {sheet}")

                fault_results_df = pd.read_excel(excel_path_results, sheet_name=sheet)
                time = fault_results_df["Time(s)"].values

                # Iniciar sección de contingencia
                f.write('<div class="contingency-section" id="sheet_{}">\n'.format(sheet_idx))
                f.write('<div class="contingency-title">{}</div>\n'.format(sheet))

                # Iterar sobre las columnas (elementos monitoreados)
                for column_name in fault_results_df.columns:
                    if column_name == "Time(s)":
                        continue

                    # Separar el nombre del elemento y la unidad
                    monitoring_element, unit = column_name.rsplit("_", 1)

                    # Construir título
                    metadata_db = MetadataFileName(self.db_name)
                    title = (
                        "<b><span style='font-size:20px'>{} {} {} {}</span></b>"
                        "<br><span style='font-size:16px'>Contingencia: {}<br>"
                        "Elemento Monitoreado: {}</span>"
                    ).format(
                        metadata_db.year.upper(),
                        metadata_db.demand.upper(),  # type: ignore
                        metadata_db.season.upper(),  # type: ignore
                        self.project_name,
                        sheet,
                        monitoring_element,
                    )

                    data = {
                        "time": time,
                        "data": fault_results_df[column_name].values,
                        "title": title,
                        "title_y": self.change_unit_names(unit),
                        "title_x": "Tiempo (s)",
                    }

                    # Crear gráfica
                    is_frecuency = "HZ" in unit.upper()
                    fig = self._create_figure(data, is_frecuency)

                    # Escribir div y script para la gráfica directamente
                    f.write('<div class="plot-container">\n')
                    f.write('<div id="plot_{}"></div>\n'.format(plot_id))
                    f.write("</div>\n")

                    f.write("<script>\n")
                    f.write("var plot_data_{} = {};\n".format(plot_id, fig.to_json()))
                    f.write("var config_{} = {{\n".format(plot_id))
                    f.write("    toImageButtonOptions: {\n")
                    f.write("        format: 'svg',\n")
                    f.write("        filename: '{}'\n".format(monitoring_element.replace(" ", "_")))
                    f.write("    }\n")
                    f.write("};\n")
                    f.write(
                        "Plotly.newPlot('plot_{}', plot_data_{}.data, plot_data_{}.layout, config_{});\n".format(
                            plot_id, plot_id, plot_id, plot_id
                        )
                    )
                    f.write("</script>\n")

                    plot_id += 1

                # Cerrar sección de contingencia
                f.write("</div>\n")

            # Cerrar HTML
            f.write("    </div>\n</body>\n</html>\n")

        print(f"\n✅ Reporte HTML generado exitosamente: {output_path}")
        return

    def _build_html_header(self, db_name, nav_links):
        # type: (str, str) -> str
        """
        Construye el encabezado HTML del reporte.
        """
        return self.template_html.format(db_name=db_name, nav_links=nav_links)

    def _create_figure(self, data, is_frecuency=False):
        # type: (dict, bool) -> go.Figure
        """
        Crea una figura de Plotly a partir de los datos proporcionados.

        Args:
            data: Diccionario con keys: 'time', 'data', 'title', 'title_y', 'title_x'
            is_frecuency: Si es True, ajusta los valores de frecuencia sumando 60

        Returns:
            Figura de Plotly
        """
        # Convertir explícitamente a lista para asegurar compatibilidad con JSON
        time_data = list(data["time"])
        plot_data = list(data["data"])

        if is_frecuency:
            plot_data = [(1 + float(val)) * 60.0 for val in plot_data]

        # Crear figura simple
        fig = go.Figure()

        # Agregar línea con los datos
        fig.add_trace(
            go.Scatter(
                x=time_data,
                y=plot_data,
                mode="lines",
                line=dict(width=2, color=COLORS[0]),
                name="Valor",
            )
        )

        # Calcular rango del eje Y si es frecuencia
        y_min = min(plot_data)
        y_max = max(plot_data)
        y_center = (y_min + y_max) / 2
        y_range = y_max - y_min
        # Ampliar el rango por factor 0.9 a 1.1
        y_range_expanded = y_range * 1.1
        yaxis_config = {"title": data["title_y"]}
        if is_frecuency and len(plot_data) > 0:
            yaxis_config["range"] = [y_min - 0.1, y_max + 0.1]
        elif "mw" in data["title_y"].lower():
            yaxis_config["range"] = [y_min - 5, y_max + 5]
        elif "p.u" in data["title_y"].lower():
            yaxis_config["range"] = [y_min - 0.1, y_max + 0.1]

        # Configurar layout simple
        fig.update_layout(
            title={"text": data["title"], "x": 0.5, "xanchor": "center", "font": {"size": 16}},
            xaxis_title=data["title_x"],
            yaxis=yaxis_config,
            font={"size": 12},
            width=1000,
            height=600,
            template="plotly_white",
            showlegend=False,
        )

        return fig

    def change_unit_names(self, unit):
        # type: (str) -> str
        """
        Cambia los nombres de las unidades a un formato más legible.

        Args:
            unit: Nombre original de la unidad

        Returns:
            Nombre modificado de la unidad
        """
        unit_mappings = {
            "F[HZ]": "Frecuencia (Hz)",
            "V[P.U.]": "Voltaje (p.u.)",
            "ANGLE[DEG]": "Ángulo Rotor (°)",
            "PELEC[P.U.]": "Potencia (p.u.)",
            "P[MW]": "Potencia (MW)",
        }

        return unit_mappings.get(unit.upper(), unit)

    @property
    def template_html(self):
        # type: () -> str
        """
        Retorna una plantilla HTML básica para los reportes.
        """
        template = """
        <!DOCTYPE html>
            <html lang="es">
            <head>
                <meta charset="UTF-8">
                <meta name="viewport" content="width=device-width, initial-scale=1.0">
                <title>Reporte Dinámico - {db_name}</title>
                <script src="https://cdn.plot.ly/plotly-2.27.0.min.js"></script>
                <style>
                    body {{
                        font-family: Arial, sans-serif;
                        margin: 0;
                        padding: 20px;
                        background-color: #f5f5f5;
                    }}
                    .header {{
                        text-align: center;
                        padding: 20px;
                        background-color: #2c3e50;
                        color: white;
                        margin-bottom: 30px;
                    }}
                    .contingency-section {{
                        background-color: white;
                        padding: 20px;
                        margin-bottom: 30px;
                        border-radius: 8px;
                        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
                    }}
                    .contingency-title {{
                        font-size: 24px;
                        font-weight: bold;
                        color: #2c3e50;
                        margin-bottom: 20px;
                        padding-bottom: 10px;
                        border-bottom: 3px solid #3498db;
                    }}
                    .plot-container {{
                        margin: 0 auto 30px auto;
                        background-color: white;
                        padding: 15px;
                        border-radius: 5px;
                        box-shadow: 0 1px 3px rgba(0,0,0,0.1);
                        max-width: 1030px;
                        display: flex;
                        justify-content: center;
                    }}
                    .plot-container > div {{
                        width: 100%;
                    }}
                    .nav-menu {{
                        position: sticky;
                        top: 0;
                        background-color: #34495e;
                        padding: 15px;
                        z-index: 1000;
                        box-shadow: 0 2px 5px rgba(0,0,0,0.2);
                    }}
                    .nav-menu a {{
                        color: white;
                        text-decoration: none;
                        margin-right: 20px;
                        padding: 8px 15px;
                        border-radius: 4px;
                        transition: background-color 0.3s;
                    }}
                    .nav-menu a:hover {{
                        background-color: #3498db;
                    }}
                </style>
            </head>
            <body>
                <div class="header">
                    <h1>Reporte de Simulaciones Dinámicas</h1>
                    <p>{db_name}</p>
                </div>
                <div class="nav-menu">
                    <strong style="color: white;">Navegación:</strong>
                    {nav_links}
                </div>
                <div class="content">
        """
        return template
