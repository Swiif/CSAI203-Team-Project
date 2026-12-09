import os
import tkinter as tk
from tkinter import messagebox, ttk
import requests

API_BASE = os.environ.get("API_BASE_URL", "http://127.0.0.1:5050/api").rstrip("/")


class QuizAppGUI(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("QuizApp")
        self.geometry("720x640")
        self.resizable(False, False)
        self.configure(bg="#f8fafc")

        self.token = ""
        self.current_user = None
        self.active_attempt_id = None
        self.loaded_questions = []
        self.current_q_index = 0
        self.user_answers = {}

        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TFrame", background="#f8fafc")
        style.configure("Card.TFrame", background="#ffffff", relief="solid", borderwidth=1)
        style.configure("TLabel", background="#f8fafc", foreground="#0f172a", font=("Segoe UI", 10))
        style.configure("Card.TLabel", background="#ffffff", foreground="#0f172a", font=("Segoe UI", 10))
        style.configure("Header.TLabel", background="#f8fafc", foreground="#0f172a", font=("Segoe UI", 18, "bold"))
        style.configure("Sub.TLabel", background="#f8fafc", foreground="#64748b", font=("Segoe UI", 9))
        style.configure("TButton", font=("Segoe UI", 9, "bold"), padding=6)
        style.configure("TNotebook", background="#f8fafc", borderwidth=0)
        style.configure("TNotebook.Tab", font=("Segoe UI", 10), padding=[14, 7])
        style.configure("Treeview", font=("Segoe UI", 9), rowheight=24)
        style.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"))

        # Header
        ttk.Label(self, text="QuizApp", style="Header.TLabel").pack(pady=(14, 2))
        self.user_badge = ttk.Label(self, text="Not signed in", style="Sub.TLabel")
        self.user_badge.pack(pady=(0, 8))

        # Status Banner
        self.status_var = tk.StringVar(value="Welcome! Sign in or create an account to get started.")
        self.status_banner = tk.Label(
            self,
            textvariable=self.status_var,
            bg="#e2e8f0",
            fg="#1e293b",
            font=("Segoe UI", 10, "bold"),
            wraplength=660,
            justify="center",
            pady=9,
            padx=14,
        )
        self.status_banner.pack(fill="x", padx=24, pady=(0, 12))

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=24, pady=(0, 18))

        self._build_login_tab()
        self._build_register_tab()
        self._build_instructor_tab()
        self._build_student_tab()
        self._build_session_tab()

    def set_status(self, message: str, ok: bool = True):
        self.status_var.set(message)
        if ok:
            self.status_banner.configure(bg="#dcfce7", fg="#166534")
        else:
            self.status_banner.configure(bg="#fee2e2", fg="#991b1b")

    def _headers(self):
        return {"Authorization": f"Bearer {self.token}"} if self.token else {}

    def _req(self, method: str, path: str, payload=None):
        try:
            res = requests.request(
                method,
                f"{API_BASE}{path}",
                json=payload,
                headers=self._headers(),
                timeout=8,
            )
            content_type = res.headers.get("Content-Type", "")
            if "application/json" in content_type:
                data = res.json()
            else:
                data = {"message": f"Server returned status {res.status_code}."}
            return res.status_code, data
        except requests.exceptions.ConnectionError:
            return 0, {"message": "Server offline. Start src/app.py on port 5050 first."}
        except Exception as exc:
            return 0, {"message": str(exc)}

    def _build_login_tab(self):
        tab = ttk.Frame(self.notebook, padding=22)
        self.notebook.add(tab, text="Sign In")

        ttk.Label(tab, text="Email or Username").pack(anchor="w", pady=(4, 4))
        self.login_user = ttk.Entry(tab, font=("Segoe UI", 10))
        self.login_user.insert(0, "instructor")
        self.login_user.pack(fill="x", pady=(0, 12))

        ttk.Label(tab, text="Password").pack(anchor="w", pady=(0, 4))
        self.login_pass = ttk.Entry(tab, show="*", font=("Segoe UI", 10))
        self.login_pass.insert(0, "pass123")
        self.login_pass.pack(fill="x", pady=(0, 18))

        ttk.Button(tab, text="Sign In", command=self.do_login).pack(fill="x")

    def _build_register_tab(self):
        tab = ttk.Frame(self.notebook, padding=22)
        self.notebook.add(tab, text="Create Account")

        ttk.Label(tab, text="Full Name").pack(anchor="w", pady=(0, 3))
        self.reg_name = ttk.Entry(tab, font=("Segoe UI", 10))
        self.reg_name.pack(fill="x", pady=(0, 10))

        ttk.Label(tab, text="Email or Username").pack(anchor="w", pady=(0, 3))
        self.reg_user = ttk.Entry(tab, font=("Segoe UI", 10))
        self.reg_user.pack(fill="x", pady=(0, 10))

        ttk.Label(tab, text="Password").pack(anchor="w", pady=(0, 3))
        self.reg_pass = ttk.Entry(tab, show="*", font=("Segoe UI", 10))
        self.reg_pass.pack(fill="x", pady=(0, 10))

        ttk.Label(tab, text="Account Role").pack(anchor="w", pady=(0, 3))
        self.reg_role = ttk.Combobox(tab, values=["student", "instructor"], state="readonly", font=("Segoe UI", 10))
        self.reg_role.set("student")
        self.reg_role.pack(fill="x", pady=(0, 16))

        ttk.Button(tab, text="Create Account", command=self.do_register).pack(fill="x")

    def _build_instructor_tab(self):
        tab = ttk.Frame(self.notebook, padding=14)
        self.notebook.add(tab, text="Instructor Studio")

        # Section 1: Question Bank
        ttk.Label(tab, text="1. Add Question to Question Bank", font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(0, 4))

        top_q = ttk.Frame(tab)
        top_q.pack(fill="x", pady=(0, 6))
        ttk.Label(top_q, text="Tag:").pack(side="left")
        self.tag_entry = ttk.Entry(top_q, width=16, font=("Segoe UI", 10))
        self.tag_entry.insert(0, "python")
        self.tag_entry.pack(side="left", padx=(6, 6))
        ttk.Button(top_q, text="Save Tag", command=self.create_tag).pack(side="left", padx=(0, 14))

        ttk.Label(top_q, text="Answer:").pack(side="left")
        self.q_ans = ttk.Entry(top_q, width=14, font=("Segoe UI", 10))
        self.q_ans.insert(0, "4")
        self.q_ans.pack(side="left", padx=(6, 10))

        ttk.Label(top_q, text="Pts:").pack(side="left")
        self.q_pts = ttk.Entry(top_q, width=5, font=("Segoe UI", 10))
        self.q_pts.insert(0, "5")
        self.q_pts.pack(side="left", padx=(4, 0))

        self.q_prompt = ttk.Entry(tab, font=("Segoe UI", 10))
        self.q_prompt.insert(0, "2 + 2 = ?")
        self.q_prompt.pack(fill="x", pady=(0, 6))

        q_btns = ttk.Frame(tab)
        q_btns.pack(fill="x", pady=(0, 12))
        ttk.Button(q_btns, text="Save Question", command=self.add_question).pack(side="left", expand=True, fill="x", padx=(0, 4))
        ttk.Button(q_btns, text="Review Question Bank", command=self.list_questions).pack(side="left", expand=True, fill="x", padx=(4, 0))

        # Section 2: Create & Manage Quizzes
        ttk.Label(tab, text="2. Create & Manage Quizzes", font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(2, 4))

        create_row = ttk.Frame(tab)
        create_row.pack(fill="x", pady=(0, 8))
        ttk.Label(create_row, text="New Title:").pack(side="left")
        self.quiz_title = ttk.Entry(create_row, font=("Segoe UI", 10))
        self.quiz_title.insert(0, "Quiz 1")
        self.quiz_title.pack(side="left", expand=True, fill="x", padx=(6, 8))
        ttk.Button(create_row, text="Create Quiz", command=self.create_quiz).pack(side="left", padx=(0, 4))
        ttk.Button(create_row, text="Refresh List", command=self.refresh_quizzes).pack(side="left")

        # Live Quiz Table
        cols = ("id", "title", "status", "qcount")
        self.quiz_tree = ttk.Treeview(tab, columns=cols, show="headings", height=5)
        self.quiz_tree.heading("id", text="Quiz ID")
        self.quiz_tree.heading("title", text="Title")
        self.quiz_tree.heading("status", text="Status")
        self.quiz_tree.heading("qcount", text="Questions")
        self.quiz_tree.column("id", width=70, anchor="center")
        self.quiz_tree.column("title", width=280, anchor="w")
        self.quiz_tree.column("status", width=110, anchor="center")
        self.quiz_tree.column("qcount", width=90, anchor="center")
        self.quiz_tree.pack(fill="x", pady=(0, 8))
        self.quiz_tree.bind("<<TreeviewSelect>>", self._on_select_quiz_row)

        # Controls for Selected Quiz ID
        ctrl_row = ttk.Frame(tab)
        ctrl_row.pack(fill="x")
        ttk.Label(ctrl_row, text="Selected Quiz ID:").pack(side="left")
        self.selected_quiz_id = ttk.Entry(ctrl_row, width=6, font=("Segoe UI", 10))
        self.selected_quiz_id.insert(0, "1")
        self.selected_quiz_id.pack(side="left", padx=(4, 10))

        ttk.Label(ctrl_row, text="Question ID:").pack(side="left")
        self.attach_q_id = ttk.Entry(ctrl_row, width=6, font=("Segoe UI", 10))
        self.attach_q_id.insert(0, "1")
        self.attach_q_id.pack(side="left", padx=(4, 8))

        ttk.Button(ctrl_row, text="Attach Q", command=self.attach_selected_question).pack(side="left", padx=(0, 4))
        ttk.Button(ctrl_row, text="Publish", command=self.publish_selected_quiz).pack(side="left", padx=(0, 4))
        ttk.Button(ctrl_row, text="Delete Quiz", command=self.delete_selected_quiz).pack(side="left")

    def _build_student_tab(self):
        tab = ttk.Frame(self.notebook, padding=18)
        self.notebook.add(tab, text="Take Quiz")

        top_row = ttk.Frame(tab)
        top_row.pack(fill="x", pady=(0, 12))
        ttk.Label(top_row, text="Choose Quiz:").pack(side="left")
        self.quiz_picker = ttk.Combobox(top_row, state="readonly", width=34, font=("Segoe UI", 10))
        self.quiz_picker.pack(side="left", padx=(8, 6))
        ttk.Button(top_row, text="Refresh", command=self.refresh_quizzes).pack(side="left", padx=(0, 6))
        ttk.Button(top_row, text="Start Quiz", command=self.start_quiz_clean).pack(side="left", expand=True, fill="x")

        # Question Card
        card = ttk.Frame(tab, style="Card.TFrame", padding=16)
        card.pack(fill="x", pady=(0, 12))

        self.quiz_header_var = tk.StringVar(value="No quiz started yet")
        ttk.Label(card, textvariable=self.quiz_header_var, style="Card.TLabel", font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(0, 6))

        self.question_display_var = tk.StringVar(value='Select a published quiz above and click "Start Quiz".')
        ttk.Label(card, textvariable=self.question_display_var, style="Card.TLabel", wraplength=600).pack(anchor="w")

        ttk.Label(tab, text="Your Answer").pack(anchor="w", pady=(0, 4))
        self.stu_answer_entry = ttk.Entry(tab, font=("Segoe UI", 11))
        self.stu_answer_entry.pack(fill="x", pady=(0, 12))

        nav_row = ttk.Frame(tab)
        nav_row.pack(fill="x")
        ttk.Button(nav_row, text="← Previous", command=self.prev_question).pack(side="left", padx=(0, 6))
        ttk.Button(nav_row, text="Next →", command=self.next_question).pack(side="left", padx=(0, 12))
        ttk.Button(nav_row, text="Submit Quiz", command=self.submit_quiz_clean).pack(side="right", expand=True, fill="x")

    def _build_session_tab(self):
        tab = ttk.Frame(self.notebook, padding=20)
        self.notebook.add(tab, text="Account")

        self.session_info = tk.StringVar(value="Not signed in")
        ttk.Label(tab, textvariable=self.session_info, font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(8, 14))
        ttk.Button(tab, text="Check Session Status", command=self.check_me).pack(fill="x", pady=(0, 8))
        ttk.Button(tab, text="Sign Out", command=self.do_logout).pack(fill="x")

    def _on_select_quiz_row(self, _event=None):
        sel = self.quiz_tree.selection()
        if not sel:
            return
        vals = self.quiz_tree.item(sel[0], "values")
        if vals:
            self.selected_quiz_id.delete(0, tk.END)
            self.selected_quiz_id.insert(0, str(vals[0]))

    def refresh_quizzes(self):
        if not self.token:
            return
        code, data = self._req("GET", "/quizzes")
        if code != 200:
            return
        quizzes = data.get("quizzes", [])

        # Update Instructor table
        for item in self.quiz_tree.get_children():
            self.quiz_tree.delete(item)
        picker_items = []
        for q in quizzes:
            self.quiz_tree.insert("", "end", values=(q["id"], q["title"], q["status"].capitalize(), q["question_count"]))
            picker_items.append(f"#{q['id']} - {q['title']} ({q['status']})")

        # Update Student dropdown
        self.quiz_picker["values"] = picker_items
        if picker_items:
            published = [p for p in picker_items if "(published)" in p]
            self.quiz_picker.set(published[0] if published else picker_items[0])

    def _sync_user_ui(self, user: dict):
        self.current_user = user
        uname = user.get("username", "User")
        role = user.get("role", "student")
        self.user_badge.configure(text=f"Signed in as {uname}  •  {role.capitalize()}")
        self.session_info.set(f"Active Account: {uname} ({role.capitalize()})")
        self.refresh_quizzes()
        if role == "instructor":
            self.notebook.select(2)
        else:
            self.notebook.select(3)

    def do_login(self):
        code, data = self._req("POST", "/auth/login", {
            "username": self.login_user.get().strip(),
            "password": self.login_pass.get(),
        })
        if code == 200:
            self.token = data.get("token", "")
            user = data.get("user", {})
            self._sync_user_ui(user)
            self.set_status(f"Welcome back, {user.get('username')}!", ok=True)
        else:
            self.set_status(data.get("message", "Invalid email/username or password."), ok=False)

    def do_register(self):
        code, data = self._req("POST", "/auth/register", {
            "name": self.reg_name.get().strip(),
            "username": self.reg_user.get().strip(),
            "password": self.reg_pass.get(),
            "role": self.reg_role.get(),
        })
        if code == 201:
            self.token = data.get("token", "")
            user = data.get("user", {})
            self._sync_user_ui(user)
            self.set_status(f"Account created! Signed in as {user.get('username')}.", ok=True)
        else:
            self.set_status(data.get("message", "Could not create account."), ok=False)

    def check_me(self):
        code, data = self._req("GET", "/auth/me")
        if code == 200:
            u = data.get("user", {})
            self.set_status(f"Session active for {u.get('username')} ({u.get('role')}).", ok=True)
        else:
            self.set_status(data.get("message", "You are not signed in."), ok=False)

    def do_logout(self):
        self.token = ""
        self.current_user = None
        self.active_attempt_id = None
        self.user_badge.configure(text="Not signed in")
        self.session_info.set("Not signed in")
        self.notebook.select(0)
        self.set_status("Signed out successfully.", ok=True)

    def create_tag(self):
        code, data = self._req("POST", "/tags", {"name": self.tag_entry.get().strip()})
        if code == 201:
            self.set_status(f"Tag '{data.get('name')}' added.", ok=True)
        else:
            self.set_status(data.get("message", "Could not add tag."), ok=False)

    def add_question(self):
        tag_name = self.tag_entry.get().strip() or "general"
        try:
            pts = int(self.q_pts.get().strip() or 5)
        except ValueError:
            self.set_status("Points must be a valid number.", ok=False)
            return

        code, data = self._req("POST", "/questions", {
            "tag": tag_name,
            "prompt": self.q_prompt.get().strip(),
            "q_type": "mcq",
            "correct_answer": self.q_ans.get().strip(),
            "points": pts,
        })
        if code == 201:
            self.attach_q_id.delete(0, tk.END)
            self.attach_q_id.insert(0, str(data.get("id")))
            self.set_status(
                f"Saved Question #{data.get('id')} [{data.get('tag')}]: \"{data.get('prompt')}\" ({data.get('points')} pts)",
                ok=True,
            )
        else:
            self.set_status(data.get("message", "Could not save question."), ok=False)

    def list_questions(self):
        code, data = self._req("GET", "/questions")
        if code != 200:
            self.set_status(data.get("message", "Could not load questions."), ok=False)
            return

        qs = data.get("questions", [])
        self.set_status(f"Reviewing {len(qs)} question(s) in the Question Bank.", ok=True)

        win = tk.Toplevel(self)
        win.title("Review Question Bank")
        win.geometry("680x400")
        win.configure(bg="#f8fafc")

        ttk.Label(win, text=f"Question Bank Review ({len(qs)} Questions)", font=("Segoe UI", 13, "bold")).pack(pady=(14, 10))

        cols = ("id", "tag", "prompt", "answer", "points")
        tree = ttk.Treeview(win, columns=cols, show="headings", height=12)
        tree.heading("id", text="#")
        tree.heading("tag", text="Tag")
        tree.heading("prompt", text="Question")
        tree.heading("answer", text="Correct Answer")
        tree.heading("points", text="Points")

        tree.column("id", width=45, anchor="center")
        tree.column("tag", width=100, anchor="center")
        tree.column("prompt", width=290, anchor="w")
        tree.column("answer", width=130, anchor="center")
        tree.column("points", width=65, anchor="center")

        for q in qs:
            tree.insert("", "end", values=(
                q.get("id"),
                q.get("tag", "general"),
                q.get("prompt"),
                q.get("correct_answer"),
                q.get("points"),
            ))
        tree.pack(fill="both", expand=True, padx=18, pady=(0, 16))

    def create_quiz(self):
        code, data = self._req("POST", "/quizzes", {"title": self.quiz_title.get().strip()})
        if code == 201:
            qid = data.get("id")
            self.selected_quiz_id.delete(0, tk.END)
            self.selected_quiz_id.insert(0, str(qid))
            self.refresh_quizzes()
            self.set_status(f"Quiz #{qid} '{data.get('title')}' created (Draft).", ok=True)
        else:
            self.set_status(data.get("message", "Could not create quiz."), ok=False)

    def attach_selected_question(self):
        try:
            qid = int(self.selected_quiz_id.get().strip())
            question_id = int(self.attach_q_id.get().strip())
        except ValueError:
            self.set_status("Quiz ID and Question ID must be numbers.", ok=False)
            return

        code, data = self._req("POST", f"/quizzes/{qid}/questions", {"question_id": question_id})
        if code == 201:
            self.refresh_quizzes()
            self.set_status(data.get("message", "Question attached."), ok=True)
        else:
            self.set_status(data.get("message", "Could not attach question."), ok=False)

    def publish_selected_quiz(self):
        try:
            qid = int(self.selected_quiz_id.get().strip())
        except ValueError:
            self.set_status("Enter a valid Quiz ID.", ok=False)
            return

        self._req("PATCH", f"/quizzes/{qid}/schedule", {
            "start_at": "2026-01-01T00:00:00",
            "end_at": "2027-01-01T00:00:00",
            "duration_minutes": 30,
        })
        code, data = self._req("PATCH", f"/quizzes/{qid}/publish")
        if code == 200:
            self.refresh_quizzes()
            self.set_status(data.get("message", f"Quiz #{qid} published!"), ok=True)
        else:
            self.set_status(data.get("message", "Could not publish quiz."), ok=False)

    def delete_selected_quiz(self):
        try:
            qid = int(self.selected_quiz_id.get().strip())
        except ValueError:
            self.set_status("Enter a valid Quiz ID to delete.", ok=False)
            return

        code, data = self._req("DELETE", f"/quizzes/{qid}")
        if code == 200:
            self.refresh_quizzes()
            self.set_status(data.get("message", f"Quiz #{qid} deleted."), ok=True)
        else:
            self.set_status(data.get("message", "Could not delete quiz."), ok=False)

    def _render_current_question(self):
        if not self.loaded_questions:
            return
        total = len(self.loaded_questions)
        q = self.loaded_questions[self.current_q_index]
        self.quiz_header_var.set(f"Question {self.current_q_index + 1} of {total}  •  {q.get('points', 5)} Points")
        self.question_display_var.set(q.get("prompt", ""))
        self.stu_answer_entry.delete(0, tk.END)
        saved = self.user_answers.get(str(q["id"]), "")
        if saved:
            self.stu_answer_entry.insert(0, saved)

    def _save_current_answer(self):
        if not self.loaded_questions:
            return
        q = self.loaded_questions[self.current_q_index]
        self.user_answers[str(q["id"])] = self.stu_answer_entry.get().strip()

    def prev_question(self):
        if not self.loaded_questions:
            return
        self._save_current_answer()
        if self.current_q_index > 0:
            self.current_q_index -= 1
            self._render_current_question()

    def next_question(self):
        if not self.loaded_questions:
            return
        self._save_current_answer()
        if self.current_q_index < len(self.loaded_questions) - 1:
            self.current_q_index += 1
            self._render_current_question()

    def start_quiz_clean(self):
        if not self.token:
            self.set_status("You are not logged in. Please sign in first.", ok=False)
            return

        choice = self.quiz_picker.get().strip()
        if not choice.startswith("#"):
            self.refresh_quizzes()
            choice = self.quiz_picker.get().strip()
        if not choice.startswith("#"):
            self.set_status("No quizzes available yet. Create and publish one in Instructor Studio.", ok=False)
            return

        qid = int(choice.split(" ")[0].replace("#", ""))
        code, data = self._req("POST", f"/quizzes/{qid}/attempts")
        if code not in (200, 201):
            self.set_status(data.get("message", "Could not start quiz."), ok=False)
            return

        att = data.get("attempt", data)
        self.active_attempt_id = att.get("id", 1)
        self.loaded_questions = data.get("questions", [])
        self.current_q_index = 0
        self.user_answers = {}
        self._render_current_question()
        self.set_status(f"Started '{data.get('quiz_title', f'Quiz #{qid}')}' ({len(self.loaded_questions)} question(s)).", ok=True)

    def submit_quiz_clean(self):
        if not self.active_attempt_id:
            self.set_status('Click "Start Quiz" first.', ok=False)
            return

        self._save_current_answer()
        code, data = self._req("POST", f"/attempts/{self.active_attempt_id}/submit", {"answers": self.user_answers})
        if code == 200:
            score = data.get("score", 0)
            total = data.get("max_score", 0)
            self.set_status(f"Quiz Submitted! Final Score: {score} / {total}", ok=True)
            messagebox.showinfo("Quiz Complete", f"Your quiz has been graded.\n\nScore: {score} / {total}")
            self.active_attempt_id = None
        else:
            self.set_status(data.get("message", "Could not submit quiz."), ok=False)


if __name__ == "__main__":
    app = QuizAppGUI()
    app.mainloop()