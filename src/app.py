"""Entry point: builds the app with the Application Factory and runs it.

    python src/app.py                        # development (default)
    FLASK_CONFIG=production python src/app.py
"""
import os

from quizapp import create_app

app = create_app(os.environ.get("FLASK_CONFIG", "development"))

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5050))
    app.run(host="127.0.0.1", port=port, debug=app.config["DEBUG"])
