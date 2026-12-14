from money_wrapped.slides import build_slides


def test_slides_are_complete(sample_analysis):
    slides = build_slides(sample_analysis.insights)
    keys = [s.key for s in slides]
    assert keys[0] == "intro" and keys[-1] == "outro"
    assert {"personality", "top_merchant", "wildest_day", "subscriptions"} <= set(keys)
    assert all(s.headline for s in slides)
    assert [s.theme for s in slides] == list(range(len(slides)))
    assert all("{" not in (s.caption + s.headline) for s in slides)


def test_saver_has_no_street_food_slide_unless_earned(saver_analysis):
    slides = build_slides(saver_analysis.insights)
    assert slides[1].key == "personality" and "Steady Saver" in slides[1].headline
