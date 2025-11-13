##################################################
# PROCESS SAVEDSEARCHES.CONF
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
disallowed_options = ['vsid']
allowed_stanzas = []
allowed_options = []

# SAVEDSEARCHES_REST = r"curl -X POST -k -u ${{STACK_USERNAME}}:${{STACK_PASSWORD}} https://${{TARGET}}/servicesNS/{user}/{app}/saved/searches/{section}"

# for checking SPL in searches
re_spl_sep = re.compile(r"\s*(?<!\\)[\|]\s*")

re_spl_loadjob = re.compile(r"loadjob\s+savedsearch\s*=[\s\"]*(?P<owner>[^:]+):(?P<app_title>[^:]+):(?P<search_title>[^\"\|\]\s]+)")
# re_spl_index = re.compile(r"index\s*=\s*(\"[^\"]\"|\w+)[\s\]]")
re_spl_index_eq = re.compile(r"[^\"]index\s*=\s*(\"?)([^\1\s\)\\]+)\1")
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


@trace_wrapper()
def process_savedsearches_conf(d_conf: SplunkConfParser,
                               l_conf: SplunkConfParser,
                               fix: bool = False,
                               flavor: str = 'custom',
                               category: str = None,
                               sort: bool = False):

    # extra artifact parsers
    global_conf = SplunkConfParser()
    gdi_conf = SplunkConfParser()
    search_conf = SplunkConfParser()
    lookup_conf = SplunkConfParser()
    idx_conf = SplunkConfParser()
    hec_conf = SplunkConfParser()
    input_conf = SplunkConfParser()
    # for items that might use REST
    post_install_conf = SplunkConfParser()

    # informational elements
    errors = set()
    warnings = set()
    info = set()

    # specifics for this conf file
    keys = set()
    index_ref = set()
    scheduled = []

    # preserve the current state of everything since
    # we are going to delete things from default
    m_conf = d_conf + l_conf

    for confObj in [d_conf, m_conf]:
        debug("d_conf: %s", confObj is d_conf)

        # DO STUFF
        if fix:
            confObj, _errors, _warnings = common_filters(confObj,
                                                       disallowed_stanzas,
                                                       disallowed_options,
                                                       allowed_stanzas,
                                                       allowed_options)
            errors = errors.union(_errors)
            warnings = warnings.union(_warnings)

            # default stanza is allowed in savedsearches.conf

            # TODO If this is a merged app via shc deployer that is not going to be overwritten
            # by this fix (usually splunkbase apps), we need to do something different, but I'm
            # not sure what.
            if confObj is d_conf:
                # remove enableSched from default
                for section, option in [(s, 'enableSched') for s in confObj.sections() if confObj.has_option(s, 'enableSched')]:
                    debug("removing %s, %s", section, option)
                    if truth(confObj.get(section, option)) and flavor == 'custom' or category == 'archived_spunkbase':
                        warnings = warnings.union({(f"Prohibited Option: '{option}' removed from default '{section}'")})
                        confObj.remove_option(section, option)

            else:

                debug("working on m_conf")
                # remove redundant enableSched = false
                for section, option in [(s, 'enableSched') for s in confObj.sections() if confObj.has_option(s, 'enableSched') ]:
                    if not truth(confObj.get(section, 'enableSched')) and flavor == 'custom' or category == 'archived_spunkbase':
                        debug("removing %s, %s", section, option)
                        confObj.remove_option(section, option)
                    else:
                        # create a filter to remove the enabled searches with subtraction later
                        if not post_install_conf.has_section(section):
                            post_install_conf.add_section(section)
                        post_install_conf.set(section, 'enableSched', confObj.get(section, 'enableSched'))

            ##################################################
            # CHECK THE CRON SCHEDULE
            ##################################################
            for section in [ s for s in confObj.sections() if confObj.has_option(s, 'cron_schedule')]:

                cronstr = nullif(confObj.get(section, 'cron_schedule'), '')
                debug("%s has cron %s", section, cronstr)
                if cronstr:
                    cron = Cron(cronStr=cronstr)
                else:
                    debug("cron is empty")
                    confObj.remove_option(section, 'cron_schedule')
                    continue
                if confObj is d_conf:
                    debug("new cron is %s", cron.__str__())
                    confObj.set(section, 'cron_schedule', cron.__str__())
                else:
                    _cron, _skew = cron.optimize_min
                    debug("cron: %s, skew: %s", _cron, _skew)

                    confObj.set(section, 'cron_schedule', _cron)

                    if _skew:
                        confObj.set(section, 'allow_skew',  _skew)

                    if _cron != cron.__str__():
                        # if the cron has been updated, then capture for
                        # post install
                        if not post_install_conf.has_section(section):
                            post_install_conf.add_section(section)

                        post_install_conf.set(section, 'cron_schedule', _cron)

                        if _skew:
                            post_install_conf.set(section, 'allow_skew',  _skew)

            ##################################################
            # CHECK EACH SEARCH FOR PROBLEMS
            ##################################################
            for section in confObj.sections():

                item_list = [
                    ('dispatch.earliest_time', '-24h'),
                    ('dispatch.latest_time', 'now')
                ]

                for option, default in item_list:
                    if confObj.has_option(section, option):
                        value = nullif(confObj.get(section, option), '')
                        if confObj is d_conf:
                            if value:
                                confObj.set(section, option, value)
                            else:
                                confObj.set(section, option, default)
                        else:
                            if value:
                                confObj.set(section, option, value)
                            else:
                                confObj.remove_option(section, option)
                    elif confObj is d_conf:
                        confObj.set(section, option, default)

                ##################################################
                # CHECK FOR ALERT ACTIONS
                ##################################################
                for option in [ option for option, value in confObj.items(section) if option.startswith('action.') and truth(value)]:
                    action = re.search(r'^action\.([^\.]*)$', option)
                    if action:
                        _action = action.group(1)

                        if _action in ['script']:
                            errors = errors.union({f"Manual Remediation Required: '{option}' found in '{section}'"})
                        else:
                            info = info.union({f"Enabled Alert Action: '{_action}' found in '{section}'"})

                ##################################################
                # CHECK SEARCH FOR ERRORS AND WARNINGS
                ##################################################
                from ...magic_script.utils import inspect_search

                if confObj.has_option(section, 'search'):
                    search_string = nullif(confObj.get_as_one_line(section, 'search'), '')
                    if search_string is not None:
                        assert SplunkConfParser.ESC_NL not in search_string
                        warnings, errors, info, index_ref, keys = map(lambda x, y: x.union(y), inspect_search(search_string, section), [warnings, errors, info, index_ref, keys])
                    else:
                        info = info.union({f"'{section}' has no search string"})
                elif section not in ['default']:
                    info = info.union({(f"'{section}' has no search attribute")})

        else:
            # DO DIFFERENT STUFF
            pass

        if confObj is not d_conf:
            l_conf = confObj - d_conf

    if sort:
        d_conf = d_conf.sorted()
        l_conf = l_conf.sorted()

    m_conf = d_conf + l_conf

    # get all the enabled scheduled searches and remove them for vetting
    for section in [ s for s in m_conf.sections() if m_conf.has_option(s, 'enableSched') and truth(m_conf.get(s, 'enableSched'))]:
        m_conf.remove_option(section, 'enableSched')
        # scheduled.append(SAVEDSEARCHES_REST.format(user='nobody', section=section))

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

    if scheduled:
        result.update({'scheduled': sorted(scheduled)})
    if index_ref:
        result.update({'indexes_referenced': sorted(index_ref)})
    if keys:
        result.update({'keys': sorted(keys)})
    if errors:
        result.update({'errors': sorted(errors)})
    if warnings:
        result.update({'warnings': sorted(warnings)})
    if info:
        result.update({'info': sorted(info)})

    return d_conf, l_conf, result
