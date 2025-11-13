import logging
import os
import re
import sys

from ... import BadConfError, trace_wrapper
from ..._conf_parser import SplunkConfParser
from ...common.exceptions import *
from .._constraints import *

log = logging.getLogger(__name__)
debug = log.debug

class BaseConf():

    disallowed_collections_stanzas = []
    disallowed_stanzas = []
    disallowed_options = []
    allowed_stanzas = []
    allowed_options = []

    @staticmethod
    def common_filters(confObj: SplunkConfParser,
                    disallowed_stanzas: list,
                    disallowed_options: list,
                    allowed_stanzas: list,
                    allowed_options: list):

        warnings = set()
        errors = set()
        info = set()

        re_disallowed_stanzas = re.compile("|".join(disallowed_stanzas), flags=re.IGNORECASE)
        re_disallowed_options = re.compile("|".join(disallowed_options), flags=re.IGNORECASE)
        re_allowed_stanzas = re.compile("|".join(allowed_stanzas), flags=re.IGNORECASE)
        re_allowed_options = re.compile("|".join(allowed_options), flags=re.IGNORECASE)

        if allowed_stanzas:
            for section in [s for s in confObj.sections() if not re_allowed_stanzas.search(s)]:
                debug("removing stanza %s", section)
                warnings = warnings.union({(f"Prohibited Stanza: '{section}' removed")})
                confObj.remove_section(section)

        if allowed_options:
            for section in confObj.sections():
                for option in [ k for k,v in confObj.items(section) if not re_allowed_options.search(k)]:
                    debug("removing %s, %s", section, option)
                    warnings = warnings.union({(f"Prohibited Option: '{option}' removed from '{section}'")})
                    confObj.remove_option(section, option)

        if disallowed_stanzas:
            for section in [s for s in confObj.sections() if re_disallowed_stanzas.search(s)]:
                debug("removing stanza %s", section)
                warnings = warnings.union({(f"Prohibited Stanza: '{section}' removed")})
                confObj.remove_section(section)

        if disallowed_options:
            for section in confObj.sections():
                for option in [ k for k,v in confObj.items(section) if re_disallowed_options.search(k)]:
                    debug("removing %s, %s", section, option)
                    warnings = warnings.union({(f"Prohibited Option: '{option}' removed from '{section}'")})
                    confObj.remove_option(section, option)

        return confObj, errors, warnings, info

    @trace_wrapper()
    def __init__(self, name, app_path):
        self.name = name
        self.app_name = os.path.basename(app_path)
        self.default = SplunkConfParser()
        self.local = SplunkConfParser()

        self._merged = SplunkConfParser()
        self._global = SplunkConfParser()
        self._gdi = None
        self._search = None
        self._lookup = None
        self._idx = None
        self._input = None

        self.warnings = set()
        self.errors = set()
        self.info = set()
        self.exceptions = set()

        self.local_path = os.path.join(app_path, 'local', name)
        self.default_path = os.path.join(app_path, 'default', name)

        self.log = logging.getLogger(__class__.__name__)

    
    @trace_wrapper()
    def _fix_for_cloud(self):
        for confObj in [self.default, self.local]:
            confObj, _errors, _warnings, _info = self.common_filters(confObj,
                                                    self.disallowed_stanzas,
                                                    self.disallowed_options,
                                                    self.allowed_stanzas,
                                                    self.allowed_options)
            self.errors = self.errors.union(_errors)
            self.warnings = self.warnings.union(_warnings)
            self.info = self.info.union(_info)
        return _errors, _warnings, _info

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
    def global_str(self):
        self._global.clear()
        self._global.read_dict({k:v for k,v in self.merged.items() if re_default_stanzas.search(k)})
        return self._global.dumps(suppress_header=True)
    
    @trace_wrapper()
    def load(self):

        try:
            self.default.load(self.default_path)
        except FileNotFoundError:
            pass
        except BadConfError as exc:
            self.log.error("%s/default/%s - %s" % (self.app_name,self.name,exc._description))

        try:
            self.local.load(self.local_path)
        except FileNotFoundError:
            pass
        except BadConfError as exc:
            self.log.error("%s/default/%s - %s" % (self.app_name,self.name,exc._description))

    @trace_wrapper()
    def process(self, target='cloud'):
        return self._fix_for_cloud()

