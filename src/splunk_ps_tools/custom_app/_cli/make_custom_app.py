import json
import logging
import os
import shutil
import sys
from io import StringIO
from multiprocessing import (Manager, Process, cpu_count, current_process,
                             get_start_method, set_start_method)
from tempfile import TemporaryDirectory

import pandas as pd

from splunk_ps_tools.common import (GLOBAL, add_default_arguments_and_parse,
                                    baseLoggerConfig, trace_wrapper)
from splunk_ps_tools.magic_script.classes.conf_parser import SplunkConfParser

app_shell = [
    'appserver/static',
    'bin',
    'default/data/models',
    'default/data/ui/nav',
    'default/data/ui/panels',
    'default/data/ui/views',
    'lib',
    'lookups',
    'metadata',
    'README',
    'static'
    ]

app_conf = SplunkConfParser()
meta_conf = SplunkConfParser()

@trace_wrapper()
def make_shell(app_name, base_dir):

    for dir in [os.path.join(base_dir, app_name, x) for x in app_shell]:
        os.makedirs(dir, exist_ok=True)

@trace_wrapper()
def main(args):
    
    # create a temp directory for the new app
    with TemporaryDirectory() as tmpdir:
        make_shell(args.app_name, tmpdir)
        os.makedirs(args.dest, exist_ok=True, mode=0o755)
        shutil.copytree(tmpdir, os.path.join(args.dest, args.app_name))

def cli():
    import argparse

    _cli = argparse.ArgumentParser(description="Create a custom app with RBAC")
    # required
    _cli.add_argument('app_name', help="Directory name, no spaces")
    _cli.add_argument('--label', help="App Label")

    # negative options (--no-ui)
    _cli.add_argument('--ui', help=argparse.SUPPRESS, action=argparse.BooleanOptionalAction, default=True)

    _cli.add_argument('--read', help="Groups allowed read access to app", action='append')
    _cli.add_argument('--write', help="Groups allowed write access to app", action='append')

    _cli.add_argument('dest', help="Destination directory to create the app")

    args = add_default_arguments_and_parse(_cli)

    # postprocess arg stuff here
    args.src = os.path.abspath(args.src)
    args.dest = os.path.abspath(args.dest)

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

    # with open(args.src, "r") as f:
    #     data = json.load(f)

    return main(args)

if __name__ == "__main__":
    import sys
    sys.exit(cli())