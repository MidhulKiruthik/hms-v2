from backend.utils.nlp import generate_clinical_summary


def test_rule_based_summary_extracts_expected_sections(monkeypatch):
    monkeypatch.setenv('ENABLE_TRANSFORMER_SUMMARIZATION', 'False')
    result = generate_clinical_summary(
        'Patient c/o chest pain for 2 weeks. BP: 145/90. ECG ordered. '
        'Likely hypertension. Start amlodipine 5mg OD.'
    )

    assert result['status'] == 'ready'
    assert result['method'] == 'rule-based-nlp'
    assert 'chest pain' in result['chief_complaint'].lower()
    assert 'hypertension' in result['assessment'].lower()
    assert 'amlodipine' in result['plan'].lower()
