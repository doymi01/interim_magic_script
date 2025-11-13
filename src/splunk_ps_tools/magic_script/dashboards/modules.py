##################################################
# PROCESS MODULES
##################################################
DEBUG = False
TRACE = False
# import xml.etree.ElementTree as ET
from lxml import etree as ET

from ...common.wrappers import trace_wrapper



@trace_wrapper()
def comment_modules(root):
    """Comment out all the modules in the given XML element .

    :param root: [description]
    :type root: [type]
    :return: [description]
    :rtype: [type]
    """
    warnings = set()
    errors = set()
    info = set()

    for element in root.findall('.//module/..'):
        e_path = ET.ElementTree(root).getpath(element)
        for _module in element.findall("module"):
          errors = errors.union({f"Advanced XML Module: '{_module.tag}' removed"})
          element.remove(_module)

    return warnings, errors, info