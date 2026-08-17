from flask import Blueprint, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from sqlalchemy import desc

from extensions import db
from models import Order
from schemas import order_schema, orders_schema
from utils import success_response, error_response


orders_bp = Blueprint("orders", __name__, url_prefix="/api/orders")


@orders_bp.route("", methods=["GET"])
@jwt_required()
def list_orders():
    user_id = get_jwt_identity()
    page = request.args.get("page", 1, type=int)
    per_page = min(request.args.get("per_page", 20, type=int), 100)

    pagination = Order.query.filter_by(user_id=user_id).order_by(desc(Order.created_at)).paginate(
        page=page, per_page=per_page, error_out=False
    )

    return success_response(
        data={
            "items": orders_schema.dump(pagination.items),
            "pagination": {
                "page": pagination.page,
                "per_page": pagination.per_page,
                "total": pagination.total,
                "pages": pagination.pages,
            },
        }
    )


@orders_bp.route("/<int:order_id>", methods=["GET"])
@jwt_required()
def get_order(order_id):
    user_id = get_jwt_identity()
    order = Order.query.filter_by(id=order_id, user_id=user_id).first()
    if not order:
        return error_response("Order not found", status=404, code="NOT_FOUND")

    return success_response(data=order_schema.dump(order))