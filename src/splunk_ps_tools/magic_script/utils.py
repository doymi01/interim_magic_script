import logging
import os
import re
import shutil

import chardet

from ..common.wrappers import trace_wrapper
from ..magic_script.classes.conf_parser import SplunkConfParser
from ..magic_script.constraints import (DIR_MODE, FILE_MODE,
                                                      conflict_index_names,
                                                      re_apps_we_never_migrate,
                                                      re_default_apps,
                                                      re_es_apps,
                                                      re_exchange_apps,
                                                      re_federated_index,
                                                      re_itsi_apps,
                                                      re_preinstalled_apps,
                                                      re_spl_collect,
                                                      re_spl_dbx, re_spl_index,
                                                      re_spl_index_eq,
                                                      re_spl_index_in,
                                                      re_spl_inputlookup,
                                                      re_spl_ldap,
                                                      re_spl_loadjob,
                                                      re_spl_lookup,
                                                      re_spl_nslookup,
                                                      re_spl_outputlookup,
                                                      re_spl_rest,
                                                      re_spl_script,
                                                      re_spl_sendalert,
                                                      re_spl_sendmail,
                                                      re_spl_sep,
                                                      re_spl_tscollect,
                                                      re_spl_xs,
                                                      re_valid_index_name,
                                                      weird_indexes)
from ..splunkbase import Splunkbase

# from splunk_ps_tools.common.preamble import GLOBAL, Namespace
from . import exceptions

re_widcard_index = re.compile(r"[a-z0-9\*][a-z0-9\*_-]*", flags=re.IGNORECASE)

##################################################
# APP LIST
##################################################
@trace_wrapper()
def app_list(path):
    return [ x for x in sorted(list_dirs(path), key=lambda z: z.lower()) if not re_apps_we_never_migrate.search(x) ]

##################################################
# AUDIT CONF CHANGES
##################################################
@trace_wrapper()
def audit_conf_changes(orig_conf: SplunkConfParser, new_conf: SplunkConfParser, app_name: str, conf_file: str):

    _result = {'file': conf_file, 'added': [], 'removed': [], 'changed': []}
    m_conf = orig_conf + new_conf

    for section in m_conf.sections():
        if section != SplunkConfParser.NOSECTION or True:
            if not orig_conf.has_section(section):
                _result['added'].append({section: {k: v for k,v in m_conf.items(section)}})
                # _result.append("ADD_STANZA - {}:{}:{}".format(app_name, conf_file, section))
            elif not new_conf.has_section(section):
                _result['removed'].append({section: {k: v for k,v in m_conf.items(section)}})
                # _result.append("REMOVE_STANZA - {}:{}:{}".format(app_name, conf_file, section))

        for option, value in m_conf.items(section):
            if orig_conf.has_option(section, option):
                _orig_value = orig_conf.get(section, option)
            else:
                _orig_value = None

            if new_conf.has_option(section, option):
                _new_value = new_conf.get(section, option)
            else:
                _new_value = None

            if _new_value != _orig_value:
                if _new_value == "REMOVED":
                    change = "REMOVE_SETTING"
                elif _orig_value == "NOT_PRESENT":
                    change = "ADD_SETTING"
                else:
                    change = "CHANGE_SETTING"
                _result.append("{} - {}:{}:{}:{}:{} ==> {}".format(change, app_name, conf_file, section, option, _orig_value, _new_value))

    return _result

##################################################
# BUMP APP VERSION
##################################################
@trace_wrapper()
def bump_app_version(app_version: str) -> str:
    """Adds one to the patch version until it reaches 10
    then adds one to the minor version until it reaches 10
    then adds one to the major version
    """
    ma, mi, pa = map(int, app_version.split("."))
    pa += 1
    if pa > 9:
        pa = pa % 10
        mi += 1
    if mi > 9:
        mi = mi % 10
        ma += 1

    return ".".join(map(str, [ma, mi, pa]))

