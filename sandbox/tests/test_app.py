"""Smoke tests: the page and its engine tab run without errors."""

from streamlit.testing.v1 import AppTest


def test_the_page_runs_with_the_engine_tab():
    page = AppTest.from_file("../app.py", default_timeout=60)
    page.run()
    page.sidebar.number_input[1].set_value(50)
    page.run()
    assert not page.exception
    labels = [tab.label for tab in page.tabs]
    assert "Expeditions (engine)" in labels
    assert any("Readiness" in metric.label for metric in page.metric)


def _page():
    """The page, run once with 50 trips so it stays quick."""
    page = AppTest.from_file("../app.py", default_timeout=60)
    page.run()
    page.sidebar.number_input[1].set_value(50)
    page.run()
    return page


def _json_box(page):
    """The config JSON box in the engine tab."""
    return next(
        box for box in page.text_area if box.label == "config.expeditions as JSON"
    )


def test_changing_a_curve_shows_up_in_compare():
    page = _page()
    page.number_input(key="engine-v0-Death-logistic-y1").set_value(0.3)
    page.run()
    assert not page.exception
    texts = " ".join(item.value for item in page.markdown)
    assert "death_curve" in texts


def test_reset_brings_back_the_defaults():
    page = _page()
    page.number_input(key="engine-v0-Death-logistic-y1").set_value(0.3)
    page.run()
    page.button(key="engine-reset").click()
    page.run()
    assert not page.exception
    assert page.number_input(key="engine-v1-Death-logistic-y1").value == 0.01
    assert any("Nothing changed yet" in item.value for item in page.info)


def test_bad_json_is_refused_without_a_crash():
    page = _page()
    _json_box(page).set_value("{not json")
    page.button(key="engine-json-apply").click()
    page.run()
    assert not page.exception
    assert page.error


def test_json_the_rules_cannot_run_is_refused():
    page = _page()
    _json_box(page).set_value('{"biomes": {}}')
    page.button(key="engine-json-apply").click()
    page.run()
    assert not page.exception
    assert any("cannot run" in item.value for item in page.error)
