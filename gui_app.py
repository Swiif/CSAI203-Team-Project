import tkinter as tk
from tkinter import messagebox, ttk
import requests

API = "http://127.0.0.1:5000"

class App:
    def __init__(self, root):
        self.root = root
        self.root.title("QuizApp GUI")
        self.root.geometry("440x390")
        self.token = None
        self.status = tk.StringVar(value="Ready")
        self.me_text = tk.StringVar(value="Not logged in")

        tk.Label(root, text="QuizApp", font=("Segoe UI", 16, "bold")).pack(pady=(10, 2))
        tk.Label(root, textvariable=self.status).pack(pady=(0, 6))

        nb = ttk.Notebook(root)
        nb.pack(fill="both", expand=True, padx=12, pady=6)
        t1 = ttk.Frame(nb, padding=12)
        t2 = ttk.Frame(nb, padding=12)
        t3 = ttk.Frame(nb, padding=12)
        nb.add(t1, text="Login")
        nb.add(t2, text="Register")
        nb.add(t3, text="Session")

        tk.Label(t1, text="Email").pack(anchor="w")
        self.le = tk.Entry(t1)
        self.le.pack(fill="x", pady=(0, 6))
        tk.Label(t1, text="Password").pack(anchor="w")
        self.lp = tk.Entry(t1, show="*")
        self.lp.pack(fill="x", pady=(0, 10))
        tk.Button(t1, text="Login", command=self.login).pack(fill="x")

        tk.Label(t2, text="Full Name").pack(anchor="w")
        self.rn = tk.Entry(t2)
        self.rn.pack(fill="x", pady=(0, 4))
        tk.Label(t2, text="Email").pack(anchor="w")
        self.re = tk.Entry(t2)
        self.re.pack(fill="x", pady=(0, 4))
        tk.Label(t2, text="Password").pack(anchor="w")
        self.rp = tk.Entry(t2, show="*")
        self.rp.pack(fill="x", pady=(0, 4))
        tk.Label(t2, text="Role").pack(anchor="w")
        self.rr = ttk.Combobox(t2, values=["student", "instructor"], state="readonly")
        self.rr.set("student")
        self.rr.pack(fill="x", pady=(0, 8))
        tk.Button(t2, text="Register", command=self.register).pack(fill="x")

        tk.Label(t3, textvariable=self.me_text, justify="left", wraplength=380).pack(anchor="w", pady=(0, 10))
        tk.Button(t3, text="Check /api/auth/me", command=self.check_me).pack(fill="x", pady=(0, 6))
        tk.Button(t3, text="Logout", command=self.logout).pack(fill="x")

    def login(self):
        try:
            r = requests.post(f"{API}/api/auth/login", json={"email": self.le.get().strip(), "password": self.lp.get()}, timeout=10)
            d = r.json() if r.content else {}
            if r.status_code == 200 and d.get("token"):
                self.token = d["token"]
                self.status.set("Logged in!")
                self.check_me()
                messagebox.showinfo("Success", "Logged in.")
            else:
                self.status.set(d.get("message", f"Error {r.status_code}"))
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def register(self):
        try:
            r = requests.post(f"{API}/api/auth/register", json={"full_name": self.rn.get().strip(), "email": self.re.get().strip(), "password": self.rp.get(), "role": self.rr.get()}, timeout=10)
            d = r.json() if r.content else {}
            if r.status_code in (200, 201):
                if d.get("token"):
                    self.token = d["token"]
                self.status.set("Registered!")
                messagebox.showinfo("Success", "Account registered.")
            else:
                self.status.set(d.get("message", f"Error {r.status_code}"))
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def check_me(self):
        if not self.token:
            messagebox.showwarning("No Token", "Log in first.")
            return
        try:
            r = requests.get(f"{API}/api/auth/me", headers={"Authorization": f"Bearer {self.token}"}, timeout=10)
            d = r.json() if r.content else {}
            if r.status_code == 200:
                self.me_text.set(str(d.get("user", d)))
                self.status.set("Session verified")
            else:
                self.status.set(d.get("message", f"Error {r.status_code}"))
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def logout(self):
        self.token = None
        self.me_text.set("Not logged in")
        self.status.set("Logged out")

if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()