@"
# CSAI203-Team-Project

An educational quiz and assessment platform built with **Python Flask** using **Model-View-Controller (MVC)** architecture. Instructors can build question banks, create timed quizzes, and review grade distributions, while students take assessments and receive instant auto-graded feedback.

## Team & Module Distribution

| Team Member | GitHub Branch | Assigned Module | Key MVC Files |
| :--- | :--- | :--- | :--- |
| **Eyad** | `feature/eyad-auth-users` | User Authentication & App Setup | `src/controllers/auth_controller.py`, `src/models/user_model.py`, `src/app.py` |
| **Salma** | `feature/salma-question-bank` | Question Bank & Quiz Creation | `src/controllers/question_controller.py`, `src/controllers/quiz_controller.py`, `src/models/question_model.py`, `src/models/quiz_model.py` |
| **Nouran** | `feature/nouran-submissions` | Quiz Submissions | `src/controllers/submission_controller.py`, `src/models/submission_model.py` |
| **Ahmed** | `feature/ahmed-grading` | Auto & Manual Grading | `src/controllers/submission_controller.py`, `src/models/submission_model.py` |

## Project Architecture (MVC)

```text
src/
├── app.py                  # Flask application entry point & blueprint registration
├── models/                 # Database initialization & SQLite data models
│   ├── db.py
│   ├── user_model.py
│   ├── question_model.py
│   ├── quiz_model.py
│   └── submission_model.py
├── controllers/            # Route handlers & business logic
│   ├── auth_controller.py
│   ├── question_controller.py
│   ├── quiz_controller.py
│   └── submission_controller.py
├── views/                  # Desktop GUI frontend (gui_app.py)
└── flask_app/              # Flask web views & auth routes