# -*- coding: utf-8 -*-
import time


class FileManager:
    def __init__(self, psse):
        """
        Inicializa el manejador de archivos con una instancia de Psse.
        """
        self.psse = psse

    def load(self, file_path):
        # type: (str) -> int
        """
        Carga un archivo de estudio en PSSE (.sav o .raw).
        """
        if not file_path.endswith(".sav"):
            ierr = self.psse.psspy.read(0, file_path)
        else:
            ierr = self.psse.psspy.case(file_path)

        # if ierr != 0:
        # raise Exception("Error al leer el archivo: ", file_path)

        return ierr

    def load_sequence(self, file_path):
        return self.psse.psspy.resq(file_path)

    def save(self, file_path):
        # type: (str) -> int
        """
        Guarda el estado actual del estudio en un archivo .sav.
        """
        ierr = self.psse.psspy.save(file_path)
        # if ierr != 0:
        # raise Exception("Error al guardar el archivo: ", file_path)

        return ierr

    def save33(self, file_path):
        # type: (str) -> int
        """
        Guarda el estado actual del estudio en un archivo .raw versión 33.
        """
        ierr = self.psse.psspy.writerawversion(r"""33""", 0, file_path)
        # if ierr != 0:
        # raise Exception("Error al guardar el archivo: ", file_path)

        return ierr