##################################################
# CATEGORIZE APP
##################################################
@trace_wrapper()
def categorize_app(app_name, sb_session=None):

    logger = logging.getLogger(app_name)
    trace = logging.getLogger(__name__)
    trace.setLevel(logging.NOTSET)

    _result = {}

    # determine how to process this app
    # check splunkbase first (not the most efficient, but issues with naming sometimes)
    if sb_session is None:
        logger.debug("Using new splunkbase session")
        sb_session = Splunkbase()
    else:
        logger.debug("reusing cached splunkbase session")

    # search for app on Splunkbase and get the details
    details = sb_session.search(app_name)
    if details:
        logger.debug("splunkbase")
        # update the result with the details
        _result['splunkbase'] = details
        if details['is_archived']:
            logger.debug("archived")
            # this app is really old or has been replaced.
            # as a coutesy we will try to prepare it as if
            # it were a private app and see where it goes.
            # flavor = "custom"
            # category = "archived_splunkbase"
            flavor = 'splunkbase'
            category = 'archived_splunkbase'
            # write_default = True
        else:
            _result['splunkbase'] = details
            flavor = "splunkbase"
            category = None
            # write_default = False

    elif re_preinstalled_apps.search(app_name):
        logger.debug("builtin")
        # apps that come pre-installed in cloud
        flavor = "builtin"
        # write_default = False
        if re_default_apps.search(app_name):
            logger.debug("default")
            # apps that are part of the Splunk product
            category = "default"
        elif re_es_apps.search(app_name):
            # apps that are part of Splunk Enterprise Security
            logger.debug("es")
            category = "es"
        elif re_itsi_apps.search(app_name):
            logger.debug("itsi")
            # apps that are part of ITSI
            category = "itsi"
        elif re_exchange_apps.search(app_name):
            logger.debug("exchange")
            # apps that are part of the Exchange suite
            category = "exchange"
        else:
            logger.warning("unknown builtin app")
            category = None
    else:
        # this is a customer private app
        logger.debug("custom")
        flavor = "custom"
        category = None
        # write_default = True

    return {'flavor': flavor, 'category': category, 'details': details}

##################################################
# COPY FILE
##################################################
@trace_wrapper()
def copy_file(src, dest, MODE=0o644, copy_empty=False):

    if os.path.islink(src):
        raise exceptions.SymbolicLinkError("{!r} is a symbolic link".format(src))
    elif os.path.isdir(src):
        raise IsADirectoryError
    elif not os.path.isfile(src):
        try:
            os.unlink(dest)
        except FileNotFoundError:
            return
    elif not copy_empty and os.path.getsize(src) == 0:
            # skip copying empty files
            try:
                os.unlink(dest)
            except FileNotFoundError:
                return
    else:
        os.makedirs(os.path.dirname(dest), mode=DIR_MODE, exist_ok=True)
        try:
            shutil.copyfile(src, dest)
        except shutil.SameFileError:
            pass
        # make sure the file has at least 600 permissions
        # then apply the mode as an AND mask. This will ensure
        # that all files with execute bits are preserved if the
        # MODE is 700, but not add the bit if it does not already
        # exist.
        os.chmod(dest, (os.stat(dest).st_mode | 0o600) & MODE)

##################################################
# CREATE SLIM MANIFEST
##################################################
def create_slim_manifest(app_name: str, app_label: str, app_version: str):
    from .resources.slim.manifest import t_slim_manifest

    manifest = dict(t_slim_manifest)
    manifest['info'].update({'title': app_label})
    manifest['info']['id'].update({'name': app_name, 'version': app_version})

    return manifest

##################################################
# CREATE DMA REST
# Enable DMA that was disabled for installation
##################################################
@trace_wrapper()
def create_dma_rest(result, outdir=os.path.expanduser('~')):
    # import time
    _result = []
    outdir = os.path.abspath(outdir)
    os.makedirs(outdir, exist_ok=True)
    dest_file = os.path.join(outdir, f"{result['rel_path'].replace(os.sep, '-')}-{result['version']}-dma.enable")
    with open(dest_file, 'w', encoding='utf-8') as f:
        f.write("#!/bin/bash\nTARGET=127.0.0.1:8089\necho -n Username: \nread STACK_USERNAME\necho -n Password: \nread -r -s STACK_PASSWORD\n")
        rows = 0
        for conf in result.get('confs', []):
            for dma in conf.get('dma', []):
                rows += 1
                _result.append(dma)
                f.write(dma + '\n')
    if rows == 0:
        os.unlink(dest_file)

    dest_file = os.path.join(outdir, f"{result['rel_path'].replace(os.sep, '-')}-{result['version']}-dma.optimize_sched")
    with open(dest_file, 'w', encoding='utf-8') as f:
        f.write("#!/bin/bash\nTARGET=127.0.0.1:8089\necho -n Username: \nread STACK_USERNAME\necho -n Password: \nread -r -s STACK_PASSWORD\n")
        rows = 0
        for conf in result.get('confs', []):
            for optimized in conf.get('optimized_dma', []):
                rows += 1
                f.write(optimized + '\n')
    if rows == 0:
        os.unlink(dest_file)

    return _result

