-- Owner: Ahmed. Seed: one published quiz with 3 questions. Runs after the users and questions seeds.
INSERT INTO quizzes (instructor_id, title, description, duration_minutes, start_time, end_time, is_published)
SELECT u.id, 'Intro Quiz (seed)', 'Seeded demo quiz', 30,
       NOW() - INTERVAL '1 day', NOW() + INTERVAL '365 days', TRUE
FROM users u
WHERE u.role = 'Instructor'
ORDER BY u.id
LIMIT 1;

INSERT INTO quiz_questions (quiz_id, question_id, position)
SELECT (SELECT id FROM quizzes WHERE title = 'Intro Quiz (seed)' ORDER BY id LIMIT 1),
       q.id,
       ROW_NUMBER() OVER (ORDER BY q.id)
FROM (SELECT id FROM questions ORDER BY id LIMIT 3) q;
