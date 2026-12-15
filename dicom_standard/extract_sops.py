from typing import List
import sys

from dicom_standard import parse_lib as pl
from dicom_standard.table_utils import TableDictType, get_table_rows_from_ids

COLUMN_TITLES = ['name', 'id', 'ciod']
TABLE_IDS = ['table_B.5-1', 'table_I.4-1', 'table_GG.3-1']


def generate_ciod_id(name: str) -> str:
    return name.split('IOD')[0].strip()


def sop_table_to_json(table: List[TableDictType]) -> List[TableDictType]:
    sops = []
    for sop in table:
        sop['ciod'] = generate_ciod_id(sop['ciod'])
        sops.append(sop)
    return sops


if __name__ == '__main__':
    standard = pl.parse_html_file(sys.argv[1])
    table = get_table_rows_from_ids(standard, TABLE_IDS, COLUMN_TITLES)
    parsed_table_data = sop_table_to_json(table)
    pl.write_pretty_json(parsed_table_data)