##################################################
# CREATE SAVEDSEARCHES REST
# Enable Scheduled Searches that were disabled for installation
##################################################
@trace_wrapper()
def create_savedsearches_rest(result, outdir=os.path.expanduser('~')):
    _result = []
    outdir = os.path.abspath(outdir)
    os.makedirs(outdir, exist_ok=True)
    dest_file = os.path.join(outdir, f"{result['rel_path'].replace(os.sep, '-')}-{result['version']}-savedsearches.enable_sched")
    # if os.path.isfile(dest_file):
    #     os.rename(dest_file, dest_file + "." + str(int(time.time())))
    with open(dest_file, 'w', encoding='utf-8') as f:
        f.write("#!/bin/bash\nTARGET=127.0.0.1:8089\necho -n Username: \nread STACK_USERNAME\necho -n Password: \nread -r -s STACK_PASSWORD\n")
        rows = 0
        for conf in result.get('confs', []):
            for scheduled in conf.get('scheduled', []):
                rows += 1
                if result.get('user'):
                    scheduled = scheduled.replace('/nobody/', f"/{result['rel_path'].split(os.sep)[1]}/")
                _result.append(scheduled)
                f.write(scheduled + '\n')
    if rows == 0:
        os.unlink(dest_file)

    return _result

##################################################
# DISCOVER APPS
##################################################
@trace_wrapper()
def discover_apps(src, include):
    """Walk a diag to find all the apps and users
    and classify them as builtin, splunkbase, or custom

    Args:
        args (Namespace): program arguments

    Returns:
        list[(tuple)]: discovered and classified apps and users
    """
    _root = src
    _etc = os.path.join(_root, 'etc')
    _system = os.path.join(_etc, 'system')
    _apps = os.path.join(_etc, 'apps')
    _peer_apps = os.path.join(_etc, 'peer-apps')
    _manager_apps = os.path.join(_etc, 'manager-apps')
    _slave_apps = os.path.join(_etc, 'slave-apps')
    _master_apps = os.path.join(_etc, 'master-apps')
    _shcluster_apps = os.path.join(_etc, 'shcluster', 'apps')
    _users = os.path.join(_etc, 'users')

    sb_session = Splunkbase()

    _result = []

    if os.path.isdir(_apps) and 'apps' in include:
        _result.extend([ (x, ['apps'], categorize_app(x, sb_session)) for x in app_list(_apps) ])

    if os.path.isdir(_peer_apps) and 'peer-apps' in include:
        _result.extend([ (x, ['peer-apps'], categorize_app(x, sb_session)) for x in app_list(_peer_apps) ])

    if os.path.isdir(_manager_apps) and 'manager-apps' in include:
        _result.extend([ (x, ['manager-apps'], categorize_app(x, sb_session)) for x in app_list(_manager_apps) ])

    if os.path.isdir(_slave_apps) and 'peer-apps' in include:
        _result.extend([ (x, ['slave-apps'], categorize_app(x, sb_session)) for x in app_list(_slave_apps) ])

    if os.path.isdir(_master_apps) and 'manager-apps' in include:
        _result.extend([ (x, ['master-apps'], categorize_app(x, sb_session)) for x in app_list(_master_apps) ])

    if os.path.isdir(_shcluster_apps) and 'shcluster-apps' in include:
        _result.extend([ (x, ['shcluster', 'apps'], categorize_app(x, sb_session)) for x in app_list(_shcluster_apps) ])

    if os.path.isdir(_system) and 'system' in include:
        _result.extend([ ('system', [''], {'flavor': 'builtin', 'category': 'default'}) ])

    if os.path.isdir(_users) and 'users' in include:
        for user in [ x for x in list_dirs(_users) if x != 'admin' ]:
            _user_etc = os.path.join(_users, user)
            _result.extend([ (x, ['users', user], categorize_app(x, sb_session)) for x in app_list(_user_etc) ])

    return _result, _etc

