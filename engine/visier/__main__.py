"""`python -m visier` runs the same command line as the `visier` script."""

import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
