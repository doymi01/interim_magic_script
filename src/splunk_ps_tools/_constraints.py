from __future__ import annotations

import os

APPS_DIRS = [
    ('etc', 'apps',),
]

PEER_DIRS = [
    ('etc', 'slave-apps',),
    ('etc', 'peer-apps',),
]

MANAGER_DIRS = [
    ('etc', 'master-apps',),
    ('etc', 'manager-apps',),
]

SHC_APPS_DIRS = [
    ('etc', 'shcluster', 'apps'),
]

SHC_USERS_DIRS = [
    ('etc', 'shcluster', 'users'),
]

USER_DIRS = [
    ('etc', 'users',),
]

SYSTEM_DIRS = [
    ('etc', 'system',),
]

ETC_DIRS = []
for _dirs in [SYSTEM_DIRS, PEER_DIRS, APPS_DIRS, USER_DIRS, MANAGER_DIRS, SHC_APPS_DIRS, SHC_USERS_DIRS]:
    ETC_DIRS.extend(_dirs)

ALLOWED_APP_DIRS = [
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

standard_app_prefixes = "|".join([r"\/".join(x) for x in ALLOWED_APP_DIRS])
re_standard_app_prefixes = re.compile(standard_app_prefixes)
standard_app_dirs = [os.sep.join(x) for x in ALLOWED_APP_DIRS]
# app_trees = [(os.sep.join(t), len(t)) for t in ETC_DIRS]
# system_tree = ['etc']
# users_tree = [(x, len(x)) for x in ETC_DIRS if x[-1] in ['users']]

dirtrees = [ (os.path.join(*t), len(t)) for t in ETC_DIRS ]
app_trees = [(os.sep.join(t), len(t)) for t in APPS_DIRS]
peer_trees = [(os.sep.join(t), len(t)) for t in PEER_DIRS]
system_trees = [(os.sep.join(t), len(t)) for t in SYSTEM_DIRS]
user_trees = [(os.sep.join(t), len(t)) for t in USER_DIRS]
shc_apps_trees = [(os.sep.join(t), len(t)) for t in SHC_APPS_DIRS]
shc_users_trees = [(os.sep.join(t), len(t)) for t in SHC_USERS_DIRS]

default_stanzas = [
    r"^default$",
    r"^general$",
    r"^global$",
    # SplunkConfParser.NOSECTION
    ]

re_default_stanzas = re.compile("|".join(default_stanzas))

default_app_patterns = [
    r'^_cluster$',
    r'^_cluster_admin$',
    r'^alert_logevent$',
    r'^alert_webhook$',
    r'^appsbrowser$',
    r"^data_manager$",
    r'^introspection_generator_addon$',
    r'^journald_input$',
    r'^launcher$',
    r'^missioncontrol$',
    r'^splunk_app_for_splunk_o11y_cloud$',
    r'^sample_app$',
    r'^search$',
    r'^SplunkDeploymentServerConfig$',
    r'^SplunkForwarder$',
    r'^splunk_internal_metrics$',
    r'^splunk_metrics_workspace$',
    r'^SplunkLightForwarder$',
    r'^splunk_datasets_addon$',
    r'^splunk_gdi$',
    r'^splunk_httpinput$',
    r'^splunk_monitoring_console$',
    r'^splunk_rapid_diag$',
    r'^splunk-rolling-upgrade$',
    r'^splunk_secure_gateway$',
    r'^splunk-connect-for-mission-control$',
    r'^splunk-dashboard-studio$',
    r'^user-prefs$',
    r'^system$'
]

re_default_apps = re.compile("|".join(default_app_patterns))

es_app_patterns = [
    r"^SA-AccessProtection$",
    r"^SA-AuditAndDataProtection$",
    r"^SA-EndpointProtection$",
    r"^SA-IdentityManagement$",
    r"^SA-NetworkProtection$",
    r"^SA-ThreatIntelligence$",
    r"^SA-UEBA$",
    r"^SA-UserAccess$",
    r"^SA-Utils$",
    r"^Splunk_TA_ForIndexers$",
    r"^Splunk_TA_ueba$",
    r"^SplunkEnterpriseSecuritySuite$",
    r"^DA-ESS"
    ]

re_es_apps = re.compile("|".join(es_app_patterns))

itsi_app_patterns = [
    r"^itsi$",
    r"^SA-IndexCreation$",
    r"^SA-ITOA$",
    r"^DA-ITSI",
    r"^SA-ITSI"
    ]

re_itsi_apps = re.compile("|".join(itsi_app_patterns))

exchange_app_patterns = [
    r"^TA-Exchange-ClientAccess$",
    r"^TA-Exchange-HubTransport$",
    r"^TA-Exchange-Mailbox$",
    r"^TA-SMTP-Reputation$",
    r"^TA-Windows-Exchange-IIS$"
]

re_exchange_apps = re.compile("|".join(exchange_app_patterns))

cloud_app_patterns = [
    r"\d+-whisper",
    r"^000-self"
]

re_cloud_apps = re.compile("|".join(cloud_app_patterns))

re_preinstalled_apps = re.compile("|".join(default_app_patterns + es_app_patterns + itsi_app_patterns + exchange_app_patterns))