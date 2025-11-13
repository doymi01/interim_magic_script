##################################################
# PROCESS AUTHENTICATION.CONF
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
allowed_stanzas = [
    r"^roleMap_",
    r"^userToRoleMap_"
]
allowed_options = []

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
def process_authentication_conf(d_conf: SplunkConfParser,
                                l_conf: SplunkConfParser,
                                fix: bool = False,
                                flavor: str = 'custom',
                                category: str = None,
                                sort: bool = False):

    """Cleans and parses authentication.conf within a single app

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

    # informational elements
    index_ref = set()
    errors = set()
    warnings = set()
    info= set()

    for confObj in [d_conf, l_conf]:

        # DO STUFF
        if fix:

            confObj, _errors, _warnings = common_filters(confObj,
                                                       disallowed_stanzas,
                                                       disallowed_options,
                                                       allowed_stanzas,
                                                       allowed_options)
            errors = errors.union(_errors)
            warnings = warnings.union(_warnings)

            _tmp = SplunkConfParser()
            for section in [ s for s in confObj.sections() ]:
                if section.startswith("roleMap_"):
                    _tmp.add_section(section)
                    # we are going to want to lower-case all the roleMap items
                    for option, value in confObj.items(section):
                        # might as well sort them
                        value = ";".join(sorted([ v for v in value.strip(";").split(";") ]))
                        _tmp.set(section, option.lower(), value)

                    # Roles must not be mapped to Splunk Cloud Platform system roles:
                    # admin, splunk-system-role, app-installer, index-manager,
                    # internal_ops_admin, and internal_monitoring.

                    # find all that are not allowed and remove or modify them.
                    for key, value in _tmp.items(section):
                        if key == 'admin':
                            # verboten

                            # check to insure sc_admin role is not
                            # already present and merge admin and sc_admin
                            # if it is
                            if _tmp.has_option(section, 'sc_admin'):
                                _sc_admin = [ x.lower() for x in map(str.strip, [r for r in _tmp.get(section, 'sc_admin').strip(";").split(";")])]
                            else:
                                _sc_admin = []

                            _tmp.remove_option(section, 'admin')
                            _admin = [ x.lower() for x in map(str.strip, [r for r in value.strip(";").split(";")])]
                            _tmp.set(section, 'sc_admin', ";".join(sorted(set(_sc_admin).union(set(_admin)))))

                        elif key in [x for x in disallowed_role_imports if x != "sc_admin" ]:
                            _tmp.remove_option(section, key)

                elif section.startswith("userToRoleMap_"):
                    _tmp.add_section(section)
                    for username, roles, real_name, email in [(k, *(v+"::::").split("::")[:3]) for k, v in confObj.items(section)]:
                        roles.strip(";")
                        _roles = ";".join(sorted(set([ (lambda x: 'sc_admin' if x == 'admin' else x.strip())(x.lower()) for x in roles.split(";")])))
                        _tmp.set(section, username, "::".join([_roles, real_name, email]))

            confObj.clear()
            confObj.read_dict(_tmp)
            del _tmp

    if sort:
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