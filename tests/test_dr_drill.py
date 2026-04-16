from scripts.run_dr_drill import parse_dr_report


def test_parse_dr_report_reads_embedded_json():
    payload = parse_dr_report('line1\nDR_REPORT={"status":"ok","database":"sqlite"}\nline3')
    assert payload['status'] == 'ok'
    assert payload['database'] == 'sqlite'


def test_parse_dr_report_raises_when_missing():
    try:
        parse_dr_report('no dr payload here')
        assert False, 'expected ValueError'
    except ValueError:
        assert True
