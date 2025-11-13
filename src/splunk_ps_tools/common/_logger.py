import logging
from datetime import datetime
# from splunk_ps_tools.common.preamble import GLOBAL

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

    logger = logging.getLogger(prog)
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

def baseLoggerConfig(log_level, prog, log_dir=None, verbose=False):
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
