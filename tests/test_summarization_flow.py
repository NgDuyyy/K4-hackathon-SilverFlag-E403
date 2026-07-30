from app.services.guardrail_service import validate_summary


def test_guardrail_rejects_unknown_slide_citation():
    result = validate_summary("A point [Slide 99]", [1, 2])
    assert not result.ok
    assert "outside" in result.warnings[0]
