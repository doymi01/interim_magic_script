##################################################
# PROCESS SEARCHNAME
##################################################
DEBUG = False
TRACE = False
# import xml.etree.ElementTree as ET
from lxml import etree as ET

from ...common.wrappers import trace_wrapper



@trace_wrapper()
def process_searchName(root):
  """Processes the searchName element and returns number of entries in the XML element

  :param root: [description]
  :type root: [type]
  :return: [description]
  :rtype: [type]
  """
  warnings = set()
  errors = set()
  info = set()

  for element in root.findall('.//searchName/..'):
    e_path = ET.ElementTree(root).getpath(element)
    _search = element.find('searchName')
    if _search.text is not None:
      search = ET.Element('search', attrib={'ref': _search.text})
      warnings = warnings.union({f"Deprecated XML Tag: '{_search.tag}' corrected in '{e_path}'"})
      element.insert(list(element).index(_search), search)
      element.remove(_search)
    else:
      errors = errors.union({f"Manual Remediation Required: '{_search.tag}' NOT corrected in '{e_path}'"})

  return warnings, errors, info