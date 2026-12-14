"""Allow ``python -m furycube_g1`` to run the command line tool."""

import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
