from __future__ import annotations

import contextvars
import logging
from multiprocessing import cpu_count, get_start_method
import sys
from datetime import datetime

from . import (__mem_avail, __mem_total, __platform__, __python__,
               __version__)

from ._context import __program__

_package_name = __spec__.parent
_default_logger = logging.getLogger(_package_name)

LOGGER = contextvars.ContextVar('LOGGER', default=_default_logger)
VERBOSITY = contextvars.ContextVar('VERBOSITY', default=0)

class ISO_msec_Formatter(logging.Formatter):

    def formatTime(self, record, datefmt=None) -> str:
        return datetime.fromtimestamp(record.created).astimezone().strftime(datefmt or self.datefmt)

def logProducerConfig(queue=None, log_level=logging.NOTSET):
    from logging import getLogger
    from logging.handlers import QueueHandler

    if queue is not None:
        h_queue = QueueHandler(queue)  # Just the one handler needed
        root = getLogger()
        root.addHandler(h_queue)
        root.setLevel(log_level)
    else:
        pass

def logListenerProcess(queue, prog, log_level, log_dir, verbose=False):
    import os
    import signal
    signal.signal(signal.SIGINT, signal.SIG_IGN)

    baseLoggerConfig(log_level, prog, log_dir, verbose=verbose)

    # logger = logging.getLogger(prog)
    logger = LOGGER.get()
    logger.setLevel(log_level)
    logger.info("Logging Process Started")

    while True:
        try:
            record = queue.get()
            if record is None:
                logger.info('Logging Process Shutting Down.')
                break
            q_logger = logging.getLogger(record.name)
            q_logger.handle(record)
        except Exception:
            import sys
            import traceback
            print("Error in Log Handler:", file=sys.stderr)
            traceback.print_exc(file=sys.stderr)

def baseLoggerConfig(log_level=logging.NOTSET, prog=None, log_dir=None, verbose=False):
    """
    baseLoggerConfig _summary_

    :param log_level: _description_
    :type log_level: _type_
    :param log_file: _description_, defaults to None
    :type log_file: _type_, optional
    :param verbose: _description_, defaults to False
    :type verbose: bool, optional
    """
    import os
    import sys

    root = logging.getLogger()
    # root = LOGGER.get()
    root.setLevel(logging.NOTSET)

    # formatters
    # f_file = ISO_msec_Formatter('%(asctime)15s %(levelname)8s [ %(name)s ] - %(message)s', datefmt="%Y-%m-%dT%H:%M:%S.%f%z")
    f_file = ISO_msec_Formatter('%(asctime)s %(levelname)8s %(name)s[%(processName)s][%(threadName)s]: %(message)s', datefmt="%Y-%m-%dT%H:%M:%S.%f%z")
    f_verbose = ISO_msec_Formatter(f'%(asctime)15s %(levelname)8s [%(name)s]: msg="%(message)s", prog="{prog}", process="%(processName)s", thread="%(threadName)s", file="%(filename)s", func="%(funcName)s()", line_no=%(lineno)s', datefmt="%Y-%m-%dT%H:%M:%S.%f%z")

    # define filters here
    # TODO

    # define the handlers

    h_console = logging.StreamHandler(sys.stdout)

    if log_dir:
        # set console to info only
        h_console.setLevel(logging.INFO)

        # configure the log file
        log_file = os.path.abspath(os.path.join(log_dir, f"{prog}.log"))
        os.makedirs(os.path.dirname(log_file), exist_ok=True)
        h_file = logging.FileHandler(log_file, mode="w", delay=True, encoding='utf-8')
        h_file.setLevel(log_level)

        if verbose:
            h_file.setFormatter(f_verbose)
        else:
            h_file.setFormatter(f_file)

        root.addHandler(h_file)

    else:
        # set console to log_level
        h_console.setLevel(log_level)
        if verbose:
            h_console.setFormatter(f_verbose)
        else:
            h_console.setFormatter(f_file)

    root.addHandler(h_console)


def setup_logging(args):
    PROG = __program__.get()
    baseLoggerConfig(log_level=args.log_level, prog=PROG, log_dir=args.log_dir, verbose=args.verbose)
    logger = logging.getLogger(PROG)
    logger.info("%s Version: %s", PROG, __version__)
    logger.info("Python: %s", __python__)
    logger.info("Platform: %s", __platform__)
    if 'multiprocessing' in sys.modules:
        logger.info("Start Method: %s", get_start_method())
        logger.info("CPU Count: %s", cpu_count())
    logger.info("Total Memory: %s", __mem_total)
    logger.info("Available Memory: %s", __mem_avail)
    
    return logger