##################################################
# FIX CONF FILE
##################################################
@trace_wrapper()
def fix_conf_file(filename, encoding='utf-8-sig'):

    with open(filename, 'rb') as f:
        raw_data = f.read()

    result = chardet.detect(raw_data)
    encoding = result['encoding']
    confidence = result['confidence']

    data = raw_data.decode(encoding)

    # added to remove BOM
    data = re.sub(r"^\xfe\xff|^\xff\xfe|^\xef\xbb\xbf", "", data)

    # fix windows CRLF
    data = fix_newlines(data)

    # added to remove trailing whitespace
    data = re.sub(r"[ \r\t\f]+$", "", data, flags=re.MULTILINE)
    # data = re.sub(r"[\s]*$", "", data)

    # ironically we are going to add the space after an equal sign even at the end of the line
    # it's a configparser thing to avoid showing diffs when using 'space_around_delimters'
    # data = re.sub(r'=$', r'= ', data, flags=re.MULTILINE)

    # remove leading and trailing newlines
    # but ensure file ends with a single newline
    data = data.strip() + "\n"

    return data

##################################################
# FIX NEWLINES
##################################################
@trace_wrapper()
def fix_newlines(data):
    # replace Windows CRLF with LF
    return data.replace('\r\n', '\n')

##################################################
# INSPECT SEARCCH
##################################################
def inspect_search(search_string: str, section: str):
    warnings = set()
    errors = set()
    info = set()
    keys = set()
    index_ref = set()


    if search_string is None:
        info = info.union({f"Empty Search String: '{search_string}' in '{section}'"})
        return warnings, errors, info, index_ref, keys

    search_string = search_string.strip()

    # add implied search to the beginning
    if not re.match(r'^\s*search\b', search_string, flags=re.IGNORECASE):
        search_string = 'search ' + search_string

    try:
        # spl_list = [ x.replace(r"\\n", ' ').strip() for x in re_spl_sep.split(search_string) if x ]
        spl_list = [x.strip() for x in  re_spl_sep.split(search_string) if x]
    except Exception as e:
        errors = errors.union({f"Bad Search String: '{search_string}' in '{section}' exception={repr(e)}"})
        return warnings, errors, info, index_ref, keys

    for spl in spl_list:
        _indexes = set(map(str.lower, [ x[1] for x in re_spl_index_eq.findall(spl) ]))
        for _index in _indexes:
            if not re_valid_index_name.match(_index) and _index not in weird_indexes:
                if _index == "*":
                    warnings = warnings.union({f"Search Performance: '{section}' references `index = *'"})
                elif re_widcard_index.match(_index):
                    # in search using wildcards is OK
                    info = info.union({f"Search Performance: '{section}' uses wildcard index '{_index}'"})
                elif re_federated_index.match(_index):
                    errors = errors.union({f"Manual Remediation Required: '{section}' references FEDERATED index '{_index}"})
                else:
                    errors = errors.union({f"Manual Remediation Required: '{section}' references INVALID index '{_index}'"})
            
        _conflicts = _indexes.intersection(set(conflict_index_names))
        if _conflicts:
            errors = errors.union({(f"Manual Remediation Required: '{section}' references CONFLICT index names {sorted(_conflicts)}")})

        index_ref = index_ref.union(_indexes)

        checks = []
        checks.append(("loadjob", re_spl_loadjob.match(spl)))
        checks.append(("lookup", re_spl_lookup.match(spl)))
        checks.append(("outputlookup", re_spl_outputlookup.match(spl)))
        checks.append(("inputlookup", re_spl_inputlookup.match(spl)))
        checks.append(("db_connect", re_spl_dbx.match(spl)))
        checks.append(("collect", re_spl_collect.match(spl)))
        checks.append(("sendmail", re_spl_sendmail.match(spl)))
        checks.append(("script", re_spl_script.match(spl)))
        checks.append(("sendalert", re_spl_sendalert.match(spl)))
        checks.append(("tscollect", re_spl_tscollect.match(spl)))
        checks.append(("xtreme", re_spl_xs.match(spl)))
        checks.append(("ldap", re_spl_ldap.match(spl)))
        checks.append(("rest", re_spl_rest.match(spl)))
        checks.append(("nslookup", re_spl_nslookup.match(spl)))

        for key, match in [ (x,y) for x,y in checks if y is not None]:
            keys = keys.union(set([key]))
            if key in ["nslookup", "db_connect", "ldap", "script"]:
                errors = errors.union({(f"Manual Remediation Required: '{match.group(0)}' in '{section}'")})
            elif key in ["sendmail", "xtreme", "tscollect"]:
                errors = errors.union({(f"Deprecated Command: '{match.group(0)}' in '{section}'")})
            elif key in ["sendalert"]:
                warnings = warnings.union({(f"Risky Command: '{match.group(0)}' in '{section}'")})
            else:
                info = info.union({(f"'{section}' contains {match.group(0)}")})

        if len(set(keys).intersection({'db_connect', 'outputlookup'})) > 1:
            errors = errors.union({(f"Manual Remediation Required: '{section}' may create a lookup based on a database query")})

        if len(set(keys).intersection({'db_connect', 'collect'})) > 1:
            errors = errors.union({(f"Manual Remediation Required: '{section}' may create a summary based on a database query")})

        if len(set(keys).intersection({'ldap', 'outputlookup'})) > 1:
            errors = errors.union({(f"Manual Remediation Required: '{section}' may create a lookup based on an LDAP query")})

        if len(set(keys).intersection({'ldap', 'collect'})) > 1:
            errors = errors.union({(f"Manual Remediation Required: '{section}' may create a summary based on an LDAP query")})

    return warnings, errors, info, index_ref, keys

