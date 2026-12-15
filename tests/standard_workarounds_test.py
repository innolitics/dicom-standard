import re

import pytest
import requests

# from dicom_standard.extract_conf_profile_attributes import RETIREMENT_MISMATCH_ATTRIBUTES
from dicom_standard.extract_ciod_module_tables import is_in_retired_section, is_valid_ciod_table
from dicom_standard.extract_information_models import INFORMATION_MODELS
from dicom_standard.parse_lib import (
    NONSTANDARD_SECTION_IDS,
    SHORT_DICOM_URL_PREFIX,
    all_tdivs_in_chapter,
    clean_html,
    parse_html_file,
)
from dicom_standard.parse_relations import table_description, table_id, table_name
from dicom_standard.table_utils import get_table_rows_from_ids


@pytest.fixture(scope='module')
def part03():
    return parse_html_file('dicom_standard/standard/part03.html')


@pytest.fixture(scope='module')
def part04():
    return parse_html_file('dicom_standard/standard/part04.html')


# @pytest.fixture(scope='module')
# def part06():
#     return parse_html_file('dicom_standard/standard/part06.html')


# @pytest.fixture(scope='module')
# def part15():
#     return parse_html_file('dicom_standard/standard/part15.html')


def find_tdiv_from_id(standard, table_id):
    return standard.find('a', {'id': table_id})


def get_table_title_from_id(standard, table_id):
    tdiv = find_tdiv_from_id(standard, table_id)
    return tdiv.find_next('p').text.strip()

# Commented out tests have been fixed - see fixed workarounds in README

# def test_upper_case_S_in_table_a_39_19_1(part03):
#     table_title = get_table_title_from_id(part03, 'table_A.35.19-1')
#     assert table_title.endswith('S'), 'Table title no longer ends with upper case "S"'


# def test_extra_s_in_table_a_32_9_2(part03):
#     table_title = get_table_title_from_id(part03, 'table_A.32.9-2')
#     assert 'Groups' in table_title, 'Table title no longer contains extra "s" at end of "Group"'


# def test_missing_word_in_table_a_52_4_3_1(part03):
#     table_title = get_table_title_from_id(part03, 'table_A.52.4.3-1')
#     assert 'Image' not in table_title, 'Table title now contains full IOD name ("Ophthalmic Tomography Image")'


# def test_extra_word_in_table_c_8_125(part03):
#     table_title = get_table_title_from_id(part03, 'table_C.8-125')
#     assert 'Sequence' in table_title, 'Table title no longer contains extra "Sequence"'


# def test_extra_word_in_table_a_84_3_2_1(part03):
#     rows = get_table_rows_from_ids(part03, ['table_A.84.3.2-1'], col_titles=['macro_name'])
#     macro_name = 'Frame VOI LUT With LUT'
#     row = next(filter(lambda r: macro_name in r['macro_name'], rows))
#     assert 'Macro' in row['macro_name'], 'Row no longer contains extra "Macro"'


# def test_extra_hierarchy_marker_in_table_c_8_25_16_8(part03):
#     rows = get_table_rows_from_ids(part03, ['table_C.8.25.16-8'], col_titles=['attribute_name'])
#     attr_name_substr = 'Include Table'
#     row = next(filter(lambda r: attr_name_substr in r['attribute_name'], rows))
#     assert '>>' in row['attribute_name'], 'Row no longer contains two hierarchy markers'


# def test_missing_ie_field_in_table_a_32_10_1(part03):
#     rows = get_table_rows_from_ids(part03, ['table_A.32.10-1'], col_titles=['information_entity', 'module'])
#     empty_ie_rows = list(filter(lambda r: not r['information_entity'], rows))
#     assert empty_ie_rows, 'Table no longer contains rows with an empty "Information Entity" field'


# def test_upper_case_O_in_table_a_35_21_1(part03):
#     rows = get_table_rows_from_ids(part03, ['table_A.35.21-1'], col_titles=['information_entity'])
#     information_entity = 'Frame'
#     row = next(filter(lambda r: information_entity in r['information_entity'], rows))
#     assert 'Of' in row['information_entity'], 'Table no longer contains capital "O"'


# def test_missing_word_in_table_c_8_34_5_1_1(part03):
#     table_title = get_table_title_from_id(part03, 'table_C.8.34.5.1-1')
#     assert 'Macro Attributes' not in table_title, 'Table title now contains suffix "Macro Attributes"'


# def test_missing_word_in_table_a_89_4_1_title(part03):
#     table_title = get_table_title_from_id(part03, 'table_A.89.4-1')
#     assert 'Photoacoustic Image' not in table_title, 'Table title now contains full macro name ("Photoacoustic Image Functional Group Macros")'


# def test_missing_word_in_table_b_5_1(part04):
#     table = get_table_rows_from_ids(part04, ['table_B.5-1'], ['name', 'id', 'ciod'])
#     row = next(row for row in table if 'Confocal Microscopy Tiled' in row['ciod'])
#     assert row['ciod'] != 'Confocal Microscopy Tiled Pyramidal Image IOD', 'Row now contains full IOD name'


# def test_extra_words_in_table_a_89_4_1(part03):
#     rows = get_table_rows_from_ids(part03, ['table_A.89.4-1'], col_titles=['functional_group_macro'])
#     macro_name = 'Photoacoustic Reconstruction Algorithm'
#     row = next(filter(lambda r: macro_name in r['functional_group_macro'], rows))
#     assert 'Macro Attributes' in row['functional_group_macro'], 'Row no longer contains extra "Macro Attributes"'


