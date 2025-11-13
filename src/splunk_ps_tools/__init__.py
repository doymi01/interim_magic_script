# global variables
import math
import platform
from importlib.metadata import PackageNotFoundError, version

import psutil

# from .. import __version__
# from .. import platform_ as __platform__
from ._args import BaseParser, add_default_arguments_and_parse
# from ._logging import LOGGER, baseLoggerConfig
from ._exceptions import BadConfError, PSToolsException
from .common.classes.conf_parser import SplunkConfParser
from .common.wrappers import trace_wrapper

try:
    __version__ = version(__name__)
except PackageNotFoundError:
    # package is not installed
    __version__ = None

__python__ = platform.python_version()
__platform__ = platform.platform()
# __mem_total, __mem_avail, __mem_pct, __mem_used, __mem_free = psutil.virtual_memory()
__mem_total = f"{math.floor(psutil.virtual_memory()[0]/1024/1024/1000)} GB"
__mem_avail = f"{math.floor(psutil.virtual_memory()[1]/1024/1024/1000)} GB"


__all__ = [
    '__version__',
    '__python__',
    '__platform__',
    '__mem_total',
    '__mem_avail',
    'trace_wrapper',
    'add_default_arguments_and_parse',
    'BaseParser',
    'SplunkConfParser',
    'PSToolsException',
    'BadConfError'
]

def __dir__() -> list[str]:
    return __all__
