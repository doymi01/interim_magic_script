import hashlib
import json
import logging
import os
import re
import tarfile
import shutil
import sys
from datetime import datetime
from multiprocessing import cpu_count, get_start_method, set_start_method
from tempfile import TemporaryDirectory

from splunk_ps_tools.common import (GLOBAL, add_default_arguments_and_parse,
                                    baseLoggerConfig, trace_wrapper)
from splunk_ps_tools.common.utils import dir_checksum
from splunk_ps_tools.common.wrappers import trace_wrapper
from splunk_ps_tools.magic_script.classes.conf_parser import SplunkConfParser
from splunk_ps_tools.magic_script.confs import *  # noqa: F403
from splunk_ps_tools.magic_script.constraints import (DIR_MODE, FILE_MODE,
                                                      disallowed_conf_files,
                                                      re_garbage_meta_stanzas)
from splunk_ps_tools.magic_script.utils import nullif, write_conf

from ..exceptions import *
# from ..exceptions import *
from ..package_app import package_app
from ..wrappers import parsing_wrapper

logger = logging.getLogger(__name__)
debug = logger.debug



class SCMR():

    """
    COMPLETE PACKAGE:
    my_package_id.tgz
    └── my_package_id/
        ├── appserver/
        ├── bin/
        ├── default/
        ├── local/
        ├── lookups/
        ├── README/
        ├── static/
        ├── metadata/
        └── users/
            └── <username>/
                ├── local
                └── metadata/
                    └── local.meta

    LOCAL PACKAGE:
    my_package_id.tgz
    └── my_package_id/
        ├── local/
        ├── lookups/
        ├── metadata/
        └── users/
            └── <username>/
                ├── local
                └── metadata/
                    └── local.meta
    """

    def __init__(self):
        pass

    @staticmethod
    def package(
        app_name:str,
        etc_path: str,
        tmpdir:str,
        version:str = "no_version",
        hash:str = None,
        include_users:bool = True,
        local_only:bool = False):

        app_dir = os.path.join(etc_path, app_name)
        user_path = os.path.join(etc_path, 'users')

        APP_DIRS = [
            (False, 'appserver', shutil.copytree),
            (False, 'bin', shutil.copytree),
            (False, 'default', shutil.copytree),
            (True, 'local', shutil.copytree),
            (True, 'lookups', shutil.copytree),
            (False, 'README', shutil.copytree),
            (False, 'static', shutil.copytree),
            (True, os.path.join('metadata', 'local.meta'), shutil.copyfile),
            (False, os.path.join('metadata', 'default.meta'), shutil.copyfile)
        ]

        os.makedirs(os.path.join(tmpdir, app_name), exist_ok=True)
        for fn, src, dest in [(x[2], os.path.join(app_dir, x[1]), os.path.join(tmpdir, app_name, x[1])) for x in APP_DIRS]:
            if os.path.isfile(src):
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                shutil.copyfile(src, dest)
            elif os.path.isdir(src):
                shutil.copytree(src, dest)
            else:
                pass

        if include_users:
            for root, dirs, files in os.walk(user_path):
                for dir in [os.path.join(root, x) for x in dirs if x==app_name]:
                    print(dir)
                    username = dir.split(os.sep)[-2]
                    print(username)
                    shutil.copytree(dir, os.path.join(tmpdir, app_name, 'users', username))

        tarname = os.path.join(tmpdir, "-".join([app_name, version]) + ".tgz")
        with tarfile.open(tarname, 'w:gz') as tar:
            try:
                tar.add(os.path.join(tmpdir, app_name), arcname=app_name, recursive=True)
            except:
                return None
            
        return tarname
        


