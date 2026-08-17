import os
from flask import Flask
from dotenv import load_dotenv

from extensions import db, jwt, ma
from utils import handle_http_exception, handle_generic_exception
from werkzeug.exceptions import HTTPException


def create_app(config_name=None):
    load_dotenv()

    app = Flask(__name__)

    app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv("DATABASE_URL")
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["JWT_SECRET_KEY"] = os.getenv("JWT_SECRET_KEY")
    app.config["JWT_ACCESS_TOKEN_EXPIRES"] = 3600
    app.config["JWT_REFRESH_TOKEN_EXPIRES"] = 2592000
    app.config["JWT_ERROR_MESSAGE_KEY"] = "error"

    if not app.config["SQLALCHEMY_DATABASE_URI"]:
        raise RuntimeError("DATABASE_URL environment variable is required")
    if not app.config["JWT_SECRET_KEY"]:
        raise RuntimeError("JWT_SECRET_KEY environment variable is required")

    db.init_app(app)
    jwt.init_app(app)
    ma.init_app(app)

    from routes import shop_bp
    app.register_blueprint(shop_bp)

    from routes.auth import auth_bp
    app.register_blueprint(auth_bp)

    from routes.products import products_bp
    app.register_blueprint(products_bp)

    from routes.orders import orders_bp
    app.register_blueprint(orders_bp)

    app.register_error_handler(HTTPException, handle_http_exception)
    app.register_error_handler(Exception, handle_generic_exception)

    @app.shell_context_processor
    def make_shell_context():
        from models import User, Product, CartItem, Order, OrderItem
        return {"db": db, "User": User, "Product": Product, "CartItem": CartItem, "Order": Order, "OrderItem": OrderItem}

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 5000)), debug=os.getenv("FLASK_ENV") == "development")