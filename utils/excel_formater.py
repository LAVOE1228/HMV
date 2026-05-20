# -*- coding: utf-8 -*-
import sys
import pandas as pd
from models import Bus
from utils import decode_df_utf8

# Python 2/3 compatibility
if sys.version_info[0] >= 3:
    unicode = str


class ExcelFormatter(object):

    def __init__(self, output_path):
        # type: (str) -> None
        """
        Abre (o crea) un libro de Excel para ir añadiendo hojas.
        """
        self.output_path = output_path
        # engine xlsxwriter para formateos avanzados
        self.writer = pd.ExcelWriter(self.output_path, engine="xlsxwriter")
        self.book = self.writer.book

    def _col_letter(self, idx):
        # type: (int) -> str
        """
        Convierte un índice 0-based en la letra de columna Excel (A, B, ..., Z, AA, AB, ...).
        """
        letters = ""
        while idx >= 0:
            letters = chr(idx % 26 + ord("A")) + letters
            idx = idx // 26 - 1
        return letters

    def add_sheet(
        self,
        df,
        sheet_name,
        float_cols=None,
        number_cols=None,
        no_width_cols=None,
        index=False,
        ensure_unicode=False,
    ):
        # type: (pd.DataFrame, str, list|None, list|None, list|None, bool, bool) -> None
        """
        Añade una hoja al libro abierto con formateo automático.

        :param df: DataFrame a escribir.
        :param sheet_name: Nombre de la hoja.
        :param float_cols: lista de columnas que deben mostrarse con 2 decimales.
        :param number_cols: lista de columnas que deben convertirse a tipo numérico.
        :param no_width_cols: lista de columnas que NO deben autoajustar ancho.
        """
        if ensure_unicode:
            df = decode_df_utf8(df)

        # Ensure all column names are unicode for Python 2.7 compatibility
        def to_unicode(col):
            if isinstance(col, unicode):
                return col
            elif isinstance(col, str):
                return col.decode("utf-8", errors="ignore")
            else:
                return unicode(col)

        # Convert sheet_name to unicode for Python 2.7 compatibility with xlsxwriter
        sheet_name = to_unicode(sheet_name)

        df.columns = [to_unicode(col) for col in df.columns]

        float_cols = float_cols or []
        number_cols = number_cols or []
        no_width_cols = no_width_cols or []

        # Convert column lists to unicode as well
        float_cols = [to_unicode(col) for col in float_cols]
        number_cols = [to_unicode(col) for col in number_cols]
        no_width_cols = [to_unicode(col) for col in no_width_cols]

        # convertir a numérico donde toque
        for col in number_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")

        # escribir datos sin encabezado (empezando en fila 2 de Excel)
        if index:
            df.reset_index(inplace=True, drop=False)
        df.to_excel(self.writer, sheet_name=sheet_name, index=False, header=False, startrow=1)
        ws = self.writer.sheets[sheet_name]

        # formatos
        header_fmt = self.book.add_format(
            {
                "bold": True,
                "text_wrap": True,
                "valign": "center",
                "fg_color": "#4F81BD",
                "font_color": "white",
                "border": 1,
                "align": "center",
            }
        )
        text_fmt = self.book.add_format({"border": 1, "align": "center", "valign": "vcenter"})
        float_fmt = self.book.add_format(
            {"num_format": "0.00", "border": 1, "align": "center", "valign": "vcenter"}
        )
        float_fmt_long = self.book.add_format(
            {"num_format": "0.0000", "border": 1, "align": "center", "valign": "vcenter"}
        )
        int_fmt = self.book.add_format(
            {"num_format": "0", "border": 1, "align": "center", "valign": "vcenter"}
        )

        # escribir encabezados manualmente en fila 1 de Excel (índice 0)
        for col_idx, col_name in enumerate(df.columns):
            ws.write(0, col_idx, col_name, header_fmt)

        # autoajustar anchuras y aplicar formato celda a celda
        nrows, ncols = df.shape
        for i, col in enumerate(df.columns):
            if col in no_width_cols:
                continue

            if col in float_cols:
                float_cast = "{:.2f}" if col not in [Bus.vpu] else "{:.4f}"
                lens = (
                    df[col]
                    .dropna()
                    .map(lambda x: len(float_cast.format(x)) if type(x) in [float, int] else 0)
                )
                fmt = float_fmt if col not in [Bus.vpu] else float_fmt_long
            elif col in number_cols:
                lens = df[col].dropna().map(lambda x: len(str(int(x))))
                fmt = int_fmt
            else:

                def safe_unicode_len(x):
                    if x is None:
                        return 0
                    if isinstance(x, unicode):
                        return len(x)
                    elif isinstance(x, str):
                        return len(x.decode("utf-8", errors="ignore"))
                    else:
                        return len(unicode(x))

                lens = df[col].apply(safe_unicode_len)
                fmt = text_fmt

            max_len = max(lens.max() if not lens.empty else 0, len(col))
            ws.set_column(i, i, max_len + 2, fmt)

        # definir el rango de la tabla (incluye encabezado en fila 1)
        start = "A1"
        end_col = self._col_letter(ncols - 1)
        end = "{}{}".format(end_col, nrows + 1)

        ws.add_table(
            start + ":" + end,
            {
                "style": "Table Style Medium 2",
                "header_row": True,
                "columns": [{"header": h} for h in df.columns],
            },
        )
        ws.freeze_panes(1, 0)

    def save(self):
        # type: () -> None
        """
        Guarda (cierra) el archivo de Excel.
        """
        self.writer.close()


# Example

# ef = ExcelFormatter(self.redisp_excel_path)
# ef.add_sheet(
#     df=df_transfer, sheet_name="Transfer", number_cols=list(df_transfer.columns), index=True
# )
# ef.add_sheet(df=buses, sheet_name="Buses", float_cols=[Bus.vnom, Bus.vpu])
# for df, sheet_name in [
#     (dispatch_df, "Despacho"),
#     (df_upper_old, "SubidaInit"),
#     (df_upper_new, "SubidaEnd"),
#     (df_lower_old, "BajadaInit"),
#     (df_lower_new, "BajadaEnd"),
# ]:
#     ef.add_sheet(
#         df=df,
#         sheet_name=sheet_name,
#         ensure_unicode=True,
#         no_width_cols=[ExcelColumns.observ],
#         float_cols=[
#             Gen.p_gen,
#             Gen.p_min,
#             Gen.p_max,
#             Gen.q_gen,
#             ExcelColumns.p_disponible,
#         ],
#     )
# ef.save()
