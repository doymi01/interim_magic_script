##################################################
# PROCESS AUTHORIZE.CONF
##################################################
import logging
import re
from urllib.parse import quote

from ....adapters import SplunkConfParser
from ...magic_script.classes.cron import Cron
from ...magic_script.confs.common import *
from ...magic_script.exceptions import (EmptyCronError,
                                                   InvalidCronError,
                                                   InvalidIndexError)
from ...magic_script.utils import truth
from ...magic_script.constraints import (conflict_index_names,
                                                          re_default_stanzas,
                                                          weird_indexes)
from ...magic_script.utils import nullif
from ...common.wrappers import trace_wrapper

logger = logging.getLogger(__name__)
debug = logger.debug

disallowed_stanzas = []
disallowed_options = []
allowed_stanzas = []
allowed_options = []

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

# role_user_lists = [
#     r'capabilities',
# ]

# cumulativeRTSrchJobsQuota
# cumulativeSrchJobsQuota
# defaultApp
# fieldFilter-<fieldname>
# fieldFilterLimit
# imported_capabilities
# imported_roles
# imported_rtSrchJobsQuota
# imported_rtSrchJObsQuota
# imported_srchDiskQuota
# imported_rtSrchJObsQuota
# imported_srchFilter
# imported_srchIndexesAllowed
# imported_srchIndexesDefault
# imported_srchJobsQuota
# imported_srchTimeWin
# imported_srchTimeWin
# rtSrchJobsQuota
# srchDiskQuota
# srchFilter
# srchIndexesAllowed
# srchIndexesDefault
# srchIndexesDisallowed
# srchJobsQuota
# srchTimeWin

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
def process_authorize_conf(d_conf: SplunkConfParser,
                           l_conf: SplunkConfParser,
                           fix: bool = False,
                           flavor: str = 'custom',
                           category: str = None,
                           sort: bool = False):
    """Cleans and parses authorize.conf within a single app

    Args:
        d_conf (SplunkConfParser): default config
        l_conf (SplunkConfParser): local config
        fix (bool, optional): Defaults to False
        flavor (str, optional): custom|builtin|splunkbase. Defaults to 'custom'.
        category (str, optional): Defaults to None
        sort (bool, optional): sort the output objects. Defaults to False.

    Returns:
        d_conf (SplunkConfParser), l_conf (SplunkConfParser), result (dict)
    """
    # extra artifact parsers
    global_conf = SplunkConfParser()
    gdi_conf = SplunkConfParser()
    search_conf = SplunkConfParser()
    lookup_conf = SplunkConfParser()
    idx_conf = SplunkConfParser()
    hec_conf = SplunkConfParser()
    input_conf = SplunkConfParser()
    post_install_conf = SplunkConfParser()

    # informational elements
    index_ref = set()
    errors = set()
    warnings = set()
    info = set()

    # all roles should be lower case
    # (splunk now throws errors in search.log)
    for confObj in [d_conf, l_conf]:
        _tmp = SplunkConfParser()
        for section in confObj.sections():
            if section in [SplunkConfParser.NONAME, SplunkConfParser.NOSECTION]:
                name = section
            elif section.startswith('role_'):
                name = section.lower()
                if name != section:
                    warnings = warnings.union({f"Role: '{section}' adjusted to '{name}'"})
            else:
                name = section

            if not _tmp.has_section(name):
                _tmp.add_section(name)
            for option, value in confObj.items(section):
                _tmp.set(name, option, value)

        confObj.clear()
        confObj.read_dict(_tmp)

    m_conf = d_conf + l_conf

    for confObj in [d_conf, m_conf]:

        if fix:

            for section in [ s for s in confObj.sections() if s in disallowed_roles ]:
                warnings = warnings.union({f"Prohibited Role: '{section}' removed"})
                confObj.remove_section(section)

            # find all the capabilities that are not allowed and remove them.
            for section in [ s for s in confObj.sections() if s in cloud_capabilities ]:
                warnings = warnings.union({f"Prohibited Capability: '{section}' removed"})
                confObj.remove_section(section)

            # find all the options and imports that are not allowed and remove them.
            for section in confObj.sections():
                for option, value in confObj.items(section):
                    if option == 'importRoles':
                        warnings = warnings.union(set(sorted([ f"Prohibited Role Import: '{r}' removed from '{section}'" for r in [ v for v in map(str.strip, value.strip(';').split(';')) ] if r in disallowed_role_imports])))
                        confObj.set(section, option, ";".join(sorted([ r.lower() for r in [ v for v in map(str.strip, value.strip(';').split(';')) ] if r not in disallowed_role_imports])))
                    # TODO mission control... ugh
                    # elif option not in [ x for x in list(set(allowed_capabilities).union(set(es_capabilities))) if x not in disallowed_capabilities ]:
                    #     warnings = warnings.union({f"Prohibited Capability: '{option}' removed from '{section}'"})
                    #     confObj.remove_option(section, option)
                    elif option in disallowed_capabilities:
                        warnings = warnings.union({f"Prohibited Capability: '{option}' removed from '{section}'"})
                        confObj.remove_option(section, option)

                if section == 'role_user':
                    # the user role cannot be uploaded in an app
                    # it can be updated post-install
                    # but it still must comply with the previous rules
                    # so it is added to post_install_conf after it is
                    # filtered if it is not empty
                    debug("found 'role_user' stanza")
                    if confObj.items('role_user'):
                        warnings = warnings.union({"Prohibited Role: 'role_user' removed"})
                        if not post_install_conf.has_section('role_user'):
                            post_install_conf.add_section('role_user')
                        for option, value in confObj.items('role_user'):
                            post_install_conf.set('role_user', option, value)
                    confObj.remove_section('role_user')

        else:
            # DO DIFFERENT STUFF
            pass

        if confObj is not d_conf:
            l_conf = confObj - d_conf

    if sort:
        info = info.union({f"Output Sorted"})
        d_conf = d_conf.sorted()
        l_conf = l_conf.sorted()

    m_conf = d_conf + l_conf

    # search-time is everything that is not index-time (easier)
    search_conf = m_conf.subtract(gdi_conf)

    result = {'status': (lambda x: 'empty' if x else f'processed by {__name__}')(m_conf.is_empty)}

    parsers = [
        (m_conf.sorted(), 'merged_content_str'),
        (d_conf, 'default_content_str'),
        (l_conf, 'local_content_str'),
        (post_install_conf, 'post_install_content_str'),
        (global_conf.sorted(), 'global_content_str'),
        (gdi_conf.sorted(), 'gdi_content_str'),
        (search_conf.sorted(), 'search_content_str'),
        (lookup_conf.sorted(), 'lookup_content_str'),
        (idx_conf.sorted(), 'index_content_str'),
        (hec_conf.sorted(), 'hec_content_str'),
        (input_conf.sorted(), 'input_content_str')
    ]

    for confObj, key in parsers:
        if confObj:
            result.update({key: confObj.__str__()})

    if index_ref:
        result.update({'indexes_referenced': sorted(index_ref)})
    if errors:
        result.update({'errors': sorted(errors)})
    if warnings:
        result.update({'warnings': sorted(warnings)})
    if info:
        result.update({'info': sorted(info)})

    return d_conf, l_conf, result