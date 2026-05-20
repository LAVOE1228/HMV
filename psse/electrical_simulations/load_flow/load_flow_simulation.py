# coding=utf-8
from psse.api import Psse


class LoadFlowAnalysis:

    def __init__(self, psse):
        # type: (Psse) -> None
        self.psse = psse
        return

    def run(self, min_iterations=0, mismatch=0.1):
        """
        Run load flow with especific parameters
        """

        iteration = 0
        while True:
            ierr = self.psse.psspy.solution_parameters(realar6=mismatch)  # mismatch

            # Newton-Raphson power flow calculation
            ierr = self.psse.psspy.fnsl(
                # [0, 0, 0, 1, 1, 0, 0, 0],  # Sin Modificar taps
                [1, 0, 0, 1, 0, 0, 0, 0],  # Modificar taps
            )

            ival = self.psse.psspy.solved()
            ierr = max(ierr, ival)
            iteration += 1

            if iteration == 20:
                break

            if ival == 0 and iteration > min_iterations:
                break

            print("Error............................................................")
            print(ival)

        if ival != 0:
            raise Exception("Load flow did not converge. Check the input data and try again.")

        return ierr

    def run_with_inl_file(self, inl_file_path, min_iterations=0, mismatch=0.1):
        """
        Run load flow using an INL file to modify the base case.
        """
        self.psse.psspy.inlf_2([1, 1, 0, 0, 0, 99, 0, 0], inl_file_path)
        return self.run(min_iterations=min_iterations, mismatch=mismatch)
