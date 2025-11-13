import re

# from splunk_ps_tools import *
# from splunk_ps_tools.magic_script.classes.conf_parser import SplunkConfParser

DIR_MODE = 0o700
FILE_MODE = 0o600

re_diag_name = re.compile(r"(?P<name>(diag|magic)-(?P<host>\S+)-(?P<date>\d{4}-\d{2}-\d{2})_(?P<time>\d{2}-\d{2}-\d{2}))$")

re_valid_index_name = re.compile(r"[a-z0-9][a-z0-9_-]*$")
re_federated_index = re.compile(r"federated:[a-z0-9][a-z0-9_-]*$")

apps_we_never_migrate = [
    r"all_date_patch_props",
    r"^upgrade_readiness_app$",
    r"^splunk_instrumentation$",
    r"^splunk_monitoring_console$",
    r"^dmc$",
    r"^dynamic-data-self-storage-app$",
    r"^scsaudit$",
    r"^splunk_instance_monitoring$",
    r"^splunkclouduf$",
    r"^splunk_health_assistant_addon$",
    r"^python_upgrade_readiness_app$",
    r"^scma$",
    r"^framework$",
    r"^learned$",
    r"^cloud_administration$",
    r"^search_artifacts_helper$",
    r"^tos$",
    r"^075-cloud",
    r"^100-cloud",
    r"^\d\d\d-whisper",
    r"^100-s2",
    r"^splunk_essentials",
    r"^introspection_generator_addon$",
    r"^appsbrowser$",
    r"^journald_input$",
    r"^legacy$",
    r"^sample_app$",
    r"^splunk_archiver$",
    r"^splunk_assist$",
    r"^splunk_management_console$",
    r"^splunk_datapreview$",
    r"^splunk_gdi$",
    r"^splunk_internal_metrics$",
    r"^splunk_rapid_diag$",
    r"^splunk_secure_gateway$",
    r"^SplunkForwarder$",
    r"^SplunkLightForwarder$",
    r"^prometheus$",
    r"^splunk_product_"
]

re_apps_we_never_migrate = re.compile("(" + "|".join(apps_we_never_migrate) + ")")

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

garbage_meta_stanzas = [
    r"^authentication/",
    r"^authorize/",
    r"^collections/JsonWebTokensV1$",
    r"^collections/SSLCertificates$",
    r"^viewstates",
    r"^app/",
    r"^server/",
    r"^outputs/",
    r"^passwords/",
    r"^indexes/",
    r"^inputs/",
    r"^history/",
    r"^ui-prefs/",
    r"^ui-tour/",
    r"^user-prefs/"
]

re_garbage_meta_stanzas = re.compile("|".join(garbage_meta_stanzas))

pre_defined_triggers = [
    "reload.alert_actions",
    "reload.alerts",
    "reload.app",
    "reload.audit",
    "reload.authentication",
    "reload.authorize",
    "reload.collections",
    "reload.commands",
    "reload.datamodels",
    "reload.deploymentclient",
    "reload.distsearch",
    "reload.event_renderers",
    "reload.eventtypes",
    "reload.fields",
    "reload.health",
    "reload.history",
    "reload.html",
    "reload.indexes",
    "reload.limits",
    "reload.lookups",
    "reload.macros",
    "reload.manager",
    "reload.metric_rollups",
    "reload.metric_alerts",
    "reload.messages",
    "reload.models",
    "reload.multikv",
    "reload.nav",
    "reload.outputs",
    "reload.panels",
    "reload.passwords",
    "reload.props",
    "reload.restmap",
    "reload.savedsearches",
    "reload.searchbnf",
    "reload.searchscripts",
    "reload.server",
    "reload.tags",
    "reload.telemetry",
    "reload.times",
    "reload.transforms",
    "reload.ui-prefs",
    "reload.ui-tour",
    "reload.views",
    "reload.viewstates",
    "reload.visualizations",
    "reload.web",
    "reload.workflow_actions",
    "reload.workload_pools",
    "reload.workload_rules",
    "reload.workload_policy",
    "reload.inputs",
    "reload.wmi",
    "reload.inputs.monitor",
    "reload.inputs.batch",
    "reload.inputs.script",
    "reload.inputs.http",
    "reload.inputs.udp",
    "reload.outputs.http",
    "reload.outputs.indexAndForward",
    "reload.outputs.indexer_discovery",
    "reload.outputs.remote_queue",
    "reload.outputs.rfs",
    "reload.outputs.syslog",
    "reload.outputs.tcpout",
    "reload.server.config_change_tracker",
    # "reload.user-prefs"
]

