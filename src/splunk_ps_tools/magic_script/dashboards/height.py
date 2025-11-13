##################################################
# PROCESS HEIGHT
##################################################
DEBUG = False
TRACE = False
# import xml.etree.ElementTree as ET
from lxml import etree as ET

from ...common.wrappers import trace_wrapper



@trace_wrapper()
def process_height(root):
    """Processes the height element in the root element and removes it from the root element .

    :param root: [description]
    :type root: [type]
    :return: [description]
    :rtype: [type]
    """
    warnings = set()
    errors = set()
    info = set()
    for element in root.findall(".//option[@name='height']/.."):
      e_path = ET.ElementTree(root).getpath(element)
      _option = element.find("option[@name='height']")
      if str(_option.text).endswith("px"):
        warnings = warnings.union({f"Deprecated XML Value: '{ET.tostring(_option).decode('utf-8')}' corrected in '{e_path}'"})
        option = ET.Element('option', attrib={'name': 'height'})
        option.text = str(_option.text).rstrip("px")
        element.insert(list(element).index(_option), option)
        element.remove(_option)

    return warnings, errors, info