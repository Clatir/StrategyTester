"""Entry point of the .exe: without arguments it opens the program, with them it is the command line."""

import multiprocessing
import sys

if __name__ == "__main__":
    # Worker processes start this same file again; they have to stop here.
    multiprocessing.freeze_support()
    from tester.cli import main
    from tester.web.system import wyjscie_utf8

    wyjscie_utf8()
    sys.exit(main(sys.argv[1:] or ["serwer"]))
