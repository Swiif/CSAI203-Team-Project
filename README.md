# QuizApp: Online Quiz & Auto-Grading System

CSAI 203 Introduction to Software Engineering, Fall 2026, Zewail City.

A Flask web app where instructors build question banks and timed quizzes, students take quizzes and get auto-graded results, and admins manage accounts. The code follows **Model-View-Controller** and uses the Application Factory, Blueprint, Repository, Singleton, Adapter and Strategy patterns.

## Team

| Member | ID | Modules | Bonus branch(es) |
| :--- | :--- | :--- | :--- |
| Eyad Elsayed (lead) | 202500169 | App setup, authentication, admin, CI | `bonus/app-factory-blueprints`, `bonus/repository-auth-admin`, `bonus/ci-coverage-docker`, `bonus/eyad-coverage-gate`, `bonus/eyad-question-export`, `bonus/submission-repository`, `bonus/eyad-coverage-summary` |
| Salma Youssef | 202507819 | Question bank, tagging, CSV import, results, gradebook | `bonus/salma-question-repository`, `bonus/salma-results-repository`, `bonus/salma-csv-import-fix` |
| Ahmed Nafea | 202500650 | Quiz builder, scheduling, publishing, class summary | `bonus/ahmed-quiz-cloning`, `bonus/ahmed-quiz-repository` |
| Nouran Osama | 202509875 | Quiz taking, submission, grading, grading policies | `bonus/nouran-grading-strategy` |

## Project structure (MVC)

```text
src/
├── app.py                      # entry point: app = create_app(FLASK_CONFIG)
├── config.py                   # DevelopmentConfig / TestingConfig / ProductionConfig
└── quizapp/
    ├── __init__.py             # Application Factory: create_app(config_name)
    ├── models/                 # MODEL: data and business rules
    │   ├── database.py         #   DatabaseManager (Singleton) + schema setup
    │   ├── schema/*.sql        #   one schema file per module
    │   ├── entities/           #   domain objects (User, ...)
    │   ├── repositories/       #   Repository layer: SQL behind one class per table
    │   ├── adapters/           #   CSV question import adapter and CSV exporter
    │   ├── grading_strategies.py  # grading policies: standard and negative marking
    │   └── services/           #   business rules (AuthService, UserAdminService, ...)
    ├── controllers/            # CONTROLLER: one Blueprint package per domain
    │   ├── decorators.py       #   login_required / role_required / passcode_required
    │   └── auth/  admin/  access/  questions/  quizzes/  submissions/  results/
    └── views/                  # VIEW: Jinja templates and static files
        ├── templates/
        └── static/
tests/                          # pytest unit + app.test_client() integration tests
deployment/                     # sample data: seed_demo.py + sample_questions.json
docs/                           # SRS, design and phase reports
```

## Run it locally (Windows PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python src\app.py
```

Open http://127.0.0.1:5050. Demo accounts (development only): `admin`, `instructor`, `student`, all with password `pass123`.

Settings come from environment variables; see `.env.example`. `FLASK_CONFIG` picks the configuration (`development`, `testing`, `production`).

The database is created on the first start from `src/quizapp/models/schema/*.sql`. To add sample data (15 tagged questions and one open quiz), run:

```powershell
.venv\Scripts\python deployment\seed_demo.py
```

Confirmation emails (FR20) are sent only when `MAIL_SERVER` and `MAIL_FROM` are set. Without them the app works normally and writes a log line instead. Quiz start and end times are in UTC.

## Run it with Docker

```powershell
docker build -t quizapp .
docker run --name quizapp -p 5050:5050 -e SECRET_KEY=change-me -e SEED_DEMO_DATA=true quizapp
```

Sample data in the running container: `docker exec quizapp python deployment/seed_demo.py`

## Tests and coverage

```powershell
.venv\Scripts\python -m pytest
.venv\Scripts\python -m pytest --cov=quizapp.controllers --cov=quizapp.models.repositories --cov-report=term-missing
```

Every test builds its own app with `create_app("testing")` and a throw-away SQLite file, so tests never touch the development database. GitHub Actions (`.github/workflows/ci.yml`) runs the tests with coverage, shows the coverage table on the run page, and builds and smoke-tests the Docker image on every push and pull request.

## Design patterns (bonus)

| Pattern | Where |
| :--- | :--- |
| Application Factory | `src/quizapp/__init__.py` (`create_app`), `src/config.py` |
| Blueprints | `src/quizapp/controllers/<domain>/` |
| Repository | `src/quizapp/models/repositories/` |
| Singleton | `DatabaseManager` in `src/quizapp/models/database.py` |
| Adapter | `CsvQuestionImportAdapter` in `src/quizapp/models/adapters/csv_question_adapter.py` |
| Strategy | `GradingStrategy`, `StandardGrading` and `NegativeMarking` in `src/quizapp/models/grading_strategies.py` |

## Documents

All phase documents are in [`docs/`](docs/): SRS, design document, Phase 4 report and the traceability report.
