import os
from flask import Flask
from flask_login import LoginManager
from models import db, User
from config import Config
from app.filters import boldify


login_manager = LoginManager()
login_manager.login_view = 'login'

def create_app():
    # 👇 specify template folder explicitly
    app = Flask(__name__, template_folder='templates',static_folder='static')
    app.config.from_object(Config)

    # Ensure folders exist
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    os.makedirs('instance', exist_ok=True)

    # Initialize extensions
    db.init_app(app)
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    # Register Jinja filters
    app.jinja_env.filters['boldify'] = boldify

    # Register routes
    from app.routes import register_routes
    register_routes(app)

    return app