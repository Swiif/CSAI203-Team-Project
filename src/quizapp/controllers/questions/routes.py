from flask import Response, abort, flash, redirect, render_template, request, url_for

from quizapp.controllers.decorators import role_required
from quizapp.controllers.questions import bp
from quizapp.models import question_model as qm
from quizapp.models.adapters.csv_question_exporter import CsvQuestionExporter
from quizapp.models.services.question_import_service import QuestionImportService
INSTRUCTOR = ("instructor", "admin")


# ---- web pages (FR2, FR3, FR4) -----------------------------------------------
@bp.get("/questions")
@role_required(*INSTRUCTOR)
def bank():
    search = request.args.get("q", "").strip()
    q_type = request.args.get("type", "")
    tag_id = request.args.get("tag", "")
    return render_template(
        "questions/bank.html",
        questions=qm.list_questions(search, q_type, tag_id),
        tags=qm.list_tags(),
        search=search,
        q_type=q_type,
        tag_id=tag_id,
    )


@bp.get("/questions/export.csv")
@role_required(*INSTRUCTOR)
def export_questions():
    """FR26: download the questions of the current filter in the import format."""
    search = request.args.get("q", "").strip()
    q_type = request.args.get("type", "")
    tag_id = request.args.get("tag", "")
    questions = qm.list_questions(search, q_type, tag_id)
    if not questions:
        flash("There are no questions to export.", "info")
        return redirect(url_for("questions.bank", q=search, type=q_type, tag=tag_id))
    return Response(
        "\ufeff" + CsvQuestionExporter().write(questions),  # BOM so Excel shows Arabic text correctly
        mimetype="text/csv",
        headers={"Content-Disposition": 'attachment; filename="question-bank.csv"'},
    )


def _read_form():
    form = request.form
    options = [line.strip() for line in form.get("options", "").splitlines() if line.strip()]
    q_type = form.get("q_type", "mcq")
    if q_type == "true_false":
        options = []
    return {
        "prompt": form.get("prompt", "").strip(),
        "q_type": q_type,
        "options": options,
        "options_text": form.get("options", ""),
        "correct_answer": form.get("correct_answer", "").strip(),
        "points": form.get("points", "").strip(),
        "tag_ids": [int(t) for t in form.getlist("tags") if t.isdigit()],
    }


def _blank_question():
    return {"prompt": "", "q_type": "mcq", "options": [], "options_text": "",
            "correct_answer": "", "points": "1", "tag_ids": []}


@bp.route("/questions/new", methods=["GET", "POST"])
@role_required(*INSTRUCTOR)
def new_question():
    q = _blank_question()
    if request.method == "POST":
        q = _read_form()
        error = qm.validate_question(q["prompt"], q["q_type"], q["options"], q["correct_answer"], q["points"])
        if error:
            flash(error, "error")
        elif qm.prompt_exists(q["prompt"]):
            flash("This question already exists in the bank.", "error")
        else:
            qm.create_question(q["prompt"], q["q_type"], q["options"], q["correct_answer"], int(q["points"]), q["tag_ids"])
            flash("Question added.", "success")
            return redirect(url_for("questions.bank"))
    return render_template("questions/form.html", q=q, tags=qm.list_tags(), heading="New question")


@bp.route("/questions/<int:question_id>/edit", methods=["GET", "POST"])
@role_required(*INSTRUCTOR)
def edit_question(question_id):
    existing = qm.get_question(question_id)
    if existing is None:
        abort(404)
    q = {
        "prompt": existing["prompt"], "q_type": existing["q_type"], "options": existing["options"],
        "options_text": "\n".join(existing["options"]), "correct_answer": existing["correct_answer"],
        "points": str(existing["points"]), "tag_ids": [t["id"] for t in existing["tags"]],
    }
    if request.method == "POST":
        q = _read_form()
        error = qm.validate_question(q["prompt"], q["q_type"], q["options"], q["correct_answer"], q["points"])
        if error:
            flash(error, "error")
        elif qm.prompt_exists(q["prompt"], exclude_id=question_id):
            flash("Another question with this text already exists.", "error")
        else:
            qm.update_question(question_id, q["prompt"], q["q_type"], q["options"], q["correct_answer"], int(q["points"]), q["tag_ids"])
            flash("Question updated.", "success")
            return redirect(url_for("questions.bank"))
    return render_template("questions/form.html", q=q, tags=qm.list_tags(), heading="Edit question")


@bp.post("/questions/<int:question_id>/delete")
@role_required(*INSTRUCTOR)
def delete_question(question_id):
    result = qm.delete_question(question_id)
    if result == "not_found":
        abort(404)
    if result == "attached":
        flash("This question is used in a quiz, so it cannot be deleted.", "error")
    else:
        flash("Question deleted.", "success")
    return redirect(url_for("questions.bank"))


@bp.post("/questions/tags")
@role_required(*INSTRUCTOR)
def add_tag():
    name = request.form.get("name", "").strip()
    if not name:
        flash("Tag name is required.", "error")
    elif qm.create_tag(name) is None:
        flash(f"The tag '{name}' already exists.", "error")
    else:
        flash("Tag created.", "success")
    return redirect(request.referrer or url_for("questions.bank"))
@bp.post("/questions/import")
@role_required(*INSTRUCTOR)
def import_questions():
    """FR22: bulk import of questions from a CSV file."""
    file = request.files.get("file")
    if file is None or not file.filename:
        flash("Choose a CSV file first.", "error")
        return redirect(url_for("questions.bank"))
    if not file.filename.lower().endswith(".csv"):
        flash("The file must be a .csv file.", "error")
        return redirect(url_for("questions.bank"))
    try:
        text = file.read().decode("utf-8-sig")
    except UnicodeDecodeError:
        flash("The file could not be read. Save it as UTF-8 CSV.", "error")
        return redirect(url_for("questions.bank"))
    try:
        result = QuestionImportService().import_text(text)
    except ValueError as error:
        flash(str(error), "error")
        return redirect(url_for("questions.bank"))
    flash(f"Imported {result['imported']} question(s).", "success")
    for skipped in result["skipped"]:
        flash(f"Row {skipped['row']} skipped: {skipped['reason']}", "error")
    return redirect(url_for("questions.bank"))