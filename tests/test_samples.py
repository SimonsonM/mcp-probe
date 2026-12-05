from mcp_probe.samples import sample


def test_sample_types_and_nested_required_fields():
    assert sample({"type": "string"}) == "test"
    assert sample({"type": "integer"}) == 1
    assert sample({"type": "number", "minimum": 0}) == 0
    assert sample({"type": "boolean"}) is False
    assert sample({"type": "string", "enum": ["first", "second"]}) == "first"
    assert sample({"type": "array", "items": {"type": "integer"}, "minItems": 2}) == [1, 1]
    assert sample({"type": "array", "items": {"type": "string"}}) == []
    assert sample({"type": "object", "properties": {
        "needed": {"type": "object", "properties": {"flag": {"type": "boolean"}}, "required": ["flag"]},
        "optional": {"type": "string"},
    }, "required": ["needed"]}) == {"needed": {"flag": False}}
