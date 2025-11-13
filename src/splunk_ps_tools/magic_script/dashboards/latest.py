##################################################
# PROCESS LATEST
##################################################
from lxml import etree as ET

from ...common.wrappers import trace_wrapper


@trace_wrapper()
def fix_latest(root):
    """Fix the latest time element in the XML tree .

    :param root: [description]
    :type root: [type]
    :return: [description]
    :rtype: [type]
    """
    warnings = set()
    errors = set()
    info = set()
    for element in root.findall('.//latestTime/..'):
      e_path = ET.ElementTree(root).getpath(element)
      _latest = element.find('latestTime')
      warnings = warnings.union({f"Deprecated XML Tag: '{_latest.tag}' corrected in '{e_path}'"})
      if _latest is not None:
        latest = ET.SubElement(element, 'latest')
        latest.text = _latest.text
        # info = info.union({f"Corrected Tag: '{ET.tostring(_latest).decode('utf-8')}' to '{ET.tostring(latest).decode('utf-8')}'"})
      element.remove(_latest)

    return warnings, errors, info