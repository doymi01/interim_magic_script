##################################################
# PROCESS SEARCHTEMPLATE
##################################################
DEBUG = False
TRACE = False
# import xml.etree.ElementTree as ET
from lxml import etree as ET

from ...common.wrappers import trace_wrapper



@trace_wrapper()
def process_searchTemplate(root):
  """Processes the search template element and returns the number of entries found in the xml . xml tag .

  :param root: [description]
  :type root: [type]
  :return: [description]
  :rtype: [type]
  """
  warnings = set()
  errors = set()
  info = set()

  for element in root.findall(".//searchTemplate/.."):
    e_path = ET.ElementTree(root).getpath(element)
    _search = element.find('searchTemplate')
    warnings = warnings.union({f"Deprecated XML Tag: '{_search.tag}' corrected in '{e_path}'"})
    _earliest = element.find('earliestTime')
    _latest = element.find('latestTime')
    search = ET.Element('search', attrib={'id': 'base_search'})
    query = ET.SubElement(search, 'query')
    query.text = _search.text
    if _earliest is not None:
      earliest = ET.SubElement(search, 'earliest')
      earliest.text = _earliest.text
#       element.insert(list(element).index(_search), ET.Comment(ET.tostring(_earliest, method='c14n', with_tail=False, with_comments=False).strip()))
      element.remove(_earliest)

    if _latest is not None:
      latest = ET.SubElement(search, 'latest')
      latest.text = _latest.text
#       element.insert(list(element).index(_search), ET.Comment(ET.tostring(_latest, method='c14n', with_tail=False, with_comments=False).strip()))
      element.remove(_latest)

#     element.insert(list(element).index(_search), ET.Comment(ET.tostring(_search, method='c14n', with_tail=False, with_comments=False).strip()))
    element.insert(list(element).index(_search), search)
    element.remove(_search)
  return warnings, errors, info