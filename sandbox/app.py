"""The sandbox page. Run it with: pipenv run python app.py

A step-by-step walkthrough for balancing the game. The page asks this server
for every number it shows, and the server works them out with the engine's
own rules. Nothing here changes the game.
"""

from flask import Flask, jsonify, request

from adapters.expeditions import check_config
from walk import steps, summary
from walk.decisions import build, clean

PORT = 5050


def create_app():
    """The Flask app: the page itself and the four calls it makes."""
    app = Flask(__name__, static_folder="static", static_url_path="")

    def asked():
        """The step, biome and decisions a call is about."""
        body = request.get_json(silent=True)
        body = body if isinstance(body, dict) else {}
        decisions = clean(body.get("decisions"))
        problem = check_config(build(decisions))
        return body, decisions, problem

    def known(body):
        step = body.get("step")
        return isinstance(step, str) and step in steps.BY_ID

    def refuse(message, status=400):
        return jsonify({"error": message}), status

    @app.get("/")
    def page():
        return app.send_static_file("index.html")

    @app.get("/api/outline")
    def outline():
        return jsonify(steps.outline())

    @app.post("/api/step")
    def step():
        body, decisions, problem = asked()
        if not known(body):
            return refuse("There is no such step.", 404)
        if problem:
            return refuse(f"The engine cannot run with these numbers: {problem}")
        found = steps.view(body["step"], body.get("biome"), decisions)
        found["context"] = steps.context(body["step"], body.get("biome"), decisions)
        return jsonify({**found, "decisions": decisions})

    @app.post("/api/recommend")
    def recommend():
        body, decisions, problem = asked()
        if not known(body):
            return refuse("There is no such step.", 404)
        if problem:
            return refuse(f"The engine cannot run with these numbers: {problem}")
        return jsonify(steps.recommend(body["step"], body.get("biome"), decisions))

    @app.post("/api/summary")
    def summarize():
        body, decisions, problem = asked()
        if problem:
            return refuse(f"The engine cannot run with these numbers: {problem}")
        decided = body.get("decided")
        decided = (
            [item for item in decided if isinstance(item, str)]
            if isinstance(decided, list)
            else []
        )
        return jsonify({**summary.summary(decisions, decided), "decisions": decisions})

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=PORT)
