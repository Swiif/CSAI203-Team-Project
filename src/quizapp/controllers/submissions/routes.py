# --------------------------------------------------------------------------- #
# FR24: instructor / admin sets grading policy (standard vs negative)
# --------------------------------------------------------------------------- #
@bp.route("/quizzes/<int:quiz_id>/grading", methods=["GET", "POST"])
@login_required
@role_required("instructor", "admin")
def grading_policy(quiz_id: int):
    quiz = model._get_quiz(quiz_id)
    if quiz is None:
        abort(404)
    if g.user["role"] == "instructor" and quiz["instructor_id"] != g.user["id"]:
        abort(403)

    locked = model.has_submitted_attempts(quiz_id)
    status = 200
    if request.method == "POST":
        policy = request.form.get("policy", "").strip()
        try:
            model.set_quiz_policy(quiz_id, policy)
        except model.QuizNotFound:
            abort(404)
        except model.PolicyLocked as exc:
            flash(exc.message, "error")
            status = 409
        except model.SubmissionError as exc:
            flash(exc.message, "error")
            status = exc.status_code
        else:
            flash("Grading policy saved.", "success")
            return redirect(url_for("submissions.grading_policy", quiz_id=quiz_id))

    current_policy = model.get_quiz_policy(quiz_id)
    return (
        render_template(
            "submissions/grading_policy.html",
            quiz=quiz,
            policy=current_policy,
            locked=locked,
        ),
        status,
    )
