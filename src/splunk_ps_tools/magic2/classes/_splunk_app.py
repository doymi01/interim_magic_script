import logging
import sys
import os

from ... import BadConfError, trace_wrapper
from ..._conf_parser import SplunkConfParser
from ...common.exceptions import *
from .. import re_standard_app_prefixes, default_conf_names, default_confs_base_names
from .._factory import ConfFactory

log = logging.getLogger(__name__)

class BaseApp():

    @trace_wrapper()
    def __init__(self, name, app_path):

        self.name = name
        self.app_path = app_path
        self.confs = {'app.conf': ConfFactory().create_conf('app.conf', app_path)}
        self.confs['app.conf'].load()

        self._merged = SplunkConfParser()
        self._global = None
        self._gdi = None
        self._search = None
        self._lookup = None
        self._idx = None
        self._input = None

        self.warnings = set()
        self.errors = set()
        self.info = set()
        self.exceptions = set()

        self.log = logging.getLogger(__class__.__name__)

    def __getattribute__(self, name):
        if name in default_confs_base_names:
            return self.confs.get(f'{name}.conf')
        else:
            return super().__getattribute__(name)

    @trace_wrapper()
    def _fix_for_cloud(self):
        for name, confObj in self.confs.items():
            log.error(f'processing {name}')
            log.error(confObj.process())
            

    @trace_wrapper()
    def _inventory_only(self):
        pass

    @trace_wrapper()
    def _fix_on_prem(self):
        pass

    @trace_wrapper()
    def _fix_on_prem(self):
        pass

    @trace_wrapper()
    def _make_rest(self):
        pass

    @trace_wrapper()
    def _make_acs(self):
        pass

    @trace_wrapper()
    def _make_tf(self):
        pass

    @property
    def version(self):
        return self.confs['app.conf'].version

    @property
    @trace_wrapper()
    def merged(self):
        self._merged.clear()
        self._merged.read_dict(self.default.merge(self.local))
        return self._merged

    @property
    @trace_wrapper()
    def default_str(self):
        try:
            return self.default.dumps(suppress_header=True)
        except Exception as exc:
            self.log.error("%s/default/%s - %s" % (self.app_name,self.name,exc._description))

    @property
    @trace_wrapper()
    def local_str(self):
        try:
            return self.local.dumps(suppress_header=True)
        except Exception as exc:
            self.log.error("%s/default/%s - %s" % (self.app_name,self.name,exc._description))

    @property
    @trace_wrapper()
    def merged_str(self):
        return self.merged.dumps(suppress_header=True)

    @property
    @trace_wrapper()
    def disabled(self):
        return self.app.is_disabled

    @trace_wrapper()
    def load(self):
        for root, dirs, files in os.walk(self.app_path):
            for file in {file for file in files if file in default_conf_names}:
                self.confs[file] = ConfFactory().create_conf(file, self.app_path)
                self.confs[file].load()
                self.info.update({f'Added {file}'})