re_props_class = re.compile(r"^SEDCMD|^TRANSFORMS|^RULESET|^MORE_THAN|^LESS_THAN.*")
re_props_lookup = re.compile(r"^LOOKUP.*")

gdi_props = [
    r'^SEDCMD',
    r'^TRANSFORMS',
    r'^RULESET',
    r'^MORE_THAN',
    r'^LESS_THAN',
    r'^_actions$',
    r'^ADD_EXTRA_TIME_FIELDS$',
    r'^ANNOTATE_PUNCT$',
    r'^BREAK_ONLY_BEFORE$',
    r'^BREAK_ONLY_BEFORE_DATE$',
    r'^CHARSET$',
    r'^CHECK_FOR_HEADER$',
    r'^CHECK_METHOD$',
    r'^DATETIME_CONFIG$',
    r'^DETERMINE_TIMESTAMP_DATE_WITH_SYSTEM_TIME$',
    r'^EVENT_BREAKER$',
    r'^EVENT_BREAKER_ENABLE$',
    r'^FIELD_DELIMITER$',
    r'^FIELD_HEADER_REGEX$',
    r'^FIELD_NAMES$',
    r'^FIELD_QUOTE$',
    r'^HEADER_FIELD_ACCEPTABLE_SPECIAL_CHARACTERS$',
    r'^HEADER_FIELD_DELIMITER$',
    r'^HEADER_FIELD_LINE_NUMBER$',
    r'^HEADER_FIELD_QUOTE$',
    r'^HEADER_MODE$',
    r'^INDEXED_EXTRACTIONS$',
    r'^JSON_TRIM_BRACES_IN_ARRAY_NAMES$',
    r'^LB_CHUNK_BREAKER$',
    r'^LB_CHUNK_BREAKER_TRUNCATE$',
    r'^LEARN_MODEL$',
    r'^LEARN_SOURCETYPE$',
    r'^LINE_BREAKER$',
    r'^LINE_BREAKER_LOOKBEHIND$',
    r'^MAX_DAYS_AGO$',
    r'^MAX_DAYS_HENCE$',
    r'^MAX_DIFF_SECS_AGO$',
    r'^MAX_DIFF_SECS_HENCE$',
    r'^MAX_EVENTS$',
    r'^MAX_TIMESTAMP_LOOKAHEAD$',
    r'^METRICS_PROTOCOL$',
    r'^METRIC-SCHEMA-TRANSFORMS$',
    r'^MISSING_VALUE_REGEX$',
    r'^MUST_BREAK_AFTER$',
    r'^MUST_NOT_BREAK_AFTER$',
    r'^MUST_NOT_BREAK_BEFORE$',
    r'^NO_BINARY_CHECK$',
    r'^PREAMBLE_REGEX$',
    r'^PREFIX_SOURCETYPE$',
    r'^SEGMENTATION$',
    r'^SHOULD_LINEMERGE$',
    r'^STATSD-DIM-TRANSFORMS$',
    r'^STATSD_EMIT_SINGLE_MEASUREMENT_FORMAT$',
    r'^TIME_FORMAT$',
    r'^TIME_PREFIX$',
    r'^TIMESTAMP_FIELDS$',
    r'^TRUNCATE$',
    r'^TZ$',
    r'^TZ_ALIAS$',
    r'^detect_trailing_nulls$',
    r'^force_local_processing$',
    r'^given_type$',
    r'^initCrcLength$',
    r'^invalid_cause$',
    r'^is_valid$',
    r'^maxDist$',
    r'^priority$',
    r'^sourcetype$',
    r'^termFrequencyWeightedDist$',
    r'^unarchive_cmd$',
    r'^unarchive_sourcetype$'
    ]

