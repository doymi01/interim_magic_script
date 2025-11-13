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
    'static'
    ]

app_conf = SplunkConfParser()
meta_conf = SplunkConfParser()

@trace_wrapper()
def make_shell(app_name, base_dir):

    for dir in [os.path.join(app_name, x) for x in app_shell]:
        os.makedirs(dir, exist_ok=True)

@trace_wrapper()
def make_app_conf(app_name):

    conf = SplunkConfParser()
    conf.read_dict({
        
    })

@trace_wrapper()
def create_tar(app_dir):
    pass

@trace_wrapper()
def main(args):
    
    # create a temp directory for the new app
    with TemporaryDirectory() as tmpdir:
        make_shell(args.app_name, tmpdir)
        os.makedirs(args.dest, exist_ok=True, mode=0o755)
        shutil.copytree(tmpdir, os.path.join(args.dest, args.app_name))