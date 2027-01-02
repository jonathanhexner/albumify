"""The words a user sees live in configs/wording/<language>.yaml, not in code; a broken file stops the app at start.

Every wording file in configs/wording/ is loaded as is, and every situation the reason rule can meet is checked to
have its English text. Broken files are written to a temporary folder.
"""
from __future__ import annotations

import inspect
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict

import pytest
import yaml

from sim_bench.album.schema import NEAR_DUP, NOT_SELECTED, SET_ASIDE
from sim_bench.control.jobs import NO_READABLE_PHOTO, STAGE_UPLOAD
from sim_bench.public_api import wording as wording_module
from sim_bench.public_api.wording import KEYS, WORDING_DIR, languages, load_wording

WORDING = load_wording()
PUBLIC_API = Path(wording_module.__file__).parent


def _write(tmp_path: Path, data: Any, name: str = "xx.yaml") -> Path:
    path = tmp_path / name
    path.write_text(data if isinstance(data, str) else yaml.safe_dump(data), encoding="utf-8")
    return path


def _production() -> Dict[str, Dict[str, str]]:
    return yaml.safe_load((WORDING_DIR / "en.yaml").read_text(encoding="utf-8"))


class ut_ProductionWording:
    def test_the_english_file_has_every_key(self):
        raw = _production()
        assert {s: list(raw[s]) for s in KEYS} == {s: list(k) for s, k in KEYS.items()}

    def test_every_language_file_loads(self):
        assert "en" in languages()
        for language in languages():                              # a broken he.yaml fails here, not in use
            assert load_wording(language).language == language

    def test_every_situation_has_its_text(self):
        assert WORDING.pick(3, 5, 1) == "Best of 4 nearly the same"
        assert WORDING.pick(0, 1, 1) == WORDING.pick(0, 0, 1) == "Only photo of this moment"
        assert [WORDING.pick(0, 5, k) for k in (1, 2, 3, 9)] == [
            "Best of this moment", "2nd best of this moment", "One of the best of this moment",
            "One of the best of this moment"]
        assert {s: WORDING.left(s) for s in (NEAR_DUP, NOT_SELECTED, SET_ASIDE, None, "unknown")} == {
            NEAR_DUP: "A better one was kept", NOT_SELECTED: "Not in the best picks for this moment",
            SET_ASIDE: "Set aside: looks like a screenshot, document or download", None: "Left out before choosing",
            "unknown": "Left out"}
        assert WORDING.error(STAGE_UPLOAD) == "We could not prepare your photos. Please try again."
        assert WORDING.error(NO_READABLE_PHOTO) == "None of the uploaded files is a photo we can read."
        assert WORDING.error(None) == WORDING.error("caption_scenes") == (
            "Something went wrong while making your album. Please try again.")
        assert WORDING.step_failed == "This step failed"

    def test_fixed_reasons_are_every_reason_without_a_number(self):
        assert len(WORDING.fixed_reasons()) == len(KEYS["picked"]) - 1 + len(KEYS["left_out"])
        assert not any("{" in r for r in WORDING.fixed_reasons())

    def test_no_user_text_is_left_in_the_public_api_code(self):
        texts = [*WORDING.fixed_reasons(), *WORDING.errors.values(), *WORDING.people.values(),
                 *WORDING.rerun.values(), "nearly the same"]
        for path in PUBLIC_API.glob("*.py"):
            if path.name == "wording.py":
                continue
            code = path.read_text(encoding="utf-8")
            for text in texts:
                assert text not in code, (path.name, text)

    def test_the_texts_cannot_be_changed_at_run_time(self):
        with pytest.raises(TypeError):
            WORDING.picked["only"] = "changed"


class ut_BrokenWording:
    def test_a_missing_key_stops_the_load(self, tmp_path):
        raw = _production()
        del raw["left_out"]["set_aside"]
        with pytest.raises(ValueError, match="set_aside"):
            load_wording(path=_write(tmp_path, raw))

    @pytest.mark.parametrize("value", ["  ", 3, None, ["We could not"], {"text": "x"}])
    def test_an_empty_or_non_text_value_stops_the_load(self, tmp_path, value):
        raw = _production()
        raw["errors"]["upload"] = value
        with pytest.raises(ValueError, match="upload"):
            load_wording(path=_write(tmp_path, raw))

    def test_an_unknown_key_or_section_stops_the_load(self, tmp_path):
        raw = _production()
        raw["picked"]["third"] = "3rd best"
        with pytest.raises(ValueError, match="third"):
            load_wording(path=_write(tmp_path, raw))
        raw = _production()
        raw["buttons"] = {"save": "Save"}
        with pytest.raises(ValueError, match="buttons"):
            load_wording(path=_write(tmp_path, raw))

    def test_a_key_written_twice_stops_the_load(self, tmp_path):
        text = (WORDING_DIR / "en.yaml").read_text(encoding="utf-8").replace(
            '  only: "Only photo of this moment"\n', '  only: "Only photo of this moment"\n  only: "Only one"\n')
        with pytest.raises(ValueError, match="only"):
            load_wording(path=_write(tmp_path, text))

    @pytest.mark.parametrize("text", ["- picked\n- left_out\n", "picked: [a, b]\n"])
    def test_a_file_of_the_wrong_shape_stops_the_load(self, tmp_path, text):
        with pytest.raises(ValueError):
            load_wording(path=_write(tmp_path, text))

    @pytest.mark.parametrize("template", [
        "Best of the near-duplicates", "Best of {count} nearly the same", "Best of {n} of {total}", "Best of {n",
        "Best of {{n}} nearly the same", "Best of {n:x}", "Best of {n:>3}", "Best of {n!r}", "Best of {n[0]}",
        "Best of {n.real}", "Best of {}", "Best of {0}"])
    def test_a_near_duplicate_text_must_use_a_plain_n(self, tmp_path, template):
        raw = _production()
        raw["picked"]["near_dup"] = template
        with pytest.raises(ValueError, match="near_dup"):
            load_wording(path=_write(tmp_path, raw))

    @pytest.mark.parametrize("section,key,text", [("picked", "only", "Only {n} of this moment"),
                                                  ("left_out", "other", "Left {x}"), ("errors", "other", "Oops {")])
    def test_a_brace_in_any_other_text_stops_the_load(self, tmp_path, section, key, text):
        raw = _production()
        raw[section][key] = text
        with pytest.raises(ValueError, match=f"{section}.{key}"):
            load_wording(path=_write(tmp_path, raw))

    def test_another_language_is_another_file(self, tmp_path):
        raw = _production()
        raw["picked"]["only"] = "Seule photo de ce moment"
        w = load_wording("fr", path=_write(tmp_path, raw))
        assert (w.language, w.pick(0, 1, 1), w.pick(1, 2, 1)) == ("fr", "Seule photo de ce moment",
                                                                  "Best of 2 nearly the same")

    def test_a_missing_file_is_named(self, tmp_path):
        with pytest.raises(ValueError, match="zz"):
            load_wording("zz")
        with pytest.raises(ValueError, match="nope.yaml"):
            load_wording(path=tmp_path / "nope.yaml")

    def test_a_broken_file_stops_the_api_at_start(self, tmp_path, monkeypatch):
        from sim_bench.public_api.app import create_app

        raw = _production()
        del raw["picked"]["only"]
        _write(tmp_path, raw, "en.yaml")
        monkeypatch.setattr(wording_module, "WORDING_DIR", tmp_path)
        accounts = SimpleNamespace(db=SimpleNamespace(session=None, read_session=None))
        with pytest.raises(ValueError, match="only"):
            create_app(verifier=object(), accounts=accounts)
