##################################################
# PROCESS VERSION
##################################################
from lxml import etree as ET

from ...common.wrappers import trace_wrapper


@trace_wrapper()
def fix_version(element):
    """Fix the version of the element if it is not already in .

    :param element: [description]
    :type element: [type]
    :return: [description]
    :rtype: [type]
    """
    warnings = set()
    errors = set()
    info = set()

    if element.tag in ['dashboard', 'form']:
        _ver = element.get('version', "1.0")
        # try:
        #     major, minor = _ver.split(".")
        # except ValueError:
        #     major = _ver.split(".")[0]
        #     try:
        #         minor = _ver.split(".")[1]
        #     except IndexError:
        #         minor = 0
        # except AttributeError:
        #     major = "1"
        #     minor = "0"
        # # if major == "1" and int(minor) < 1:
        # if major == "1":
        if _ver not in ["2", "1.1"]:

            if _ver.startswith('2') and _ver != '2':
                element.set('version', '2')
                warnings = warnings.union({f"Version Corrected: '{element.tag}'"})

            elif _ver != '1.1':
                element.set('version', '1.1')
                warnings = warnings.union({f"Version Corrected: '{element.tag}'"})

    return warnings, errors, info