# def test_miscapitalized_word_in_table_b_5_1(part04):
#     table = get_table_rows_from_ids(part04, ['table_B.5-1'], ['name', 'id', 'ciod'])
#     row = next(row for row in table if 'Pseudo-color Softcopy Presentation State'.lower() in row['ciod'].lower())
#     assert row['ciod'] != 'Pseudo-Color Softcopy Presentation State IOD', 'Row now contains correct capitalization'


def test_every_non_retired_normalized_iod_has_a_modules_table(part03):
    # Guards the Annex B parsing in extract_ciod_module_tables.py against layout changes in the standard
    chapter = part03.find('a', {'id': 'chapter_B'}).find_parent('div', class_='chapter')
    iod_titles = [h2.get_text().strip() for h2 in chapter.find_all('h2', class_='title')]
    non_retired_iods = [title for title in iod_titles if not title.endswith('(Retired)')]
    tables = [tdiv for tdiv in all_tdivs_in_chapter(part03, 'chapter_B') if is_valid_ciod_table(tdiv)]
    assert len(tables) == len(non_retired_iods)


def test_information_model_registry_covers_all_information_model_tables(part04):
    # Flags information model tables added to (or removed from) PS3.4 that INFORMATION_MODELS doesn't list
    title_pattern = re.compile(r'(Attributes|Keys) for the .* Information Model$')
    standard_table_ids = {table_id(tdiv) for tdiv in part04.find_all('div', class_='table')
                          if title_pattern.search(' '.join(table_name(tdiv).split())) and not is_in_retired_section(tdiv)}
    registered_table_ids = {tid for _, _, tables in INFORMATION_MODELS for tid, _ in tables}
    assert standard_table_ids == registered_table_ids


def test_missing_tag_in_table_bb_6_2(part04):
    rows = get_table_rows_from_ids(part04, ['table_BB.6-2'], col_titles=['name', 'tag'])
    row = next(r for r in rows if r['name'] == 'Implant Assembly Template Name')
    assert row['tag'] == '', 'Row now has a tag'


def test_wrong_tag_in_table_bb_6_3(part04):
    rows = get_table_rows_from_ids(part04, ['table_BB.6-3'], col_titles=['name', 'tag'])
    row = next(r for r in rows if r['name'] == 'Implant Template Group Name')
    assert row['tag'] == '(0078,0000)', 'Row now has the correct tag (0078,0001)'


def test_sect_tid_1004_invalid_url():
    test_url = 'http://dicom.nema.org/medical/dicom/current/output/chtml/part16/sect_TID_1004.html#sect_TID_1004'
    status_code = requests.get(test_url).status_code
    assert status_code == 404, 'Section TID 1004 now has a URL format consistent with the other sections'


def test_nonstandard_sections_invalid_url():
    standard_sections = []
    for sect_id in NONSTANDARD_SECTION_IDS:
        test_url = f'{SHORT_DICOM_URL_PREFIX}{sect_id}.2.html'
        status_code = requests.get(test_url).status_code
        if status_code != 404:
            standard_sections.append(sect_id)
    sections_str = ', '.join(standard_sections)
    assert not standard_sections, f'Section(s) {sections_str} have at least one valid subsection URL'


def test_missing_file_set_id_module_description(part03):
    tdiv = find_tdiv_from_id(part03, 'table_F.3-2')
    table_description_text = table_description(tdiv).text.strip()
    table_title = get_table_title_from_id(part03, 'table_F.3-2')
    assert table_description_text == table_title, 'File-set ID module now has a description paragraph'


def test_missing_module_type_in_section_a_90_1_5_description(part03):
    tdiv = find_tdiv_from_id(part03, 'table_A.90.1.5-1')
    description = clean_html(str(tdiv.find_previous('p')))
    assert 'Multi-frame' not in description, 'Section now contains appropriate module type'


def test_missing_module_type_in_section_a_90_2_5_description(part03):
    tdiv = find_tdiv_from_id(part03, 'table_A.90.2.5-1')
    description = clean_html(str(tdiv.find_previous('p')))
    assert 'Multi-frame' not in description, 'Section now contains appropriate module type'


# def test_retirement_mismatch_attributes(part06, part15):
#     table_6_rows = get_table_rows_from_ids(part06, ['table_6-1'], col_titles=[''])
#     table_e_rows = get_table_rows_from_ids(part15, ['table_E.1-1'], col_titles=['attribute_name', 'retd._(from_ps3.6)'])
#     #for attr in RETIREMENT_MISMATCH_ATTRIBUTES:
#     #    assert table_description_text == table_title, f'{attr} no longer has a retirement value mismatch in tables 6-1 and E.1-1'
#     assert False


def test_nonstandard_module_suffix_in_table_c_39_1_1(part03):
    # Standard workaround: Table C.39.1-1 is titled "Waveform Presentation State Relationship Module"
    # instead of "Waveform Presentation State Relationship Module Attributes"
    tdiv = find_tdiv_from_id(part03, 'table_C.39.1-1')
    if tdiv is None:
        pytest.skip('Table C.39.1-1 not present in current standard HTML')
    table_title = tdiv.find_next('p').text.strip()
    assert table_title.endswith('Relationship Module'), 'Table title no longer ends with bare "Module" suffix'
    assert not table_title.endswith('Module Attributes'), 'Table title now uses standard "Module Attributes" suffix'
