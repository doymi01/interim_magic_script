from .. import *
from ....adapters import SplunkConfParser
from ...magic_script.classes.splunk_app import SplunkApp
from ...magic_script.utils import nullif, bump_app_version
from ...common.wrappers import trace_wrapper


@trace_wrapper()
def process_app_conf(obj: SplunkApp, bump_version=False):

    warnings = set()
    errors = set()
    info = set()

    d_conf = obj.confs.get('app.conf', {}).get('default', SplunkConfParser())
    # d_conf = (d_conf + t_conf) + d_conf

    for confObj in [d_conf, None]:

        if confObj is None:
            # create an updated merged copy
            confObj = d_conf + obj.confs.get('app.conf', {}).get('local', SplunkConfParser())

        for section in ['install', 'launcher', 'ui', 'package']:
            if not confObj.has_section(section):
                confObj.add_section(section)

        item_list = [
            ('ui', 'label', f"{obj.app_name.replace('_', ' ').upper()}"),
            ('launcher', 'author', 'Splunk Professional Services'),
            ('launcher', 'description', 'App prepared by The Magic Script for Splunk Cloud migration')
        ]

        for section, option, default in item_list:
            if confObj.has_option(section, option):
                value = nullif(confObj.get(section, option), '')
                if confObj is d_conf:
                    if value:
                        confObj.set(section, option, value)
                    else:
                        confObj.set(section, option, default)
                else:
                    if value:
                        d_conf.set(section, option, value)
                    else:
                        confObj.remove_option(section, option)

            elif confObj is d_conf:
                confObj.set(section, option, default)

        # enforce length limits on the label: 5 <= len(label) <= 80
        # ridiculous
        if len(label := confObj.get('ui', 'label')) < 5:
            confObj.set('ui', 'label', f"{label} APP")

        for option in ['install_source_checksum', 'install_source_local_checksum', 'state']:
            if confObj.has_option('install', option):
                confObj.remove_option('install', option)

        if confObj.has_section('shclustering'):
            warnings = warnings.union({f"shclustering stanza removed from app.conf"})
            confObj.remove_section('shclustering')

        if confObj is not d_conf:
            if obj.classic and not obj.user:
                warnings = warnings.union({f"adding shclustering for classic target"})
                if obj.flavor == 'custom':
                    push = 'full'
                else:
                    push = 'local_only'

                if not confObj.has_section('shclustering'):
                    confObj.add_section('shclustering')
                confObj['shclustering'].update({'deployer_push_mode': push, 'deployer_lookups_push_mode': 'always_preserve'})

            if confObj.has_option('launcher', 'version'):
                app_version = nullif(confObj.get('launcher', 'version'), '')
                if app_version:
                    _len = len(app_version.split("."))

                    if _len == 1:
                        app_version = app_version + ".0.0"
                    elif _len == 2:
                        app_version = app_version + ".0"
                    else:
                        app_version = ".".join(app_version.split(".")[0:3])

                    if app_version == "10.23.67":
                        app_version = "1.0.0"
                else:
                    app_version = "1.0.0"
            else:
                app_version = '1.0.0'

            if obj.write_default and bump_version:
                try:
                    app_version = bump_app_version(app_version)
                except ValueError:
                    errors = errors.union({f"Non-Integer Version: {app_version} cannot be autoincremented"})

            d_conf.set('launcher', 'version', app_version)
            # d_conf.set('id', 'version', app_version)
            if confObj.has_option('launcher', 'version'):
                confObj.remove_option('launcher', 'version')
            if confObj.has_option('id', 'version'):
                confObj.remove_option('id', 'version')
            if confObj.has_option('package', 'id'):
                confObj.remove_option('package', 'id')

        # confObj.set('package', 'id', obj.app_name)
        confObj.set('package', 'check_for_updates', '0')
        # confObj.set('id', 'name', obj.app_name)

        if confObj is not d_conf:
            l_conf = confObj - d_conf

    if True: # args.sorted
        d_conf = d_conf.sorted()
        l_conf = l_conf.sorted()

    obj.result.update({'version': app_version,
                        'label': d_conf.get('ui', 'label'),
                        'author': d_conf.get('launcher', 'author'),
                        'description': d_conf.get('launcher', 'description')
                        })

    assert type(d_conf) is SplunkConfParser
    assert type(l_conf) is SplunkConfParser
    m_conf = d_conf + l_conf

    obj.result['confs']['app.conf'] = {
        'status': (lambda x: 'empty' if x else 'processed')(m_conf.is_empty),
        'content': m_conf.as_dict(),
        'merged_content_str': m_conf.__str__(),
        'default_content_str': d_conf.__str__(),
        'local_content_str': l_conf.__str__(),
        'warnings': sorted(warnings),
        'errors': sorted(errors)}

    return d_conf, l_conf, errors, warnings