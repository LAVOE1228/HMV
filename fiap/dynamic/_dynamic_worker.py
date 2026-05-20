"""
Standalone worker script for dynamic analysis.
Called by run_dynamic.py in a subprocess so that PSSE native crashes
don't kill the parent process. Receives a JSON config file path as argv[1].
"""

import json
import os
import sys

# Add project root to path so local modules (psse, models, config, utils) are importable
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from psse.api import Psse
from psse.electrical_simulations.dynamic import DynamicSimulation


def main():
    config_path = sys.argv[1]
    with open(config_path, "r") as f:
        cfg = json.load(f)

    psse = Psse(is_open_psse=True)
    psse.files_manager.load(cfg["db_path"])

    simulation_dyn = DynamicSimulation(
        psse,
        cfg["dyr_path"],
        cfg["deep_fault"],
        cfg["contingencies"],
        cfg["elements_to_plot"],
    )
    simulation_dyn.dynamic_analysis(cfg["db_path"], test=cfg["test"])


if __name__ == "__main__":
    main()
