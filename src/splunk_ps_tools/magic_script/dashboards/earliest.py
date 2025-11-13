##################################################
# PROCESS EARLIEST
##################################################
from lxml import etree as ET

from ...common.wrappers import trace_wrapper


@trace_wrapper()
def fix_earliest(root):
  """Add the earliest time to the root element .

  :param root: [description]
  :type root: [type]
  :return: [description]
  :rtype: [type]
  """
  warnings = set()
  errors = set()
  info = set()

  for element in root.findall('.//earliestTime/..'):
    e_path = ET.ElementTree(root).getpath(element)
    _earliest = element.find('earliestTime')
    warnings = warnings.union({f"Deprecated XML Tag: '{_earliest.tag}' corrected in '{e_path}'"})
    if _earliest is not None:
      earliest = ET.SubElement(element, 'earliest')
      earliest.text = _earliest.text
      # info = info.union({f"Corrected Tag: '{ET.tostring(_earliest).decode('utf-8')}' to '{ET.tostring(earliest).decode('utf-8')}'"})
    element.remove(_earliest)

  return warnings, errors, info