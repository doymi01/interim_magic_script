##################################################
# PROCESS OTHER OPTIONS
##################################################
DEBUG = False
TRACE = False
# import xml.etree.ElementTree as ET
from lxml import etree as ET

from ...common.wrappers import trace_wrapper



@trace_wrapper()
def comment_options(root):
    """Count the number of comments in the given XML element .

    :param root: [description]
    :type root: [type]
    :return: [description]
    :rtype: [type]
    """
    warnings = set()
    errors = set()
    info = set()
    for element in root.findall('.//option/..'):
      e_path = ET.ElementTree(root).getpath(element)
      for name in [
        'linkView',
        'linkFields',
        'linkSearch',
        'classField',
        'additionalClass',
        'displayRowNumbers',
        'previewResults']:
        for _option in element.findall("option[@name='{}']".format(name)):
          element.remove(_option)
          warnings = warnings.union({f"Prohibited XML Option: '{ET.tostring(_option).decode('utf-8')}' removed from '{e_path}'"})

    return warnings, errors, info