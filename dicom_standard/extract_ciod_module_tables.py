'''
Load the IOD module tables from DICOM Standard PS3.3.
Composite IODs are defined in Annex A (and the Basic Directory IOD in Annex F),
normalized IODs in Annex B.
Output the tables in JSON format, one entry per IOD.
'''
from functools import partial
from typing import List, Tuple
import sys
import re

from bs4 import Tag

from dicom_standard import parse_lib as pl
from dicom_standard import parse_relations as pr
from dicom_standard.macro_utils import MetadataTableType
from dicom_standard.table_utils import (
    StringifiedTableListType,
    TableDictType,
    get_chapter_tables,
    tables_to_json,
    get_short_standard_link,
    get_table_description,
    table_to_dict,
)

TABLE_SUFFIX = re.compile(".*IOD Modules$")
RETIRED_SUFFIX = re.compile(r".*\(Retired\)$")
COLUMN_TITLES_WITH_IE = ['informationEntity', 'module', 'referenceFragment', 'usage']
# Normalized IOD tables have no "Information Entity" or "Usage" column
COLUMN_TITLES_NORMALIZED = ['module', 'referenceFragment', 'description']
COMPOSITE = 'Composite'
NORMALIZED = 'Normalized'
CHAPTERS = [
    ('chapter_A', COMPOSITE, COLUMN_TITLES_WITH_IE),
    # The Basic Directory IOD is listed with the composite IODs
    ('chapter_F', COMPOSITE, COLUMN_TITLES_WITH_IE),
    ('chapter_B', NORMALIZED, COLUMN_TITLES_NORMALIZED),
]


def is_valid_ciod_table(table_div: Tag) -> bool:
    return bool(TABLE_SUFFIX.match(pr.table_name(table_div))) and not is_in_retired_section(table_div)


def is_in_retired_section(table_div: Tag) -> bool:
    for section in table_div.find_parents('div', class_='section'):
        title = section.find(['h1', 'h2', 'h3', 'h4', 'h5', 'h6'], class_='title')
        if title is not None and RETIRED_SUFFIX.match(title.get_text().strip()):
            return True
    return False


def ciod_table_to_dict(table: StringifiedTableListType, column_titles: List[str] = COLUMN_TITLES_WITH_IE) -> List[TableDictType]:
    return table_to_dict(table, column_titles)


def get_table_with_metadata(table_with_tdiv: Tuple[List[TableDictType], Tag], iod_type: str = COMPOSITE) -> MetadataTableType:
    table, tdiv = table_with_tdiv
    clean_name = pl.clean_table_name(pr.table_name(tdiv))
    table_description = get_table_description(tdiv)
    return {
        'name': clean_name,
        'modules': table,
        'id': pl.create_slug(clean_name),
        'description': str(table_description),
        'linkToStandard': get_short_standard_link(tdiv),
        'iodType': iod_type,
    }


if __name__ == "__main__":
    standard = pl.parse_html_file(sys.argv[1])
    parsed_table_data = []
    for chapter_id, iod_type, column_titles in CHAPTERS:
        tables, tdivs = get_chapter_tables(standard, chapter_id, is_valid_ciod_table)
        parsed_table_data += tables_to_json(tables, tdivs,
                                            partial(ciod_table_to_dict, column_titles=column_titles),
                                            partial(get_table_with_metadata, iod_type=iod_type))
    pl.write_pretty_json(parsed_table_data)
