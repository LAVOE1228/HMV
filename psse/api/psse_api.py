# -*- coding: utf-8 -*-
import sys
import os

from utils import *
from config import settings
from .io import FileManager
from .circuit import Circuit


class Psse:

    def __init__(self, is_open_psse=True, report=False):
        self.is_psse_open = is_open_psse
        self.report = report
        if is_open_psse:
            self.open_psse()
        self.files_manager = FileManager(self)
        self.default_values()

    def circuit(self):
        # type: () -> Circuit
        return Circuit(self, load_data=True)

    def open_psse(self):
        """
        Funcion para abrir el PSS-E
        """
        sys.path.insert(0, settings.PSSE_PATH)
        sys.path.insert(0, settings.PSSE_PATH_API)
        if settings.PSSE_PATH not in os.environ["PATH"]:
            os.environ["PATH"] += ";" + settings.PSSE_PATH

        if sys.version_info[0] >= 3:
            import psse34

        import redirect
        import psspy
        import pssarrays
        import dyntools

        self.redirect = redirect
        redirect.psse2py()
        self.psspy = psspy
        psspy.throwPsseExceptions = True
        self.pssarrays = pssarrays
        self.dyntools = dyntools
        self.psspy.psseinit(100000)
        self.default_values()

        return

    def default_values(self):
        if self.is_psse_open:
            self._i = self.psspy.getdefaultint()  # type: int
            self._f = self.psspy.getdefaultreal()  # type: float
            self._s = self.psspy.getdefaultchar()  # type: str
        else:
            self._i = 0
            self._f = 0.0
            self._s = ""
