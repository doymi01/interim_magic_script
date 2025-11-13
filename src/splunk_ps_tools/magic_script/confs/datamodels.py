
##################################################
# PROCESS DATAMODELS.CONF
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



@trace_wrapper()
def process_datamodels_conf(d_conf: SplunkConfParser,
                            l_conf: SplunkConfParser,
                            fix: bool = False,
                            flavor: str = 'custom',
                            category: str = None,
                            sort: bool = False):

    """Cleans and parses macros.conf within a single app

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
    # for items that might use REST
    post_install_conf = SplunkConfParser()

    # informational elements
    index_ref = set()
    errors = set()
    warnings = set()
    info = set()

    # DMA
    accelerated = []

    # preserve the current state of everything since
    # we are going to delete things from default
    m_conf = d_conf + l_conf

    for confObj in [d_conf, m_conf]:
        debug("d_conf: %s", confObj is d_conf)

        if fix:
            confObj, _errors, _warnings = common_filters(confObj,
                                                       disallowed_stanzas,
                                                       disallowed_options,
                                                       allowed_stanzas,
                                                       allowed_options)
            errors = errors.union(_errors)
            warnings = warnings.union(_warnings)

            # collect all the default stuff and place it into a separate parser
            # that can be used to apppy the settings globally, but independently,
            # to each affected stanza.
            # true globals must be applied after all apps are processed since they
            # are not limited by scope.
            for section in [s for s in confObj.sections() if re_default_stanzas.search(s)]:
                warnings = warnings.union({f"Prohibited Stanza: '{section}' found"})
                debug("found global stanza %s", section)
                if not confObj.items(section):
                    debug("stanza %s is empty -- deleting", section)
                    warnings = warnings.union({f"Empty Default Stanza: '{section}' removed"})
                    confObj.remove_section(section)
                    continue

                if not global_conf.has_section('global_defaults'):
                    global_conf.add_section('global_defaults')
                for option, value in confObj.items(section):
                    global_conf.set('global_defaults', option, value)
                    warnings = warnings.union({f"Option Found in Prohibited Stanza: '{option}' removed from '{section}'"})
                warnings = warnings.union({f"Prohibited Stanza: '{section}' captured in global defaults"})
                confObj.remove_section(section)


            # TODO If this is a merged app via shc deployer that is not going to be overwritten
            # by this fix (usually splunkbase apps), we need to do something different, but I'm
            # not sure what.
            if confObj is d_conf:
                debug('working on d_conf')
                # remove acceleration from default
                for section, option in [(s, 'acceleration') for s in confObj.sections() if confObj.has_option(s, 'acceleration')]:
                    debug("removing %s, %s", section, option)
                    if truth(confObj.get(section, option)) and flavor == 'custom' or category == 'archived_spunkbase':
                        warnings = warnings.union({(f"Prohibited Option: '{option}' removed from default '{section}'")})
                    confObj.remove_option(section, option)

            else:

                debug("working on m_conf")
                # remove redundant acceleration = false
                for section, option in [(s, 'acceleration') for s in confObj.sections() if confObj.has_option(s, 'acceleration')]:
                    if not truth(confObj.get(section, 'acceleration')) and flavor == 'custom' or category == 'archived_spunkbase':
                        debug("removing %s, %s", section, option)
                        confObj.remove_option(section, option)

                    else:
                        # create a filter to remove the enabled searches with subtraction later
                        if not post_install_conf.has_section(section):
                            post_install_conf.add_section(section)
                        post_install_conf.set(section, 'acceleration', confObj.get(section, 'acceleration'))

            ##################################################
            # CHECK THE CRON SCHEDULE
            ##################################################
            for section in [ s for s in confObj.sections()]:

                cronstr = confObj.get(section, 'acceleration.cron_schedule', fallback='*/5 * * * *')
                debug("%s has cron %s", section, cronstr)
                if cronstr:
                    cron = Cron(cronStr=cronstr)
                else:
                    debug("cron is empty")
                    confObj.remove_option(section, 'acceleration.cron_schedule')
                    continue
                if confObj is d_conf:
                    debug("new cron is %s", cron.__str__())
                    confObj.set(section, 'acceleration.cron_schedule', cron.__str__())
                else:
                    _cron, _skew = cron.optimize_min
                    debug("cron: %s, skew: %s", _cron, _skew)
                    if confObj.has_option(section, 'acceleration.max_time'):
                        max_t = int(confObj.get(section, 'acceleration.max_time'))
                    else:
                        max_t = 3600
                    if confObj.has_option(section, 'acceleration.max_concurrent'):
                        max_c = int(confObj.get(section, 'acceleration.max_concurrent'))
                    else:
                        max_c = 3

                    max_c = min([4, max_c])

                    if cron.m_div:
                        _optimized_t = 55 * (max_c) * int(cron.m_div.strip('/'))
                    else:
                        _optimized_t = max_t

                    if not post_install_conf.has_section(section):
                        post_install_conf.add_section(section)

                    confObj.set(section, 'acceleration.cron_schedule', _cron)
                    confObj.set(section, 'acceleration.max_time', str(_optimized_t))
                    confObj.set(section, 'acceleration.max_concurrent', str(max_c))

                    post_install_conf.set(section, 'acceleration.cron_schedule', _cron)
                    post_install_conf.set(section, 'acceleration.max_time', str(_optimized_t))
                    post_install_conf.set(section, 'acceleration.max_concurrent', str(max_c))

                    if _skew:
                        post_install_conf.set(section, 'acceleration.allow_skew',  _skew)
                        confObj.set(section, 'acceleration.allow_skew',  _skew)

        else:
            # DO DIFFERENT STUFF
            pass

        if confObj is not d_conf:
            l_conf = confObj - d_conf

    if sort:
        d_conf = d_conf.sorted()
        l_conf = l_conf.sorted()

    m_conf = d_conf + l_conf

    # get all the enabled accelerated datamodels and remove them for vetting
    for section in [ s for s in m_conf.sections() if m_conf.has_option(s, 'acceleration') and truth(m_conf.get(s, 'acceleration'))]:
        m_conf.remove_option(section, 'acceleration')
        # accelerated.append(section)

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

    if accelerated:
        result.update({'accelerated': sorted(accelerated)})
    if index_ref:
        result.update({'indexes_referenced': sorted(index_ref)})
    if errors:
        result.update({'errors': sorted(errors)})
    if warnings:
        result.update({'warnings': sorted(warnings)})
    if info:
        result.update({'info': sorted(info)})

    return d_conf, l_conf, result