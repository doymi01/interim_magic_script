import hashlib
import logging
import os
import sys

from splunk_ps_tools.common.exceptions import PSCommonBaseError
from splunk_ps_tools.common.wrappers import trace_wrapper
from splunk_ps_tools.common.utils import file_checksum
from splunk_ps_tools.magic_script.classes.conf_parser import SplunkConfParser

logger = logging.getLogger(__name__)
debug = logger.debug

DIGEST = hashlib.sha1
CONFS = [
    "alert_actions.conf",
    "app.conf",
    "audit.conf",
    "authentication.conf",
    "authorize.conf",
    "bookmarks.conf",
    "checklist.conf",
    "collections.conf",
    "commands.conf",
    "datamodels.conf",
    "datatypesbnf.conf",
    "default.meta",
    "default-mode.conf",
    "deploymentclient.conf",
    "deployment.conf",
    "distsearch.conf",
    "eventdiscoverer.conf",
    "event_renderers.conf",
    "eventtypes.conf",
    "federated.conf",
    "fields.conf",
    "global-banner.conf",
    "health.conf",
    "indexes.conf",
    "inputs.conf",
    "instance.cfg",
    "limits.conf",
    "literals.conf",
    "livetail.conf",
    "macros.conf",
    "messages.conf",
    "metric_alerts.conf",
    "metric_rollups.conf",
    "migration.conf",
    "multikv.conf",
    "outputs.conf",
    "passwords.conf",
    "procmon-filters.conf",
    "props.conf",
    "pubsub.conf",
    "restmap.conf",
    "savedsearches.conf",
    "searchbnf.conf",
    "segmenters.conf",
    "serverclass.conf",
    "serverclass.seed",
    "server.conf",
    "setup.xml",
    "source-classifier.conf",
    "sourcetypes.conf",
    "splunk-launch.conf",
    "tags.conf",
    "times.conf",
    "transactiontypes.conf",
    "transforms.conf",
    "ui-prefs.conf",
    "ui-tour.conf",
    "user-prefs.conf",
    "user-seed.conf",
    "viewstates.conf",
    "visualizations.conf",
    "web.conf",
    "web-features.conf",
    "wmi.conf",
    "workflow_actions.conf",
    "workload_policy.conf",
    "workload_pools.conf",
    "workload_rules.conf",
]

