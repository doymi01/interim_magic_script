##################################################
# PROCESS AFTERLABEL
##################################################
# import xml.etree.ElementTree as ET
from lxml import etree as ET

from ...common.wrappers import trace_wrapper


@trace_wrapper()
def process_afterLabel(root):
  """Process the afterLabel element and remove the option tags .

  :param root: [description]
  :type root: [type]
  :return: [description]
  :rtype: [type]
  """
  warnings = set()
  errors = set()
  info = set()

  for element in root.findall(".//option[@name='afterLabel']/.."):
    e_path = ET.ElementTree(root).getpath(element)
    _option = element.find("option[@name='afterLabel']")
    option = ET.Element('option', attrib={'name': 'unit'})
    element.insert(list(element).index(_option), option)
    warnings = warnings.union({f"Deprecated XML Option: '{ET.tostring(_option)}' in '{element.tag}' corrected to '{ET.tostring(option)}"})
    element.remove(_option)

#   if warnings:
#     result.update({'warnings': sorted(warnings)})

  return warnings, errors, info