import json

import pytest

pptx = pytest.importorskip("pptx")

from phdri import present  # noqa: E402
from phdri.common import PhdriError  # noqa: E402

S = "Own data"


def code(fn, *a, **k):
    with pytest.raises(PhdriError) as e:
        fn(*a, **k)
    return e.value.code


@pytest.fixture
def fig(tmp_path):
    from PIL import Image

    Image.new("RGB", (800, 500), "#257de0").save(tmp_path / "f.png")
    return {"path": str(tmp_path / "f.png"), "alt": "Bar chart with a higher bar for group B", "caption": "Recall by group", "source": S}


def deck(*slides, **k):
    return {"type": "conference", "title": "Sleep and memory", "author": "A. Researcher", "minutes": 10, "slides": list(slides), **k}


def inside(path):
    prs = pptx.Presentation(str(path))
    for sl in prs.slides:
        for s in sl.shapes:
            assert s.left >= 0 and s.top >= 0 and s.left + s.width <= prs.slide_width + 1 and s.top + s.height <= prs.slide_height + 1, s.name
    return prs


def test_full_deck_opens_clean(tmp_path, fig):
    side = {"heading": "H", "bullets": ["one", "two"]}
    r = present.build(deck({"title": "Part", "section": True, "text": "x", "notes": "n"}, {"title": "Points", "bullets": ["a", "b"], "notes": "word " * 260}, {"title": "Two", "left": side, "right": side, "notes": "n"},
                           {"title": "Figure", "bullets": ["a"], "figure": fig, "notes": "n"}, {"title": "Table", "table": {"columns": ["g", "M"], "rows": [["a", 1.25], ["b", None]], "source": S}, "notes": "n"},
                           {"title": "End", "text": "One message", "notes": "n"}, references=["Smith, J. (2019). Title."] * 60), tmp_path / "d.pptx")
    prs = inside(tmp_path / "d.pptx")
    assert r["review"]["findings"] == [] and r["slides"] == len(prs.slides) > 8  # references run over several slides
    assert prs.slide_width / prs.slide_height == pytest.approx(16 / 9, abs=.001)
    assert prs.slides[2].notes_slide.notes_text_frame.text.startswith("word")
    assert r["timing"]["slides"][1]["speaking_minutes"] == 2.0
    pic = next(s for s in prs.slides[4].shapes if s.shape_type == 13)
    assert pic._element.nvPicPr.cNvPr.get("descr") == fig["alt"] and pic.width / pic.height == pytest.approx(1.6, abs=.01)
    assert 'type="slidenum"' in prs.slides[1].shapes._spTree.xml


def test_numbers_need_a_source(tmp_path):
    assert code(present.build, deck({"title": "Recall rose by 12.5%"}), tmp_path / "a.pptx") == "unsourced_number"
    present.build(deck({"title": "Recall rose by 12.5%", "source": S}), tmp_path / "b.pptx")
    present.build(deck({"title": "ILLUSTRATIVE: recall rose by 12.5%"}), tmp_path / "c.pptx")


def test_refusals(tmp_path, fig):
    out = tmp_path / "x.pptx"
    assert code(present.build, deck({"title": "T", "bullets": ["many words " * 30] * 6}), out) == "too_much_text"
    assert code(present.build, deck({"title": "T", "table": {"columns": ["a"], "rows": [["x"]] * 60, "source": S}}), out) == "too_much_text"
    assert code(present.build, deck({"title": "T"}, accent="#ffee00"), out) == "low_contrast"
    assert code(present.build, deck({"title": "T", "figure": {k: v for k, v in fig.items() if k != "alt"}}), out) == "invalid_input"
    assert code(present.build, deck({"title": "T"}), tmp_path / "x.odp") == "bad_format"
    assert not out.exists()
    present.build(deck({"title": "T"}), out)
    assert code(present.build, deck({"title": "T"}), out) == "would_overwrite"


@pytest.mark.parametrize("size", present.SIZES)
def test_posters(tmp_path, fig, size):
    sec = [{"heading": f"Part {i}", "text": "A sentence of ordinary length for a poster. " * 4} for i in range(5)]
    spec = {"type": "poster", "size": size, "title": "Sleep and memory", "author": "A", "sections": [{"heading": "Message", "text": "Sleep helps", "highlight": True}, *sec, {"heading": "R", "figure": fig}], "references": ["Smith (2019)"]}
    r = present.build(spec, tmp_path / "p.pptx")
    prs = inside(tmp_path / "p.pptx")
    assert r["review"]["format"] == "poster" and not r["review"]["findings"]
    assert (round(prs.slide_width / 914400, 2), round(prs.slide_height / 914400, 2)) == present.SIZES[size]
    texts = [s for s in prs.slides[0].shapes if s.has_text_frame and s.text_frame.text.startswith("A sentence")]
    assert len({(s.left, s.top) for s in texts}) == 5
    spec["sections"] = sec * 12
    assert code(present.build, spec, tmp_path / "q.pptx") == "too_much_text"


@pytest.mark.parametrize("kind", present.OUTLINES)
@pytest.mark.parametrize("minutes", [5, 20, 60])
def test_outline_adds_up_and_builds(tmp_path, kind, minutes):
    r = present.outline(kind, minutes)
    assert sum(s["minutes"] for s in r["spec"]["slides"]) + r["title_minutes"] == pytest.approx(minutes, abs=1.2)
    assert present.build(r["spec"], tmp_path / "o.pptx")["unfinished"]


def test_review_finds_problems_in_a_foreign_deck(tmp_path, fig):
    from pptx.dml.color import RGBColor
    from pptx.util import Inches, Pt

    p = pptx.Presentation()
    p.slides.add_slide(p.slide_layouts[0]).shapes.title.text = "Talk"
    for _ in range(2):
        s = p.slides.add_slide(p.slide_layouts[5])
        s.shapes.title.text = "Results"
        s.shapes.add_picture(fig["path"], Inches(8), Inches(2), Inches(5))
        b = s.shapes.add_textbox(0, Inches(3), Inches(5), Inches(1)).text_frame
        r = b.paragraphs[0].add_run()
        r.text, r.font.size, r.font.color.rgb = "Accuracy was 93.4% " + "word " * 80, Pt(9), RGBColor(0xDD, 0xDD, 0xDD)
    p.save(tmp_path / "f.pptx")
    k = present.review(tmp_path / "f.pptx", 1)["counts"]
    assert {"off_slide": 2, "no_alt_text": 2, "tiny_text": 2, "too_many_words": 2, "low_contrast": 2, "unsourced_number": 2, "uncited_figure": 2, "no_notes": 2, "repeated_title": 1, "too_many_slides": 1}.items() <= k.items()


def test_contrast_reference_values():
    assert present._contrast("000000", "FFFFFF") == pytest.approx(21) and present._contrast("777777", "FFFFFF") == pytest.approx(4.48, abs=.01)


def test_templates_build(tmp_path):
    from phdri import ROOT

    for name in ("deck-spec", "poster-spec"):
        r = present.build_file(ROOT / f"skills/20-presentation-intelligence/templates/{name}.json", tmp_path / f"{name}.pptx")
        assert r["unfinished"], name


def test_damaged_file(tmp_path):
    (tmp_path / "x.pptx").write_text("no")
    assert code(present.review, tmp_path / "x.pptx") == "corrupt_file"
    (tmp_path / "s.json").write_text(json.dumps({"type": "poster", "title": "x"}))
    assert code(present.build_file, tmp_path / "s.json", tmp_path / "y.pptx") == "invalid_input"