re_gdi_props = re.compile("|".join(gdi_props), re.IGNORECASE)

default_stanzas = [
    r"^default$",
    r"^general$",
    r"^global$",
    # SplunkConfParser.NOSECTION
    ]

re_default_stanzas = re.compile("|".join(default_stanzas), re.IGNORECASE)

conflict_index_names = [
	"audit",
	"defaultdb",
	"fishbucket",
	"historydb",
	"kvstore",
	"persistentstorage",
	"summarydb"
    ]

weird_indexes = [
	"_audit",
	"_configaudit",
	"_configtracker",
    "_dsappevent",
    "_dsclient",
    "_dsphonehome",
	"_internal",
	"_introspection",
	"_metrics",
	"_metrics_rollup",
	"_telemetry",
	"_thefishbucket",
	"history",
	"main",
	"provider-family:hadoop",
	"splunklogger",
	"summary",
	"volume:_splunk_summaries",
    ]

disallowed_conf_files = [
    # 'akka_application.conf',
    'default-mode.conf',
    'deployment.conf',
    'deploymentclient.conf',
    'eventgen.conf',
    'global-banner.conf',
    'health.conf',
    'kerberos_client.conf',
    'limits.conf',
    'migration.conf',
    'outputs.conf',
    'passwords.conf',
    'perfmon.conf',
    'serverclass.conf',
    'telemetry.conf',
    'ui-prefs.conf',
    'ui-tour.conf',
    'viewstates.conf',

    ]

# for checking SPL in searches

re_spl_sep = re.compile(r"""\s*(?:(?<!["']).)(?<!\\)[\|\[]+\s*""", flags=re.DOTALL)
# re_spl_sep = re.compile(r"\s*(?<!\\)[\|]\s*")

re_spl_loadjob = re.compile(r"loadjob\s+savedsearch\s*=[\s\"]*(?P<owner>[^:]+):(?P<app_title>[^:]+):(?P<search_title>[^\"\|\]\s]+)")
# re_spl_index = re.compile(r"index\s*=\s*(\"[^\"]\"|\w+)[\s\]]")
# re_spl_index_eq = re.compile(r"[^\"]index\s*=\s*(\"?)([^\1\s\)\\]+)\1")
# re_spl_index_eq = re.compile(r"index\s*=\s*([\"])?(\S*?)(?:\1|\s)")
re_spl_index_eq = re.compile(r"index\s*(?:in|=+)\s*([\"])?(\S*?)(\1|\s)")
re_spl_index_in = re.compile(r"[^\"]index\s*=\s*([\'|\"]?)(.+?)\1[\s\]\[\|]")
re_spl_index = re.compile(r"index\s*=\s*(\"[^\"]+\"|\'[^\']+\'|\w+)[\s\]\|]")
re_spl_lookup = re.compile(r"^lookup[^\]]*")
re_spl_outputlookup = re.compile(r"^outputlookup[^\]]*")
re_spl_inputlookup = re.compile(r"^inputlookup[^\]]*")
re_spl_collect = re.compile(r"^collect[^\]]*")
re_spl_dbx = re.compile(r"^(?:filter)?dbx[^\]]{,80}")
re_spl_sendmail = re.compile(r"^sendmail[^\]]*")
re_spl_script = re.compile(r"^script[^\]]*")
re_spl_sendalert = re.compile(r"^sendalert[^\]]*")
re_spl_tscollect = re.compile(r"^tscollect[^\]]*")
re_spl_xs = re.compile(r"^xs(?!hell)[^\]]*")
re_spl_ldap = re.compile(r"^ldap[^\]]*")
re_spl_rest = re.compile(r"^rest[^\]]*")
re_spl_nslookup = re.compile(r"^nslookup[^\]]*")