class SplunkApp():

    @trace_wrapper()
    def __init__(self, name='unnamed', version='noversion'):
        self._name = name
        self._version = version
        self._app_conf = SplunkConfParser()
        self._update_paths()
        self.__dict__.update({'_files': {}})

    @trace_wrapper()
    def __eq__(self, other):
        if isinstance(other, SplunkApp):
            return self.__dict__['_files'] == other.__dict__['_files'] and self.name == other.name
        return False

    @trace_wrapper()
    def __ne__(self, other):
        return not self.__eq__(other)

    @trace_wrapper()
    def __str__(self):
        return str(self.__dict__)

    @trace_wrapper()
    def _update_paths(self):
        self.__dict__.update({
            '_paths': {
                'appserver': os.path.join(self._name, 'appserver'),
                'bin': os.path.join(self._name, 'bin'),
                'default': os.path.join(self._name, 'default'),
                'lib': os.path.join(self._name, 'lib'),
                'local': os.path.join(self._name, 'local'),
                'lookups': os.path.join(self._name, 'lookups'),
                'metadata': os.path.join(self._name, 'metadata'),
                'readme': os.path.join(self._name, 'README'),
                'static': os.path.join(self._name, 'static'),
            }
        })

    @property
    def app_conf(self):
        return self._app_conf.dumps()

    @trace_wrapper()
    def clean(self, sort=False):
        pass

    @trace_wrapper()
    def cloud_prep(self):
        pass

    @trace_wrapper()
    def contains_file(self, filename):
        return filename in [os.path.basename(x) for x in self.files.keys()]

    @trace_wrapper()
    def difference(self, other):
        return set(other.files.items()).difference(set(self.files.items()))

    @property
    @trace_wrapper()
    def files(self):
        return self.__dict__.get('_files',{})

    @trace_wrapper()
    def merge(self, other):
        pass

    @trace_wrapper()
    def load(self, path):
        """Loads conf files and hashes of files in the app

        Args:
            path (str): source path

        Raises:
            e: Exception
        """

        confs = set([x for x in CONFS if x.endswith('.conf')])

        try:
            self._app_conf.load(os.path.join(path, 'default', 'app.conf'))
            for root, dirs, files in os.walk(path):
                for file in [f for f in files if f.endswith('.spec')]:
                    confs.add('.'.join(file.split('.')[0:2]))
                    
                for file in files:
                    f_path = os.path.join(root, file)
                    full_path = os.path.abspath(f_path)
                    rel_path = os.path.relpath(f_path, path)

                    if rel_path.split(os.sep)[0] in ['bin', 'appserver', 'lib', 'static']:
                        self.__dict__['_files'].update({rel_path: file_checksum(full_path, DIGEST)})
                    elif rel_path.split(os.sep)[0] in ['default', 'local', 'metadata']:
                        if file in confs:
                            _ = SplunkConfParser()
                            try:
                                _.load(full_path)
                                self.__dict__['_files'].update({rel_path: _.dumps(sorted=True, suppress_header=True)})
                            except Exception as e:
                                self.__dict__['_files'].update({rel_path: e})
                        elif file.endswith('.xml'):
                            self.__dict__['_files'].update({rel_path: file_checksum(full_path, DIGEST)})
                        elif file.endswith('.html'):
                            self.__dict__['_files'].update({rel_path: file_checksum(full_path, DIGEST)})
                        elif file.endswith('json'):
                            self.__dict__['_files'].update({rel_path: file_checksum(full_path, DIGEST)})
                    elif rel_path.split(os.sep)[0] in ['lookups']:
                        if file.endswith('.csv'):
                            self.__dict__['_files'].update({rel_path: file_checksum(full_path, DIGEST)})

        except Exception as e:
            raise e

    @property
    @trace_wrapper()
    def name(self):
        return str(self._name)

    @name.setter
    @trace_wrapper()
    def name(self, value):
        self._name = value
        self._update_paths()

    @property
    @trace_wrapper()
    def paths(self):
        return [v for k,v in self._paths.items()]

    @property
    @trace_wrapper()
    def triggers(self):
        if self._app_conf.has_section('triggers'):
            return {'triggers': {k:v for k,v in self._app_conf.items('triggers')}}
        return 
    
    @trace_wrapper()
    def write(self, path):
        try:
            for file, content in self.__dict__['_files'].items():
                fp = os.path.join(path, self.name, file)
                os.makedirs(os.path.dirname(fp), exist_ok=True)
                with open(fp, 'w') as f:
                    f.write(content)

        except:
            raise

def unnest(d, keys=[]):
    result = []
    for k, v in d.items():
        if isinstance(v, dict):
            result.extend(unnest(v, keys + [k]))
        else:
            result.append(tuple(keys + [k, v]))
    return result

if __name__ == '__main__':
    import json
    
    x = SplunkApp()
    x.load('/opt/work/customers/azgaming/diags/diag-SVR-SPLUNK-2025-01-27_08-25-27/etc/apps/Splunk_TA_paloalto')
    y = SplunkApp()
    y.load('/opt/work/customers/azgaming/diags/diag-SVR-SPLUNK-2025-01-27_08-25-27/etc/apps/Splunk_TA_paloalto')
    y.name="new"
    # y.load('/opt/work/customers/azgaming/diags/diag-sh-i-0a2cfa53f621b4203-2025-01-27_16-18-08/etc/apps/adg_app')
    print(x==y)
    print(x!=y)
    print(x.difference(y))
    print(x.triggers)
    with open('/opt/work/customers/azgaming/diags/diag-sh-i-0a2cfa53f621b4203-2025-01-27_16-18-08/artifacts/2025-01-27T16-41-41/sh-i-0a2cfa53f621b4203-results.json', 'r') as f:
        data = json.load(f)
        
    print([unnest(x) for x in data['results']])