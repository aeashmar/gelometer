"""The version of the program, recorded in the sessions it writes."""
from __future__ import annotations
import os

VERSION = '1.0.0'          # the same as in pyproject.toml


def version():
    """VERSION, with the commit where the build says which it is (the web
    version), e.g. '1.0.0+a43273d'."""
    build = os.environ.get('GELOMETER_BUILD')
    return VERSION+('+'+build if build else '')
