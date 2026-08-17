from flask import Blueprint

shop_bp = Blueprint("shop", __name__, url_prefix="/api/shop")

from routes import shop  # noqa: F401,E402