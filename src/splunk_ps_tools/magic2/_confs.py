import logging
import sys
from functools import wraps

from .. import SplunkConfParser, trace_wrapper
from classes._base_conf import *


class BaseConf():
    
    @trace_wrapper()
    def __init__(self):
        self.default = SplunkConfParser()
        self.local = SplunkConfParser()
        self._merged = SplunkConfParser()
    
    @property        
    @trace_wrapper()
    def merged(self):
        self._merged.clear()
        self._merged.read_dict(self.default.merge(self.local))
        return self._merged

    @property
    @trace_wrapper()
    def default_str(self):
        return self.default.dumps(suppress_header=True)
        
    @property
    @trace_wrapper()
    def local_str(self):
        return self.local.dumps(suppress_header=True)

    @property
    @trace_wrapper()
    def merged_str(self):
        return self.merged.dumps(suppress_header=True)

class IndexesConf(BaseConf):
    pass

class ConfFactory:
    
    @trace_wrapper()
    def get_conf(path, name):
        if name == 'indexes':
            return IndexesConf()
    
if __name__ == '__main__':
    
    conf = BaseConf('app', 'indexes')
    print(conf.dump_str)
    conf.default.add_section('test')
    print(conf.dump_str)
    print(conf.merged.dumps())