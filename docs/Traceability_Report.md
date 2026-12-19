# Traceability Report - QuizApp Phase 5

Code files are in `src/quizapp/`, page templates in `src/quizapp/views/templates/` and tests in `tests/`.

| FR | Description | UC | Owner | Phase | Status | Evidence (files; endpoint; tests; PR #) |
|----|-------------|----|-------|-------|--------|----------------------------------------|
| FR1 | Login UI | UC1 | Eyad | 4 | Done | `controllers/auth/routes.py`, `auth/login.html`; GET/POST `/login`; `test_auth_web.py`: `test_valid_login_redirects_by_role`, `test_invalid_login_shows_inline_error_and_stays_signed_out`; PR #10 |
| FR2 | Question creation UI | UC2 | Salma | 4 | Done | `models/question_model.py`, `questions/form.html`; GET/POST `/questions/new`; `test_question_web.py`: `test_instructor_can_create_mcq_question`, `test_answer_must_be_one_of_the_options`; PR #14, #26 |
| FR3 | Question bank search / edit / delete | UC3 | Salma | 4 | Done | `models/question_model.py`, `questions/bank.html`; GET `/questions`, GET/POST `/questions/<id>/edit`, POST `/questions/<id>/delete`; `test_question_web.py`: `test_search_by_keyword_ignores_case`, `test_delete_refused_when_question_is_used_in_a_quiz`; PR #14 |
| FR4 | Question tagging | UC4 | Salma | 4 | Done | `models/question_model.py`, `questions/bank.html`; POST `/questions/tags`; `test_question_web.py`: `test_instructor_can_create_a_tag`, `test_attach_tag_and_filter_the_bank_by_it`; PR #14, #26 |
| FR5 | Profile & password UI | UC5 | Eyad | 5 | Done | `controllers/auth/routes.py`, `auth/profile.html`; GET/POST `/profile`; `test_profile.py`: `test_changing_the_password_replaces_the_old_one`, `test_wrong_current_password_is_rejected`; PR #10 |
| FR6 | Quiz creation UI | UC6 | Ahmed | 4 | Done | `models/quiz_model.py`, `quizzes/new.html`, `quizzes/edit.html`; GET/POST `/quizzes/new`, GET/POST `/quizzes/<id>/edit`; `test_quiz_builder.py`: `test_create_quiz_is_a_draft_owned_by_the_signed_in_instructor`, `test_edit_details_are_saved`; PR #18 |
| FR7 | Question selection UI | UC7 | Ahmed | 4 | Done | `models/quiz_model.py`, `quizzes/edit.html`; POST `/quizzes/<id>/questions`; `test_quiz_builder.py`: `test_attaching_questions_saves_quiz_points_and_updates_the_total`, `test_invalid_points_are_refused_and_nothing_changes`; PR #18 |
| FR8 | Basic scheduling | UC8 | Ahmed | 4 | Done | `models/quiz_model.py`, `quizzes/edit.html`; POST `/quizzes/<id>/schedule`; `test_quiz_builder.py`: `test_schedule_is_really_saved`, `test_end_not_after_start_is_refused_and_nothing_is_saved`; PR #18 |
| FR9 | Access control (passcode) | UC9 | Eyad | 4 | Done | `controllers/access/routes.py`, `models/services/quiz_access_service.py`, `access/passcode_settings.html`, `access/enter_passcode.html`; GET/POST `/quizzes/<id>/passcode`, GET/POST `/quizzes/<id>/enter`; `test_quiz_passcode.py`: `test_wrong_passcode_denies_access`, `test_right_passcode_opens_the_quiz`; PR #12, #15 |
| FR10 | Publish toggle | UC10 | Ahmed | 4 | Done | `models/quiz_model.py`, `quizzes/edit.html`; POST `/quizzes/<id>/publish`; `test_quiz_builder.py`: `test_publish_then_unpublish`, `test_publish_is_refused_without_questions`; PR #18 |
| FR11 | Student quiz-taking UI | UC11 | Nouran | 4 | Done | `models/submission_model.py`, `submissions/my_quizzes.html`, `submissions/take_quiz.html`; GET `/my-quizzes`, GET `/quizzes/<id>/take`, POST `/attempts/<id>/answers`; `test_submissions_web.py`: `test_start_twice_resumes_the_same_attempt`, `test_take_page_sends_options_and_never_the_answer_key`; PR #20, #30 |
| FR12 | Quiz submission review UI | UC12 | Nouran | 5 | Done | `models/submission_model.py`, `submissions/take_quiz.html`; POST `/attempts/<id>/submit`; `test_submissions_web.py`: `test_take_page_has_review_screen_with_confirm_and_return`, `test_second_submit_is_refused_with_409`; PR #20 |
| FR13 | Automated grading engine | UC13 | Nouran | 4 | Done | `models/grading.py`, `models/submission_model.py`; POST `/attempts/<id>/submit`; `test_submission_grading.py`; `test_submissions_web.py`: `test_grading_all_correct_is_stored_in_one_go`; PR #20 |
| FR14 | Instructor grade adjusting UI | UC14 | Nouran | 5 | Done | `controllers/submissions/routes.py`, `submissions/grade_attempt.html`; GET/POST `/attempts/<id>/grade`; `test_submissions_web.py`: `test_valid_mark_adjustment_updates_marks_and_total`, `test_one_bad_mark_rejects_the_whole_save`; PR #20, #23 |
| FR15 | Auto-submit at timer expiry | UC15 | Nouran | 4 | Done | `views/static/js/take_quiz.js`, `models/submission_model.py`; POST `/attempts/<id>/submit`; `test_submissions_web.py`: `test_auto_submit_flag_is_stored_and_not_late_within_grace`, `test_submission_after_the_deadline_is_graded_and_marked_late`; PR #20 |
| FR16 | Results UI | UC16 | Salma | 5 | Done | `models/results_model.py`, `results/result.html`; GET `/results/<id>`; `test_results_web.py`: `test_result_shows_answers_and_marks_when_feedback_is_on`, `test_feedback_off_shows_the_total_only`; PR #14, #26 |
| FR17 | Student gradebook | UC17 | Salma | 5 | Done | `models/results_model.py`, `results/gradebook.html`; GET `/gradebook`; `test_results_web.py`: `test_gradebook_lists_submitted_quiz_with_score_and_percentage`, `test_gradebook_shows_only_my_own_attempts`; PR #14 |
| FR18 | Class summary | UC18 | Ahmed | 5 | Done | `models/quiz_model.py`, `quizzes/summary.html`; GET `/quizzes/<id>/summary`; `test_quiz_builder.py`: `test_summary_numbers`, `test_summary_search_by_student_name`; PR #18, #23 |
| FR19 | CSV export | UC19 | Ahmed | 5 | Done | `controllers/quizzes/routes.py`, `quizzes/summary.html`; GET `/quizzes/<id>/export.csv`; `test_quiz_builder.py`: `test_csv_content_and_headers`, `test_csv_keeps_arabic_names_readable`; PR #18 |
| FR20 | Email confirmation | UC20 | Nouran | 5 | Done | `models/mailer.py`; POST `/attempts/<id>/submit`; `test_submission_mailer.py`; `test_submissions_web.py`: `test_confirmation_email_is_sent_after_submission`; PR #20, #31 |

## Deviations
- Flask (Python) with Jinja2 pages instead of the earlier React and Express version.
- SQLite with snake_case names instead of the MySQL-style data dictionary.
- Quiz passcode stored as a hash (`passcode_hash` in `quiz_passcodes`), not plaintext.
- MCQ and True/False only; no Short Answer type (the form and the `questions` table reject any other type).
- No Course table and no max_attempts column; one attempt per student per quiz.
