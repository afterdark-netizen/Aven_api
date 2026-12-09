from aven_engine.audit_data import audit_text


def test_audit_reports_basic_corpus_metrics():
    report = audit_text("Hello world.\\nHello world.\\nAVEN learns.")
    assert report["characters"] == 38
    assert report["words_approx"] == 6
    assert report["lines_nonempty"] == 3
    assert report["duplicate_nonempty_lines"] == 1
    assert len(report["sha256"]) == 64


def test_audit_allows_normal_whitespace_controls():
    report = audit_text("Line one\\nLine two\\tcontinues")
    assert report["control_characters"] == 0


def test_audit_flags_unexpected_control_characters():
    report = audit_text("Text\\x00with control")
    assert report["control_characters"] == 1
