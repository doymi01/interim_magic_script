
from . import _global as GLOBAL
from . import utils
from ._args import add_default_arguments_and_parse
from ._logger import baseLoggerConfig, logListenerProcess, logProducerConfig
from .wrappers import trace_wrapper


class PSToolsResult():
    def __init__(self, success: bool = True, msg: str = None, **kwargs: dict):
        self._internal = {'status': success, 'msg': msg}
        self.__dict__.update(kwargs)

    def __bool__(self):
        return self._internal['status']
    
    def __str__(self):
        return str(self._internal['msg'])
    
class PSCommonBaseClass():
    pass

_all_ = [
    'GLOBAL',
    'trace_wrapper',
    'utils',
    'baseLoggerConfig',
    'logListenerProcess',
    'logProducerConfig',
    'version',
    'PSToolsResult',
    'add_default_arguments_and_parse'
]

@trace_wrapper()
def setup_logging(args):
    import sys
    from logging import baseLoggerConfig, getLogger
    from multiprocessing import cpu_count, get_start_method
    baseLoggerConfig(log_level=args.log_level, prog=GLOBAL.prog, log_dir=args.log_dir, verbose=args.verbose)
    logger = getLogger(GLOBAL.prog)
    logger.info("%s Version: %s", GLOBAL.prog, GLOBAL.__version__)
    logger.info("Python: %s", GLOBAL.__python__)
    logger.info("Platform: %s", GLOBAL.__platform__)
    if 'multiprocessing' in sys.modules:
        logger.info("Start Method: %s", get_start_method())
        logger.info("CPU Count: %s", cpu_count())
    logger.info("Total Memory: %s", GLOBAL.__mem_total)
    logger.info("Available Memory: %s", GLOBAL.__mem_avail)
    
    return logger