class Alert_actionsConf(BaseConf):

    disallowed_stanzas = [
        r'^email$'
        ]

    disallowed_options = [
        r"^mailserver$"
        ]

    @trace_wrapper()
    def __init__(self, name="alert_actions.conf", path=None):
        super().__init__(name, path)


class AppConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="app.conf", path=None):
        super().__init__(name, path)
        self.default.read_dict({
            'install': {'state': 'enabled'},
            'launcher': {'author': 'Splunk Professional Services', 'description': 'App prepared by The Magic Script for Splunk Cloud migration', 'version': '1.0.0'},
            'package': {'id': self.app_name, 'check_for_updates': '0'},
            'ui': {'label': self.app_name},
            'id': {'name': self.app_name, 'version': '1.0.0'},
        })

    def _check_state(self):
        return self.merged.get('install', 'state', fallback='enabled') == 'enabled'

    def _fix_for_cloud(self):
        for confObj in [self.default, self.local]:
            _tmp = SplunkConfParser()
            _tmp.read_dict({
                'install': {'state': 'enabled'},
                'launcher': {'author': 'Splunk Professional Services', 'description': 'App prepared by The Magic Script for Splunk Cloud migration', 'version': '1.0.0'},
                'package': {'id': self.app_name, 'check_for_updates': '0'},
                'ui': {'label': self.app_name},
                'id': {'name': self.app_name, 'version': '1.0.0'},
            })
            _tmp.read_dict(confObj)
            confObj.clear
            confObj.read_dict(_tmp)
            del _tmp

        return super()._fix_for_cloud()

    @property
    def is_disabled(self):
        return not self._check_state()

    @property
    def version(self):
        return self.merged.get('launcher', 'version')

    def cloud_ready(self):
        pass


class AuditConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="audit.conf", path=None):
        super().__init__(name, path)


class AuthenticationConf(BaseConf):

    allowed_stanzas = [
        r"^roleMap_",
        r"^userToRoleMap_"
    ]

    disallowed_role_imports = [
        "admin",
        "sc_admin",
        "splunk-system-role",
        "app-installer",
        "index-manager",
        "internal_ops_admin",
        "internal_monitoring"
        ]

    @trace_wrapper()
    def __init__(self, name="authentication.conf", path=None):
        super().__init__(name, path)


