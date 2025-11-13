from __future__ import annotations

import os

from ._exceptions import MagicScriptException
# from ._helper import _mp_helper
from .classes._base_conf import *

ETC_DIRS = [
    ('etc', 'apps',),
    ('etc', 'system',),
    ('etc', 'users',),
    ('etc', 'deployment-apps',),
    ('etc', 'slave-apps',),
    ('etc', 'peer-apps',),
    ('etc', 'master-apps',),
    ('etc', 'manager-apps',),
    ('etc', 'shcluster', 'apps'),
    ('etc', 'shcluster', 'users'),
]

APP_DIRS = [
    ('appserver',),
    ('bin',),
    ('default',),
    ('default', 'data'),
    ('default', 'data', 'ui'),
    ('default', 'data', 'ui', 'alerts'),
    ('default', 'data', 'ui', 'manager'),
    ('default', 'data', 'ui', 'nav'),
    ('default', 'data', 'ui', 'views'),
    ('default', 'data', 'ui', 'panels'),
    ('default', 'data', 'models'),
    ('local',),
    ('local', 'data'),
    ('local', 'data', 'ui'),
    ('local', 'data', 'ui', 'alerts'),
    ('local', 'data', 'ui', 'manager'),
    ('local', 'data', 'ui', 'nav'),
    ('local', 'data', 'ui', 'views'),
    ('local', 'data', 'ui', 'panels'),
    ('local', 'data', 'models'),
    ('lookups',),
    ('lib',),
    ('metadata',),
    ('README',),
    ('static',),
]
import re
standard_app_prefixes = "|".join([r"\/".join(x) for x in APP_DIRS])
re_standard_app_prefixes = re.compile(standard_app_prefixes)
standard_app_dirs = [os.sep.join(x) for x in APP_DIRS]
app_trees = [(os.sep.join(x), len(x)) for x in ETC_DIRS]
system_tree = ['etc']
users_tree = [(x, len(x)) for x in ETC_DIRS if x[-1] in ['users']]

# default_stanzas = [
#     r"^default$",
#     r"^general$",
#     r"^global$",
#     # SplunkConfParser.NOSECTION
#     ]

re_default_stanzas = re.compile("|".join(default_stanzas))

_default_confs = [
    ('alert_actions', Alert_actionsConf,),
    ('app', AppConf,),
    ('audit', AuditConf,),
    ('authentication', AuthenticationConf,),
    ('authorize', AuthorizeConf,),
    ('bookmarks', BookmarksConf,),
    ('checklist', ChecklistConf,),
    ('collections', CollectionsConf,),
    ('commands', CommandsConf,),
    ('datamodels', DatamodelsConf,),
    ('datatypesbnf', DatatypesbnfConf,),
    ('default-mode', Default_modeConf,),
    ('deploymentclient', DeploymentclientConf,),
    ('deployment', DeploymentConf,),
    ('distsearch', DistsearchConf,),
    ('eventdiscoverer', EventdiscovererConf,),
    ('event_renderers', Event_renderersConf,),
    ('eventtypes', EventtypesConf,),
    ('federated', FederatedConf,),
    ('fields', FieldsConf,),
    ('global-banner', Global_bannerConf,),
    ('health', HealthConf,),
    ('indexes', IndexesConf,),
    ('inputs', InputsConf,),
    ('limits', LimitsConf,),
    ('literals', LiteralsConf,),
    ('livetail', LivetailConf,),
    ('macros', MacrosConf,),
    ('messages', MessagesConf,),
    ('metric_alerts', Metric_alertsConf,),
    ('metric_rollups', Metric_rollupsConf,),
    ('migration', MigrationConf,),
    ('multikv', MultikvConf,),
    ('outputs', OutputsConf,),
    ('passwords', PasswordsConf,),
    ('procmon-filters', Procmon_filtersConf,),
    ('props', PropsConf,),
    ('pubsub', PubsubConf,),
    ('restmap', RestmapConf,),
    ('savedsearches', SavedsearchesConf,),
    ('searchbnf', SearchbnfConf,),
    ('segmenters', SegmentersConf,),
    ('serverclass', ServerclassConf,),
    ('server', ServerConf,),
    ('source-classifier', Source_classifierConf,),
    ('sourcetypes', SourcetypesConf,),
    ('splunk-launch', Splunk_launchConf,),
    ('tags', TagsConf,),
    ('times', TimesConf,),
    ('transactiontypes', TransactiontypesConf,),
    ('transforms', TransformsConf,),
    ('ui-prefs', Ui_prefsConf,),
    ('ui-tour', Ui_tourConf,),
    ('user-prefs', User_prefsConf,),
    ('user-seed', User_seedConf,),
    ('visualizations', VisualizationsConf,),
    ('web', WebConf,),
    ('web-features', Web_featuresConf,),
    ('wmi', WmiConf,),
    ('workflow_actions', Workflow_actionsConf,),
    ('workload_policy', Workload_policyConf,),
    ('workload_pools', Workload_poolsConf,),
    ('workload_rules', Workload_rulesConf,),
]

default_conf_names = [ f'{x[0]}.conf' for x in _default_confs ]
default_confs_mapping = [ (f'{x[0]}.conf', x[1]) for x in _default_confs ]
default_confs_base_names = [ x[0] for x in _default_confs]