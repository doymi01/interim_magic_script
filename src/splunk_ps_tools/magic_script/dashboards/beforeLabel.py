##################################################
# PROCESS BEFORELABEL
##################################################
from lxml import etree as ET

from ...common.wrappers import trace_wrapper


@trace_wrapper()
def process_beforeLabel(root):
    """Process the options in the beforeLabel element and insert them into the xml tag .

    :param root: [description]
    :type root: [type]
    :return: [description]
    :rtype: [type]
    """
    warnings = set()
    errors = set()
    info = set()

    for element in root.findall(".//option[@name='beforeLabel']/.."):
        e_path = ET.ElementTree(root).getpath(element)
        _option = element.find("option[@name='beforeLabel']")
        option = ET.Element('option', attrib={'name': 'unit'})
        position = ET.Element('option', attrib={'name': 'unitPosition'})
        position.text = 'before'
        element.insert(list(element).index(_option), position)
        element.insert(list(element).index(_option), option)
        warnings = warnings.union({f"Deprecated XML Option: '{ET.tostring(_option).decode('utf-8')}' corrected in '{e_path}'"})
        element.remove(_option)

    return warnings, errors, info