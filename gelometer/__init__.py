"""gelometer - lane profiles, ladder calibration and band quantification for
SDS-PAGE gels, from the raw .tif images."""
# The small public API. Everything else is imported from its module
# (e.g. commands.analyze).
from .config import Config
from .files.tiff import read_gel
from .files.session import read_session, write_session
from .utility.data import GelImage, Session
from .utility.version import VERSION as __version__

__all__ = ['Config', 'read_gel', 'read_session', 'write_session', 'GelImage',
           'Session', '__version__']