class AuthorizeConf(BaseConf):

    cloud_capabilities = [
        "commands:user_configurable",
        "capability::cloud_internal",
        "capability::acs_list_ip_allow_list",
        "capability::acs_list_outbound_ports",
        "capability::acs_edit_outbound_ports",
        "capability::acs_list_federated_providers",
        "capability::acs_edit_federated_providers",
        "capability::acs_list_private_connectivity",
        "capability::acs_edit_private_connectivity",
        "capability::acs_edit_maintenance_windows",
        "capability::acs_list_maintenance_windows",
        "capability::edit_edge_processor",
        "capability::run_noah_command"
    ]

    disallowed_roles = [
        "default",
        "role_admin",
        "role_sc_admin",
        "role_ps_admin",
        "role_apps",
        "role_can_delete",
        "role_cmon_role",
        # "role_power",
        # "role_user",
        "role_ess_admin",
        "role_ess_analyst",
        "role_ess_user",
        "role_itoa_user",
        "role_itoa_analyst",
        "role_itoa_team_admin",
        "role_itoa_admin",
        "role_app-installer",
        "role_index-manager",
        "role_internal_automation_role",
        "role_internal_ops_admin",
        "role_internal_monitoring",
        "role_observability_role",
        "role_tokens_auth",
        "tokens_auth"
        ]

    disallowed_role_imports = [
        "admin",
        "sc_admin",
        "ps_admin",
        "splunk-system-role",
        "app-installer",
        "index-manager",
        "internal_ops_admin",
        "internal_monitoring",
        "cloud_internal"
        ]

    allowed_capabilities = [
        "accelerate_search",
        "acs_edit_federated_providers",
        "acs_edit_maintenance_windows",
        "acs_edit_outbound_ports",
        "acs_edit_private_connectivity",
        "acs_list_federated_providers",
        "acs_list_ip_allow_list",
        "acs_list_maintenance_windows",
        "acs_list_outbound_ports",
        "acs_list_private_connectivity",
        "admin_all_objects",
        "change_authentication",
        "change_own_password",
        "delete_by_keyword",
        "delete_messages",
        "dmc_deploy_apps",
        "dmc_deploy_token_http",
        "edit_authentication_extensions",
        "edit_auto_ui_updates",
        "edit_dashboard_allow_list",
        "edit_edge_processor",
        "edit_field_filter",
        "edit_global_banner",
        "edit_health_subset",
        "edit_httpauths",
        "edit_ingest_rulesets",
        "edit_input_defaults",
        "edit_ip_allow_list",
        "edit_local_apps",
        "edit_log_alert_event",
        "edit_manager_xml",
        "edit_metric_schema",
        "edit_own_objects",
        "edit_roles_grantable",
        "edit_search_concurrency_scheduled",
        "edit_search_schedule_priority",
        "edit_search_schedule_window",
        "edit_search_scheduler",
        "edit_server",
        "edit_sourcetypes",
        "edit_statsd_transforms",
        "edit_storage_passwords",
        "edit_tcp_stream",
        "edit_tokens_all",
        "edit_tokens_own",
        "edit_tokens_settings",
        "edit_upload_and_index",
        "edit_user",
        "edit_view_html",
        "edit_web_features",
        "edit_webhook_allow_list",
        "edit_workload_rules",
        "embed_report",
        "export_results_is_visible",
        "fsh_manage",
        "get_metadata",
        "get_typeahead",
        "indexes_edit",
        "indexes_list_all",
        "input_file",
        "list_accelerate_search",
        "list_all_objects",
        "list_dist_peer",
        "list_health_subset",
        "list_httpauths",
        "list_ingest_rulesets",
        "list_inputs",
        "list_introspection",
        "list_metrics_catalog",
        "list_search_head_clustering",
        "list_search_scheduler",
        "list_settings",
        "list_storage_passwords",
        "list_token_http",
        "list_tokens_all",
        "list_tokens_own",
        "list_tokens_scs",
        "list_workload_pools",
        "list_workload_rules",
        "metric_alerts",
        "output_file",
        "pattern_detect",
        "read_internal_libraries_settings",
        "request_remote_tok",
        "rest_access_server_endpoints",
        "rest_apps_management",
        "rest_apps_view",
        "rest_properties_get",
        "rest_properties_set",
        "restart_reason",
        "run_collect",
        "run_commands_ignoring_field_filter",
        "run_custom_command",
        "run_dump",
        "run_mcollect",
        "run_msearch",
        "run_sendalert",
        "run_walklex",
        "schedule_rtsearch",
        "schedule_search",
        "search",
        "select_workload_pools",
        "splunk_mobile_administration",
        "uf_config_rest",
        "upload_lookup_files",
        "upload_mmdb_files",
        "srchDiskQuota",
        "srchJobsQuota",
        "rtSrchJobsQuota",
        "srchMaxTime",
        "cumulativeSrchJobsQuota",
        "cumulativeRTSrchJobsQuota",
        "srchFilterSelecting",
        "srchIndexesAllowed",
        "srchIndexesDefault",
        "grantableRoles",
        "srchFilter"
    ]

    es_capabilities = [
        "edit_uba_settings",
        "edit_cam_queue",
        "edit_modinput_configuration_check",
        "edit_notable_events",
        "list_app_certs",
        "edit_app_certs ",
        "delete_app_certs",
        "edit_modinput_data_migrator",
        "edit_modinput_dm_accel_settings",
        "edit_modinput_whois",
        "edit_correlationsearches",
        "edit_modinput_es_deployment_manager",
        "edit_es_navigation",
        "edit_modinput_identity_manager",
        "edit_log_review_settings",
        "edit_lookups",
        "edit_managed_configurations",
        "edit_reviewstatuses",
        "edit_suppressions",
        "edit_notable_events",
        "edit_per_panel_filters",
        "edit_modinput_app_permissions_manager",
        "edit_modinput_threatlist",
        "edit_risk_factors",
        "edit_threat_intel_collections",
        "edit_modinput_ess_content_importer",
        "migrate_correlationsearches",
        "edit_managed_configurations",
        "manage_all_investigations",
        "edit_sequence_templates",
        "edit_analyticstories",
        "edit_timeline",
        "can_own_notable_events",
        "edit_modinput_app_imports_update"
    ]

    disallowed_capabilities = [
        "admin_all_objects",
        "change_authentication"
        ]

    @trace_wrapper()
    def __init__(self, name="authorize.conf", path=None):
        super().__init__(name, path)


class BookmarksConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="bookmarks.conf", path=None):
        super().__init__(name, path)


class ChecklistConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="checklist.conf", path=None):
        super().__init__(name, path)


class CollectionsConf(BaseConf):

    disallowed_collections_stanzas = [
        "default",
        "SavedSearchHistory",
        "SearchHeadClusterHealthStates",
        "SamlIdpCerts",
        "SSLCertificates",
        "SearchHeadClusterMemberInfo",
        "JsonWebTokensV1"
        ]

    disallowed_stanzas = [
        r"^JsonWebTokensV1$",
        r"^SamlIdpCerts$",
        r"^SSLCertificates$",
    ]

    @trace_wrapper()
    def __init__(self, name="collections.conf", path=None):
        super().__init__(name, path)

    def process(self, target='cloud'):
        return super().process(target)

class CommandsConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="commands.conf", path=None):
        super().__init__(name, path)


class DatamodelsConf(BaseConf):
    
    disallowed_options = ['vsid']

    @trace_wrapper()
    def __init__(self, name="datamodels.conf", path=None):
        super().__init__(name, path)


class DatatypesbnfConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="datatypesbnf.conf", path=None):
        super().__init__(name, path)


class Default_modeConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="default-mode.conf", path=None):
        super().__init__(name, path)


class DeploymentclientConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="deploymentclient.conf", path=None):
        super().__init__(name, path)


class DeploymentConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="deployment.conf", path=None):
        super().__init__(name, path)


class DistsearchConf(BaseConf):
    allowed_stanzas = [
        r'^replicationWhitelist$',
        r'^replicationAllowlist$',
        r'^replicationBlacklist$',
        r'^replicationDenylist$'
        ]
    @trace_wrapper()
    def __init__(self, name="distsearch.conf", path=None):
        super().__init__(name, path)


class EventdiscovererConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="eventdiscoverer.conf", path=None):
        super().__init__(name, path)


class Event_renderersConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="event_renderers.conf", path=None):
        super().__init__(name, path)


class EventtypesConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="eventtypes.conf", path=None):
        super().__init__(name, path)


class FederatedConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="federated.conf", path=None):
        super().__init__(name, path)


class FieldsConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="fields.conf", path=None):
        super().__init__(name, path)


class Global_bannerConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="global-banner.conf", path=None):
        super().__init__(name, path)


class HealthConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="health.conf", path=None):
        super().__init__(name, path)


