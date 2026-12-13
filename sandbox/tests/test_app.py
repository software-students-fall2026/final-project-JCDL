"""Tests for the page's server."""

import pytest

from app import create_app
from walk.decisions import DEFAULTS


@pytest.fixture
def client():
    return create_app().test_client()


def test_the_page_and_its_files_are_served(client):
    page = client.get("/")
    assert page.status_code == 200
    assert b"Blob God balance walkthrough" in page.data
    assert client.get("/walk.js").status_code == 200
    assert client.get("/walk.css").status_code == 200


def test_the_outline_gives_the_steps_and_the_engines_values(client):
    found = client.get("/api/outline").get_json()
    assert len(found["steps"]) == 8
    assert found["defaults"] == DEFAULTS
    assert found["biomes"]["w"] == "Whispering Woods"


def test_a_step_comes_back_with_its_picture_and_the_cleaned_decisions(client):
    sent = {"step": "trip", "biome": "d", "decisions": {"dd1": "4", "k_mid": "x"}}
    found = client.post("/api/step", json=sent).get_json()
    assert found["biome"] == "d"
    assert found["decisions"]["dd1"] == 4
    assert found["decisions"]["k_mid"] == DEFAULTS["k_mid"]
    assert found["picture"] and found["means"]
    assert "CURRENT STEP: 5." in found["context"]


def test_a_step_with_no_decisions_uses_the_engines(client):
    found = client.post("/api/step", json={"step": "founders"}).get_json()
    assert found["decisions"] == DEFAULTS


def test_an_unknown_step_is_refused(client):
    for path in ("/api/step", "/api/recommend"):
        answer = client.post(path, json={"step": "nope"})
        assert answer.status_code == 404
        assert answer.get_json() == {"error": "There is no such step."}


def test_a_body_that_is_not_json_is_treated_as_empty(client):
    answer = client.post("/api/step", data="not json")
    assert answer.status_code == 404


def test_numbers_the_engine_cannot_run_are_reported(client, monkeypatch):
    monkeypatch.setattr("app.check_config", lambda config: "KeyError: 'y0'")
    for path, body in (
        ("/api/step", {"step": "founders"}),
        ("/api/recommend", {"step": "founders"}),
        ("/api/summary", {}),
    ):
        answer = client.post(path, json=body)
        assert answer.status_code == 400
        assert "KeyError" in answer.get_json()["error"]


def test_a_recommendation_comes_back_with_text_and_values(client):
    found = client.post("/api/recommend", json={"step": "ready"}).get_json()
    assert found["text"] and set(found["set"]) == {"k_mid"}


def test_the_summary_lists_changes_and_text_to_copy(client):
    sent = {"decisions": {"wd2": 3}, "decided": ["trip", 7]}
    found = client.post("/api/summary", json=sent).get_json()
    assert [change["k"] for change in found["changes"]] == ["wd2"]
    assert found["copy"]["lines"].endswith("checkpoints[1].damage: 4 -> 3")
    assert "Step 5: How far a trip goes (decided)" in found["copy"]["notes"]
    assert set(found["copy"]) == {"lines", "block", "notes", "all"}


def test_the_summary_copes_without_a_decided_list(client):
    found = client.post("/api/summary", json={"decided": "trip"}).get_json()
    assert "(decided)" not in found["copy"]["notes"]


@pytest.mark.parametrize("body", [[1, 2], "a string", 7, None])
def test_a_body_that_is_not_an_object_is_treated_as_empty(client, body):
    assert client.post("/api/summary", json=body).status_code == 200
    assert client.post("/api/step", json=body).status_code == 404


@pytest.mark.parametrize("step", [["trip"], {"a": 1}, 5])
def test_a_step_that_is_not_a_name_is_refused(client, step):
    assert client.post("/api/step", json={"step": step}).status_code == 404
    assert client.post("/api/recommend", json={"step": step}).status_code == 404


def test_a_biome_that_is_not_a_name_falls_back_to_the_woods(client):
    reply = client.post("/api/step", json={"step": "levels", "biome": ["d"]})
    assert reply.status_code == 200


def test_absurd_numbers_are_pulled_back_and_answered(client):
    huge = {key: 1e308 for key in ("p_child", "m_cost", "l_clears", "g_below", "w1")}
    for step in ("pace", "long", "rewards", "growth", "trip"):
        reply = client.post("/api/step", json={"step": step, "decisions": huge})
        assert reply.status_code in (200, 400)
        assert "Infinity" not in reply.get_data(as_text=True)
        assert "NaN" not in reply.get_data(as_text=True)
    assert client.post("/api/summary", json={"decisions": huge}).status_code == 200
