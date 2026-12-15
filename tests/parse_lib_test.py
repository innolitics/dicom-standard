import dicom_standard.parse_lib as pl


def test_create_slug():
    test_titles = [
        "Example (1)",
        "I'm try'n (sorta) to    test",
        "(Sample/Test/Evaluate)"
    ]
    expected_result = [
        "example-1",
        "im-tryn-sorta-to-test",
        "sample-test-evaluate"
    ]
    assert list(map(pl.create_slug, test_titles)) == expected_result


def test_resolve_href_url_defaults_to_part03():
    assert pl.resolve_href_url('#sect_C.7.1.1') == 'http://dicom.nema.org/medical/dicom/current/output/chtml/part03/sect_C.7.html#sect_C.7.1.1'
    assert pl.resolve_href_url('#figure_A.1-1') == 'http://dicom.nema.org/medical/dicom/current/output/html/part03.html#figure_A.1-1'


def test_resolve_href_url_for_part04():
    assert pl.resolve_href_url('#sect_K.6.1.2', 'part04') == 'http://dicom.nema.org/medical/dicom/current/output/chtml/part04/sect_K.6.html#sect_K.6.1.2'
    assert pl.resolve_href_url('#figure_C.6-1', 'part04') == 'http://dicom.nema.org/medical/dicom/current/output/html/part04.html#figure_C.6-1'
    # Links to other parts keep their own part
    assert pl.resolve_href_url('part03.html#sect_C.7.1.1', 'part04') == 'http://dicom.nema.org/medical/dicom/current/output/chtml/part03/sect_C.7.html#sect_C.7.1.1'


def test_clean_html_for_part04():
    html = '<p>See <a class="xref" href="#sect_C.6.1.1">C.6.1.1</a></p>'
    assert pl.clean_html(html, 'part04') == '<p>See <a href="http://dicom.nema.org/medical/dicom/current/output/chtml/part04/sect_C.6.html#sect_C.6.1.1" target="_blank">C.6.1.1</a></p>'
