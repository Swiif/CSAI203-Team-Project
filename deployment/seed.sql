-- QuizApp Sample Seed Data

INSERT INTO users (full_name, email, password_hash, role) VALUES
('Dr. Sarah Ahmed', 'instructor@quizapp.edu', '', 'instructor'),
('Eyad Mohamed', 'eyad@student.edu', '', 'student'),
('Salma Hassan', 'salma@student.edu', '', 'student');

INSERT INTO tags (name) VALUES ('Software Engineering'), ('MVC'), ('Databases');

INSERT INTO questions (instructor_id, question_text, question_type, points) VALUES
(1, 'Which layer in MVC handles database queries and business entities?', 'mcq', 2.00),
(1, 'PostgreSQL enforces foreign key referential integrity by default.', 'true_false', 1.00);

INSERT INTO question_options (question_id, option_text, is_correct) VALUES
(1, 'Model', TRUE),
(1, 'View', FALSE),
(1, 'Controller', FALSE),
(2, 'True', TRUE),
(2, 'False', FALSE);

INSERT INTO question_tags (question_id, tag_id) VALUES (1, 2), (2, 3);

INSERT INTO quizzes (instructor_id, title, description, time_limit_minutes, is_published) VALUES
(1, 'CSAI 203 Midterm Practice', 'Covers MVC Architecture and Relational Schemas', 20, TRUE);

INSERT INTO quiz_questions (quiz_id, question_id, question_order) VALUES (1, 1, 1), (1, 2, 2);