##################################################
# LIST DIRS
##################################################
@trace_wrapper()
def list_dirs(path):
    return [ x for x in os.listdir(path) if os.path.isdir(os.path.join(path, x)) ]

##################################################
# NOOP (do nothing)
##################################################
def noop(*args, **kwargs):
    return

##################################################
# NULLIF
##################################################
@trace_wrapper()
def nullif(object, string):
    if object == string:
        return None
    else:
        return object

##################################################
# REMOVE EMPTY STANZAS
##################################################
@trace_wrapper()
def remove_empty_stanzas(confObj):
    for section in confObj.sections():
        if section == SplunkConfParser.NOSECTION:
            continue
        if len(confObj.items(section)) == 0:
            del confObj[section]

##################################################
# TRUTH
##################################################
@trace_wrapper()
def truth(obj):
    """Tests for truth values according to Splunk conf rules

    REGEX: (?i)t(?:rue)?|1

    Args:
        obj (str|int): The value to be tested

    Returns:
        boolean
    """
    return bool(re.match(r"(?i)t(?:rue)?|1", str(obj)))

##################################################
# WRITE CONF
##################################################
@trace_wrapper()
def write_conf(conf, dest, raw=False, sorted=False):
    """Write a Config object to a file .

    :param conf: [description]
    :type conf: [type]
    :param dest: [description]
    :type dest: [type]
    :param raw: [description], defaults to False
    :type raw: bool, optional
    :param sorted: [description], defaults to False
    :type sorted: bool, optional
    """
    if len(conf.sections()) == 0 or conf.is_empty:
        try:
            os.unlink(dest)
        except FileNotFoundError:
            pass
    else:
        try:
            os.makedirs(os.path.dirname(dest), mode=DIR_MODE, exist_ok=True)
        except FileNotFoundError:
            pass
        while True:
            try:
                with open(dest, "w", newline='', encoding='utf-8') as f:
                    if raw:
                        f.write(conf.rawstring)
                    else:
                        conf.dump(f, sorted=sorted)
                break

            except PermissionError:
                os.chmod(dest, FILE_MODE)

        os.chmod(dest, FILE_MODE)


##################################################
# VALIDATE DIAG
##################################################
@trace_wrapper()
def validate_diag(path: str) -> dict:
    """
    Checks the supplied path to ensure it is a valid Splunk diag.

    :param path: supplied os path to check
    :type path: str
    :raises InvalidDiagError: the path is not a valid diag
    :return: {'host': <host>, 'date': <date>, 'time': <time>}
    :rtype: dict
    """
    from .constraints import re_diag_name

    _result = False
    basename = os.path.basename(path)
    try:
        _result = re_diag_name.match(basename).groupdict()

    except AttributeError:
        raise exceptions.InvalidDiagError(msg=f"'{basename}' is not an expected diag name. Expected: diag-hostname-YYYY-mm-dd_HH-MM-SS") from None

    if not os.path.isdir(path):
        raise exceptions.InvalidDiagError(msg=f"'{path}' is not a valid directory.")

    if not os.path.isdir(os.path.join(path, "etc")):
        raise exceptions.InvalidDiagError(msg=f"'{os.path.join(basename, 'etc')}' is expected to exist in the diag.")

    return _result