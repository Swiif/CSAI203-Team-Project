# Traceability Report - QuizApp Phase 4

| FR | Description | UC | Owner | Phase | Status | Evidence (files, endpoint, test, PR #) |
|----|-------------|----|-------|-------|--------|----------------------------------------|
| FR1 | Login UI | UC1 | Eyad | 4 | To do | |
| FR2 | Question creation UI | UC2 | Salma | 4 | Done | QuestionForm.tsx; question.controller.ts, question.model.ts; POST /api/questions; tests/backend/question.test.ts; tests/backend/question.test.ts; tests/backend/question.test.ts; tests/backend/question.test.ts; tests/backend/question.test.ts; tests/backend/question.test.ts; tests/backend/question.test.ts; tests/backend/question.test.ts; tests/backend/question.test.ts; tests/backend/question.test.ts; tests/backend/question.test.ts; tests/backend/question.test.ts; PR #4 | | | | | | | | | | | | |
| FR3 | Question bank search / edit / delete | UC3 | Salma | 4 | Done  | QuestionBankView.tsx; GET /api/questions?keyword=&tag_id=&question_type=, PUT and DELETE /api/questions/:id; tests/backend/question.test.ts; tests/backend/question.test.ts; tests/backend/question.test.ts; tests/backend/question.test.ts; tests/backend/question.test.ts; tests/backend/question.test.ts; tests/backend/question.test.ts; tests/backend/question.test.ts; tests/backend/question.test.ts; tests/backend/question.test.ts; tests/backend/question.test.ts; PR #4 | | | | | | | | | | | |
| FR4 | Question tagging | UC4 | Salma | 4 | Done | tag.controller.ts, tag.model.ts; GET and POST /api/tags, PUT /api/tags/question/:questionId; tests/backend/question.test.ts; tests/backend/question.test.ts; tests/backend/question.test.ts; tests/backend/question.test.ts; tests/backend/question.test.ts; tests/backend/question.test.ts; tests/backend/question.test.ts; tests/backend/question.test.ts; tests/backend/question.test.ts; tests/backend/question.test.ts; tests/backend/question.test.ts; tests/backend/question.test.ts; tests/backend/question.test.ts; tests/backend/question.test.ts; PR #4 | | | | | | | | | | | | | | |
| FR5 | Profile & password UI | UC5 | Eyad | 5 | Planned | |
| FR6 | Quiz creation UI | UC6 | Ahmed | 4 | To do | |
| FR7 | Question selection UI | UC7 | Ahmed | 4 | To do | |
| FR8 | Basic scheduling | UC8 | Eyad | 4 | To do | |
| FR9 | Access control (passcode) | UC9 | Eyad | 4 | To do | |
| FR10 | Publish toggle | UC10 | Ahmed | 4 | To do | |
| FR11 | Student quiz-taking UI | UC11 | Nouran | 4 | To do | |
| FR12 | Quiz submission review UI | UC12 | Nouran | 5 | Planned | |
| FR13 | Automated grading engine | UC13 | Nouran | 4 | To do | |
| FR14 | Instructor grade adjusting UI | UC14 | Salma | 5 | Planned | |
| FR15 | Auto-submit at timer expiry | UC15 | Nouran | 4 | To do | |
| FR16 | Results UI | UC16 | Nouran | 5 | Planned | |
| FR17 | Student gradebook | UC17 | Salma | 5 | Planned | |
| FR18 | Class summary | UC18 | Ahmed | 5 | Planned | |
| FR19 | CSV export | UC19 | Ahmed | 5 | Planned | |
| FR20 | Email confirmation | UC20 | Eyad | 5 | Planned | |

## Deviations
- PostgreSQL types and snake_case naming instead of the MySQL-style data dictionary.
- Quiz passcode stored as passcode_hash (bcrypt), not plaintext.
- MCQ and True/False only; no Short Answer type (the form and API validation reject Short Answer).
- No Course table and no max_attempts column; one attempt per student per quiz.
- FR12 review screen replaced by a simple confirm dialog in Phase 4.