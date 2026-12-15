'''
Takes the extracted CIOD information, and optionally the extracted PS3.4
information models, and processes it to produce a dictionary of all CIODs
in the DICOM Standard.
'''
import sys

from dicom_standard import parse_lib as pl
from dicom_standard.extract_information_models import INFORMATION_MODEL, PART as INFORMATION_MODEL_PART


def ciods_from_extracted_list(ciod_module_list):
    ciods = []
    for ciod in ciod_module_list:
        # Information model descriptions come from PS3.4, so their relative links point into PS3.4
        part = INFORMATION_MODEL_PART if ciod.get('iodType') == INFORMATION_MODEL else pl.DEFAULT_PART
        ciod['description'] = pl.clean_html(ciod['description'], part)
        ciod.pop('modules', None)
        ciod.pop('tables', None)
        ciods.append(ciod)
    return ciods


if __name__ == '__main__':
    ciod_module_list = [ciod for filepath in sys.argv[1:] for ciod in pl.read_json_data(filepath)]
    ciods = ciods_from_extracted_list(ciod_module_list)
    pl.write_pretty_json(ciods)
