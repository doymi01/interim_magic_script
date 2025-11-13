import argparse
import logging
import os
import re
import shutil
import sys
import tarfile
from datetime import datetime
from multiprocessing import cpu_count, get_start_method, set_start_method

import git as Git
from git.exc import *

from ..common import (GLOBAL, add_default_arguments_and_parse,
                                    baseLoggerConfig)
from ..common.wrappers import trace_wrapper
from ..magic_script import constraints
from ..magic_script.classes.conf_parser import SplunkConfParser
from ..magic_script.utils import write_conf

set_start_method("spawn", force=True)