class IndexesConf(BaseConf):

    disallowed_stanzas = [
        r"^volume:"
    ]

    allowed_options = [
        r"^homePath$",
        r"^coldPath$",
        r"^thawedPath$",
        r"^frozenTimePeriodInSecs$",
        r"^datatype$",
        r"^disabled$"
        ]

    @trace_wrapper()
    def __init__(self, name="indexes.conf", path=None):
        super().__init__(name, path)


class InputsConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="inputs.conf", path=None):
        super().__init__(name, path)


class LimitsConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="limits.conf", path=None):
        super().__init__(name, path)


class LiteralsConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="literals.conf", path=None):
        super().__init__(name, path)


class LivetailConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="livetail.conf", path=None):
        super().__init__(name, path)


class MacrosConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="macros.conf", path=None):
        super().__init__(name, path)


class MessagesConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="messages.conf", path=None):
        super().__init__(name, path)


class Metric_alertsConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="metric_alerts.conf", path=None):
        super().__init__(name, path)


class Metric_rollupsConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="metric_rollups.conf", path=None):
        super().__init__(name, path)


class MigrationConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="migration.conf", path=None):
        super().__init__(name, path)


class MultikvConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="multikv.conf", path=None):
        super().__init__(name, path)


class OutputsConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="outputs.conf", path=None):
        super().__init__(name, path)


class PasswordsConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="passwords.conf", path=None):
        super().__init__(name, path)


class Procmon_filtersConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="procmon-filters.conf", path=None):
        super().__init__(name, path)


class PropsConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="props.conf", path=None):
        super().__init__(name, path)


class PubsubConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="pubsub.conf", path=None):
        super().__init__(name, path)


class RestmapConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="restmap.conf", path=None):
        super().__init__(name, path)


class SavedsearchesConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="savedsearches.conf", path=None):
        super().__init__(name, path)


class SearchbnfConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="searchbnf.conf", path=None):
        super().__init__(name, path)


class SegmentersConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="segmenters.conf", path=None):
        super().__init__(name, path)


class ServerclassConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="serverclass.conf", path=None):
        super().__init__(name, path)


class ServerConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="server.conf", path=None):
        super().__init__(name, path)


class Source_classifierConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="source-classifier.conf", path=None):
        super().__init__(name, path)


class SourcetypesConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="sourcetypes.conf", path=None):
        super().__init__(name, path)


class Splunk_launchConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="splunk-launch.conf", path=None):
        super().__init__(name, path)


class TagsConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="tags.conf", path=None):
        super().__init__(name, path)


class TimesConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="times.conf", path=None):
        super().__init__(name, path)


class TransactiontypesConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="transactiontypes.conf", path=None):
        super().__init__(name, path)


class TransformsConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="transforms.conf", path=None):
        super().__init__(name, path)


class Ui_prefsConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="ui-prefs.conf", path=None):
        super().__init__(name, path)


class Ui_tourConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="ui-tour.conf", path=None):
        super().__init__(name, path)


class User_prefsConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="user-prefs.conf", path=None):
        super().__init__(name, path)


class User_seedConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="user-seed.conf", path=None):
        super().__init__(name, path)


class VisualizationsConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="visualizations.conf", path=None):
        super().__init__(name, path)


class WebConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="web.conf", path=None):
        super().__init__(name, path)


class Web_featuresConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="web-features.conf", path=None):
        super().__init__(name, path)


class WmiConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="wmi.conf", path=None):
        super().__init__(name, path)


class Workflow_actionsConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="workflow_actions.conf", path=None):
        super().__init__(name, path)


class Workload_policyConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="workload_policy.conf", path=None):
        super().__init__(name, path)


class Workload_poolsConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="workload_pools.conf", path=None):
        super().__init__(name, path)


class Workload_rulesConf(BaseConf):

    @trace_wrapper()
    def __init__(self, name="workload_rules.conf", path=None):
        super().__init__(name, path)