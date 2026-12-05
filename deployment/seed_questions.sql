-- Question bank seed data (FR2, FR3, FR4)
DO $do$
DECLARE
  inst INT;
  q RECORD;
  qid INT;
  i INT;
  tg TEXT;
BEGIN
  SELECT user_id INTO inst FROM users WHERE role = 'instructor' ORDER BY user_id LIMIT 1;
  IF inst IS NULL THEN
    RAISE EXCEPTION 'No instructor found. Add an instructor user first.';
  END IF;

  -- Skip if this seed was already loaded
  IF EXISTS (SELECT 1 FROM questions WHERE question_text = 'In MVC, which component displays data to the user?') THEN
    RETURN;
  END IF;

  FOR q IN
    SELECT value AS j FROM jsonb_array_elements($json$[
      {"text":"In MVC, which component displays data to the user?","type":"mcq","points":1,"options":["View","Model","Controller","Router"],"correct":0,"tags":["MVC","Easy"]},
      {"text":"In MVC, the Controller handles user input and updates the Model.","type":"true_false","points":1,"options":["True","False"],"correct":0,"tags":["MVC","Easy"]},
      {"text":"Which SQL command removes rows that match a condition?","type":"mcq","points":1,"options":["DELETE","SELECT","UPDATE","INSERT"],"correct":0,"tags":["Databases","SQL","Easy"]},
      {"text":"What does a PRIMARY KEY guarantee?","type":"mcq","points":2,"options":["Unique, non-null values for each row","Faster INSERT statements","Encrypted columns","Automatic backups"],"correct":0,"tags":["Databases","Easy"]},
      {"text":"A foreign key can reference a primary key in another table.","type":"true_false","points":1,"options":["True","False"],"correct":0,"tags":["Databases","Medium"]},
      {"text":"Which HTTP status code means a resource was not found?","type":"mcq","points":1,"options":["404","200","403","500"],"correct":0,"tags":["Software Engineering","Easy"]},
      {"text":"Which HTTP method is normally used to create a new resource in a REST API?","type":"mcq","points":1,"options":["GET","POST","PUT","DELETE"],"correct":1,"tags":["Software Engineering","Easy"]},
      {"text":"Passwords should be stored as plain text so they can be recovered.","type":"true_false","points":1,"options":["True","False"],"correct":1,"tags":["Security","Easy"]},
      {"text":"Which algorithm is commonly used to hash passwords?","type":"mcq","points":2,"options":["bcrypt","Base64","CSV","JSON"],"correct":0,"tags":["Security","Medium"]},
      {"text":"Which Git command creates a new branch and switches to it?","type":"mcq","points":1,"options":["git checkout -b","git commit -m","git push","git merge"],"correct":0,"tags":["Git","Easy"]},
      {"text":"Using git push --force is recommended on shared branches.","type":"true_false","points":1,"options":["True","False"],"correct":1,"tags":["Git","Medium"]},
      {"text":"What does the JOIN clause do in SQL?","type":"mcq","points":2,"options":["Combines rows from two or more tables","Deletes duplicate rows","Creates a new database","Sorts the result"],"correct":0,"tags":["Databases","SQL","Medium"]},
      {"text":"Which diagram shows how users interact with a system?","type":"mcq","points":2,"options":["Use case diagram","Gantt chart","Pie chart","Bar chart"],"correct":0,"tags":["Software Engineering","Medium"]},
      {"text":"In the Waterfall model, each phase is completed before the next one starts.","type":"true_false","points":1,"options":["True","False"],"correct":0,"tags":["Software Engineering","Easy"]},
      {"text":"Which principle says a class should have only one reason to change?","type":"mcq","points":2,"options":["Single Responsibility Principle","Open/Closed Principle","Liskov Substitution Principle","Dependency Inversion Principle"],"correct":0,"tags":["Software Engineering","Hard"]}
    ]$json$::jsonb)
  LOOP
    INSERT INTO questions (instructor_id, question_text, question_type, points)
    VALUES (inst, q.j->>'text', q.j->>'type', (q.j->>'points')::numeric)
    RETURNING question_id INTO qid;

    FOR i IN 0 .. jsonb_array_length(q.j->'options') - 1 LOOP
      INSERT INTO question_options (question_id, option_text, is_correct)
      VALUES (qid, q.j->'options'->>i, i = (q.j->>'correct')::int);
    END LOOP;

    FOR tg IN SELECT jsonb_array_elements_text(q.j->'tags') LOOP
      INSERT INTO tags (name) VALUES (tg) ON CONFLICT (name) DO NOTHING;
      INSERT INTO question_tags (question_id, tag_id)
      SELECT qid, tag_id FROM tags WHERE name = tg
      ON CONFLICT DO NOTHING;
    END LOOP;
  END LOOP;
END
$do$;