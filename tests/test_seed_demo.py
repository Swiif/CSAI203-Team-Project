"""deployment/seed_demo.py: the sample data must always fit the current schema."""
import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "deployment" / "seed_demo.py"


def load_script():
    spec = importlib.util.spec_from_file_location("seed_demo", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_sample_data_gives_the_student_an_open_quiz(app, client, login):
    assert load_script().seed(app) == (15, True)
    login("student")
    assert "CSAI 203 Practice Quiz" in client.get("/my-quizzes").get_data(as_text=True)


def test_running_the_seed_twice_adds_nothing(app):
    script = load_script()
    script.seed(app)
    assert script.seed(app) == (0, False)
