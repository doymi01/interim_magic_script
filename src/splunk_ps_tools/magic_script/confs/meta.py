import logging
import re
from urllib.parse import quote

from ....adapters import SplunkConfParser
from ...magic_script.classes.cron import Cron
from ...magic_script.classes.splunk_app import SplunkApp
from ...magic_script.confs.common import *
from ...magic_script.exceptions import (EmptyCronError,
                                                   InvalidCronError,
                                                   InvalidIndexError)
from ...magic_script.utils import truth
from ...magic_script.constraints import (conflict_index_names,
                                                          re_default_stanzas,
                                                          re_garbage_meta_stanzas,
                                                          weird_indexes)
from ...magic_script.utils import nullif
from ...common.wrappers import trace_wrapper

logger = logging.getLogger(__name__)
debug = logger.debug

@trace_wrapper()
def process_metadata(obj: SplunkApp):

    d_conf = obj.metas.get('default.meta', {}).get('default', SplunkConfParser())
    l_conf = obj.metas.get('local.meta', {}).get('local', SplunkConfParser())

    # if bool(obj.flavor == 'custom' or obj.category == 'archived_splunkbase'):
    for confObj in [d_conf, l_conf]:

        if obj.args.fix:
            # fix url quoted stanza names to match their stripped
            # counterparts in the actual conf files.
            # custom apps both default.meta and local.meta
            # all other apps local.meta only
            if bool(obj.flavor == 'custom' or obj.category == 'archived_splunkbase' or confObj is l_conf):
                _tmpConfObj = SplunkConfParser()
                for section in [ s for s in confObj.sections() if s not in SplunkConfParser.AS_IS_SECTIONS]:
                    debug("Validating %s", section)
                    _tmpConfObj.read_dict({SplunkApp.url_trim(section): dict(confObj.items(section))})
                # confObj.clear()
                # confObj.read_dict(_tmpConfObj)
                confObj = _tmpConfObj

    m_conf = d_conf + l_conf

    for confObj in [d_conf, m_conf]:

        if obj.args.fix:
            # fix up all the default values for custom apps only
            # don't make any changes for other apps where default
            # cannot be adjusted. Also, validate user metas for the
            # same apps
            # if bool(obj.flavor == 'custom' or obj.category == 'archived_splunkbase'):
            if obj.write_default:
                item_list = [
                    (SplunkConfParser.NONAME, 'access', 'read : [ * ], write : [ admin, sc_admin ]'),
                    (SplunkConfParser.NONAME, 'export', 'none'),
                    ('app', 'access', 'read : [ * ], write : [ admin, sc_admin ]'),
                    ('app', 'export', 'system'),
                    ('app', 'owner', 'admin')
                ]

                for section, option, default in item_list:
                    debug("Checking %s, %s, %s", section, option, default)
                    if confObj.has_option(section, option):
                        value = nullif(confObj.get(section, option), '')
                        debug("Found existing %s, %s, %s", section, option, value)
                        if not value:
                            debug("value is None")
                            confObj.set(section, option, default)
                            debug("Setting value to %s", default)
                    else:
                        debug("%s, %s does not exist", section, option)
                        if not confObj.has_section(section):
                            debug("%s does not exist -- adding")
                            confObj.add_section(section)
                        debug("Setting %s, %s, %s", section, option, default)
                        confObj.set(section, option, default)

            # move all transient options to local (custom apps only)
            # if bool(obj.flavor == 'custom' or obj.category == 'archived_splunkbase' and confObj is d_conf):
                if confObj is d_conf:
                    for section in [ s for s in confObj.sections() if s not in [SplunkConfParser.NONAME, 'app']]:
                        for option in ['owner']:
                            if confObj.has_option(section, option):
                                confObj.remove_option(section, option)

            # remove all the garbage
            for section in [ s for s in confObj.sections() if re_garbage_meta_stanzas.search(s)]:
                confObj.remove_section(section)

            # remove all access and export and owner from user private metadata
            if obj.user and confObj is not d_conf:
                item_list = [
                    'access',
                    'export',
                    'owner'
                ]
                for item in item_list:
                    for section in [s for s in confObj.sections() if confObj.has_option(s, item)]:
                        confObj.remove_option(section, item)
        else:
            # DO SOMETHING ELSE
            pass

        if confObj is not d_conf:
            l_conf = confObj - d_conf

    if obj.write_default:
        d_conf, l_conf = obj.fix_rbac(d_conf, l_conf)

    if obj.args.sort: # args.sorted
        d_conf = d_conf.sorted()
        l_conf = l_conf.sorted()

    m_conf = d_conf + l_conf

    if obj.user:
        d_conf.clear()
        result = {'status': (lambda x: 'empty' if x else f'processed by {__name__}')(l_conf.is_empty)}
    else:
        result = {'status': (lambda x: 'empty' if x else f'processed by {__name__}')(m_conf.is_empty)}

    parsers = [
        (m_conf.sorted(), 'merged_content_str'),
        (d_conf, 'default_content_str'),
        (l_conf, 'local_content_str'),
    ]

    for confObj, key in parsers:
        if confObj:
            result.update({key: confObj.__str__()})

    # obj.result.update({'metas': {'default.meta': {'status': (lambda x: 'empty' if x else 'processed')(d_conf.is_empty), 'content': d_conf.dict(), 'content_str': d_conf.__str__()},
    #                     'local.meta': {'status': (lambda x: 'empty' if x else 'processed')(l_conf.is_empty), 'content': l_conf.dict(), 'content_str': l_conf.__str__()}
    #                     }})

    return d_conf, l_conf, result