from flask import Flask, jsonify
from src.flask_app.routes.auth_routes import auth_bp
from src.flask_app.views.auth_view import view_bp

def create_app():
    app = Flask(__name__)
    app.register_blueprint(auth_bp)
    app.register_blueprint(view_bp)

    @app.route("/")
    def home():
        return jsonify({"status": "ok", "app": "QuizApp Flask Backend"})

    return app

app = create_app()

if __name__ == "__main__":
    app.run(debug=True, port=5000)
