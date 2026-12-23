"""Form filler rules that need no browser: what gets skipped and why."""

import pytest

from app.services.browser import form_filler
from app.services.browser.form_filler import fill_application_form, upload_resume
from app.services.browser.field_matcher import match_candidate_data


class NoPage:
    """Any use of the page fails the test, these cases must not touch it."""

    def __getattr__(self, name):
        raise AssertionError(f"the page was used ({name})")


def mapping(key, field=None, value=None, matched=None, review=None):
    matched = value is not None if matched is None else matched

    return {
        "field": field or {"tag": "input", "type": "text", "id": key},
        "candidate_key": key,
        "value": value,
        "matched": matched,
        "requires_review": (not matched) if review is None else review,
    }


def run(mappings, **kwargs):
    return fill_application_form(NoPage(), mappings, **kwargs)


def statuses(result):
    return [item["status"] for item in result["results"]]


def test_cover_letter_needs_approval():
    result = run([mapping("cover_letter", {"tag": "textarea", "id": "cl"})])

    assert statuses(result) == ["skipped"]
    assert "approval" in result["results"][0]["reason"]


@pytest.mark.parametrize("key", ["manual_review", "checkbox_review", "radio_review"])
def test_review_fields_are_never_filled(key):
    result = run([mapping(key, value="yes", matched=True, review=False)])

    assert statuses(result) == ["skipped"]
    assert "Manual review" in result["results"][0]["reason"]


def test_fields_without_a_value_are_skipped():
    result = run([mapping("github", value=None)])

    assert statuses(result) == ["skipped"]


def test_matched_but_flagged_fields_are_skipped():
    result = run([mapping("phone", value="123", matched=True, review=True)])

    assert statuses(result) == ["skipped"]


def test_matcher_output_for_unknown_fields_is_skipped_end_to_end():
    candidate = {"full_name": "A B", "email": "a@example.com"}
    field = {"tag": "input", "type": "text", "id": "q1", "label": "Favourite colour?"}

    result = run([match_candidate_data(field, candidate)])

    assert statuses(result) == ["skipped"]


def test_resume_outside_storage_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(form_filler, "RESUME_DIRECTORY", tmp_path / "resumes")
    outside = tmp_path / "secret.pdf"
    outside.write_text("x")

    result = upload_resume(NoPage(), {"type": "file", "id": "r"}, str(outside))

    assert result["status"] == "skipped"
    assert "outside" in result["reason"]


def test_path_tricks_cannot_escape_the_resume_folder(tmp_path, monkeypatch):
    folder = tmp_path / "resumes"
    folder.mkdir()
    (tmp_path / "secret.pdf").write_text("x")
    monkeypatch.setattr(form_filler, "RESUME_DIRECTORY", folder.resolve())

    result = upload_resume(
        NoPage(), {"type": "file", "id": "r"}, str(folder / ".." / "secret.pdf")
    )

    assert result["status"] == "skipped"


def test_missing_resume_file_is_reported(tmp_path, monkeypatch):
    folder = tmp_path / "resumes"
    folder.mkdir()
    monkeypatch.setattr(form_filler, "RESUME_DIRECTORY", folder.resolve())

    result = upload_resume(
        NoPage(), {"type": "file", "id": "r"}, str(folder / "gone.pdf")
    )

    assert result["status"] == "failed"
    assert "does not exist" in result["reason"]
