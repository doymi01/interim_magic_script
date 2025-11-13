import logging
import os
import shutil
import sys
from datetime import datetime
from multiprocessing import cpu_count, get_start_method, set_start_method

from ...common import (GLOBAL, add_default_arguments_and_parse,
                                    baseLoggerConfig)
from ...common.wrappers import trace_wrapper
from ....adapters import SplunkConfParser
from ...magic_script.classes.scmr import SCMR
from ...magic_script.utils import write_conf


######################################################
# MAKE A PACKAGE FOR Splunk Cloud Migration Receiver
#######################################################
@trace_wrapper()
def main(app_name, etc_path, dest_dir, include_users=True, local_only=False):
    from tempfile import TemporaryDirectory
    
    try:
        with TemporaryDirectory() as tmpdir:
            tarfile_path = SCMR.package(app_name, etc_path, tmpdir, include_users=include_users, local_only=local_only)

            if tarfile_path:
                shutil.copyfile(tarfile_path, os.path.join(dest_dir, os.path.basename(tarfile_path)))

    except Exception as e:

        return e

def cli():
    import argparse

    _cli = argparse.ArgumentParser(description="Create a package for SCMR vetting and install")
    _cli.add_argument('app_name', metavar='APP_NAME', help="The directory name of the app to package")
    _cli.add_argument('src', metavar='SPLUNK_ETC', help='The path to the "/splunk/etc" diretory')
    _cli.add_argument('dest', help='Where to ouput the tarfile', nargs='?', default=os.getcwd())
    _cli.add_argument('--users', help='Do not include etc/users in the package', action=argparse.BooleanOptionalAction, default=True)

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

    return main(args.app_name, args.src, args.dest, include_users=args.users)

if __name__ == "__main__":
    
    sys.exit(cli())
