# global variables
from importlib.metadata import PackageNotFoundError, version
import platform
import psutil
import math

try:
    __version__ = version("doyles_magic_tool_kit")
except PackageNotFoundError:
    # package is not installed
    __version__ = None

__python__ = platform.python_version()
__platform__ = platform.platform()
# __mem_total, __mem_avail, __mem_pct, __mem_used, __mem_free = psutil.virtual_memory()
__mem_total = f"{math.floor(psutil.virtual_memory()[0]/1024/1024/1000)} GB"
__mem_avail = f"{math.floor(psutil.virtual_memory()[1]/1024/1024/1000)} GB"