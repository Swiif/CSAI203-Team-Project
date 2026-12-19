from quizapp.models.repositories.question_repository import QuestionRepository


def test_tag_with_different_letter_case_is_refused(app):
    # Old bug: "Math" and "math" were saved as two different tags
    with app.app_context():
        repo = QuestionRepository()
        assert repo.create_tag("Math") is not None
        assert repo.create_tag("math") is None
        assert repo.create_tag("  MATH ") is None
        assert len(repo.list_tags()) == 1