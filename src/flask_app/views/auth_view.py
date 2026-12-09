from flask import Blueprint, render_template_string

view_bp = Blueprint("auth_view", __name__)

LOGIN_HTML = """
<!doctype html>
<html>
<head><title>QuizApp Login</title></head>
<body>
  <h2>QuizApp Sign In / Register</h2>
  <p id="status">Ready</p>
  <div>
    <h3>Login</h3>
    <input id="login-email" type="email" placeholder="Email" />
    <input id="login-password" type="password" placeholder="Password" />
    <button onclick="doLogin()">Login</button>
  </div>
  <div>
    <h3>Register</h3>
    <input id="reg-name" type="text" placeholder="Full Name" />
    <input id="reg-email" type="email" placeholder="Email" />
    <input id="reg-password" type="password" placeholder="Password" />
    <select id="reg-role">
      <option value="student">student</option>
      <option value="instructor">instructor</option>
    </select>
    <button onclick="doRegister()">Register</button>
  </div>
  <pre id="output"></pre>
  <script>
    async function doLogin() {
      const email = document.getElementById("login-email").value;
      const password = document.getElementById("login-password").value;
      const res = await fetch("/api/auth/login", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({email, password})
      });
      const data = await res.json();
      document.getElementById("status").textContent = "Status: " + res.status;
      document.getElementById("output").textContent = JSON.stringify(data, null, 2);
      if (res.ok && data.token) {
        localStorage.setItem("token", data.token);
      }
    }
    async function doRegister() {
      const full_name = document.getElementById("reg-name").value;
      const email = document.getElementById("reg-email").value;
      const password = document.getElementById("reg-password").value;
      const role = document.getElementById("reg-role").value;
      const res = await fetch("/api/auth/register", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({full_name, email, password, role})
      });
      const data = await res.json();
      document.getElementById("status").textContent = "Status: " + res.status;
      document.getElementById("output").textContent = JSON.stringify(data, null, 2);
      if (res.ok && data.token) {
        localStorage.setItem("token", data.token);
      }
    }
  </script>
</body>
</html>
"""

@view_bp.route("/login", methods=["GET"])
def login_page():
    return render_template_string(LOGIN_HTML)
