import argparse
import logging
import os
import sys
from datetime import datetime
from multiprocessing import cpu_count, get_start_method, set_start_method

from ..common import GLOBAL, baseLoggerConfig, add_default_arguments_and_parse
from ..common.wrappers import trace_wrapper
from ..adapters import SplunkConfParser
from ..magic_script.utils import write_conf


@trace_wrapper()
def unique(conf1, conf2):
    return conf1 - conf2

@trace_wrapper()
def main(conf1, conf2):

    logger = logging.getLogger(GLOBAL.prog)

    try:
        conf1_path = os.path.abspath(conf1)
        conf2_path = os.path.abspath(conf2)

        base = SplunkConfParser()
        base.load(conf1_path)
        comp = SplunkConfParser()
        comp.load(conf2_path)

        diff1 = comp.diff(base)

        if diff1.is_empty:
            logger.info("No Overrides")
            return
        else:
            count = 0
            for section in diff1.sections():
                logger.warning(f"OVERRIDE IN [{section}]")
                for option in diff1.options(section):
                    count += 1
                    logger.warning(f"\tORIGINAL: {option} = {base.get(section, option)}")
                    logger.warning(f"\t     NEW: {option} = {diff1.get(section, option)}")
            diff1.dump(sys.stdout, sorted=True, suppress_header=True)
            return f"{count} Overrides"
        
        diff1.dump(sys.stdout, sorted=True, suppress_header=True)

    except Exception as e:

        return e

def cli():

    _cli = argparse.ArgumentParser(description="Sort a conf file")
    _cli.add_argument('conf1', metavar='CONF_FILE1', help="path to the first conf file")
    _cli.add_argument('conf2', metavar='CONF_FILE2', help="path to the second conf file")

    args = add_default_arguments_and_parse(_cli)

    if args.debug:
        args.log_level = logging.DEBUG

    args.conf1=os.path.abspath(args.conf1.rstrip(os.sep))
    args.conf2=os.path.abspath(args.conf2.rstrip(os.sep))
    args.start_time = datetime.today().isoformat(sep='T', timespec='seconds').replace(':','-')
    # args.artifacts = os.path.join(args.src, 'artifacts', args.start_time)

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

    return main(args.conf1, args.conf2)

if __name__ == "__main__":
    sys.exit(cli())