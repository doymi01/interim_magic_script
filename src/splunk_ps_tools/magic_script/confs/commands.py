##################################################
# PROCESS COMMANDS.CONF
##################################################
# TODO -- check all files for python3 -- transforms, commands, scripts, alert_actions
# probably better to do it in SplunkApp where we can access the app paths and such
import logging
import re
from urllib.parse import quote
import ast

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

@trace_wrapper()
def process_commands_conf(d_conf: SplunkConfParser,
                            l_conf: SplunkConfParser,
                            fix: bool = False,
                            flavor: str = 'custom',
                            category: str = None,
                            sort: bool = False):

    """Cleans and parses commands.conf within a single app
    and attempts to correct the python.version attribute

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
    info = set()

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

            for section in [ s for s in confObj.sections() if confObj.get(s, 'python.version') != 'python3' ]:
                # TODO parse the file with ast and update python.version if it does not throw a syntax error
                # file = os.path.join(the_bin_path, confObj.get(section, 'filename')
                # try:
                #     ast.parse(open(file, 'rb').read())
                # except SyntaxError:
                #     errors = errors.union(f"Invalid Python: '{file}' is not a python3 file")

                errors = errors.union(f"Missing Python Version: '{section}'")

        else:
            # DO SOMETHING ELSE
            pass

        if confObj is not d_conf:
            l_conf = confObj - d_conf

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