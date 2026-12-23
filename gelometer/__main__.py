"""`python -m gelometer`, equivalent to the `gelometer` command."""
import sys
from .cli import main

sys.exit(main())
