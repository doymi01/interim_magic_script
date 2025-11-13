import argparse
import logging
import os
import sys
from datetime import datetime
from multiprocessing import cpu_count, get_start_method, set_start_method

from ...common import GLOBAL, baseLoggerConfig, add_default_arguments_and_parse
from ...common.wrappers import trace_wrapper
from ....adapters import SplunkConfParser
from ...magic_script.utils import write_conf


@trace_wrapper()
def main(src_path):

    try:
        src = os.path.abspath(src_path)

        conf = SplunkConfParser()
        conf.load(src)
        conf.dump(sys.stdout, sorted=True)

    except Exception as e:

        return e

def cli():

    _cli = argparse.ArgumentParser(description="Sort a conf file",formatter_class=lambda prog: argparse.HelpFormatter(prog, width=255, max_help_position=255))
    _cli.add_argument('src', metavar='SRC', help="path to the conf file")

    args = add_default_arguments_and_parse(_cli)

    if args.debug:
          args.log_level = logging.DEBUG

    args.src=os.path.abspath(args.src.rstrip(os.sep))
    args.start_time = datetime.today().isoformat(sep='T', timespec='seconds').replace(':','-')
    args.artifacts = os.path.join(args.src, 'artifacts', args.start_time)

    GLOBAL.prog = _cli.prog

    baseLoggerConfig(log_level=args.log_level, prog=GLOBAL.prog, log_dir=args.log_dir, verbose=args.verbose)
    logger = logging.getLogger(GLOBAL.prog)
    logger.info("%s Version: %s", GLOBAL.prog, GLOBAL.__version__)
    logger.info("Python: %s", GLOBAL.__python__)
    logger.info("Platform: %s", GLOBAL.__platform__)
    if 'multiprocessing' in sys.modules:
        logger.info("Start Method: %s", get_start_method())
        logger.info("CPU Count: %s", cpu_count())
    logger.info("Total Memory: %s", GLOBAL.__mem_total)
    logger.info("Available Memory: %s", GLOBAL.__mem_avail)

    return main(args.src)

if __name__ == "__main__":
    sys.exit(cli())