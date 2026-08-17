from decimal import Decimal
from flask import Blueprint, request, g
from flask_jwt_extended import jwt_required, get_jwt_identity
from sqlalchemy.exc import IntegrityError, OperationalError

from extensions import db
from models import Product, CartItem, Order, OrderItem
from schemas import (
    cart_items_schema,
    cart_item_schema,
    cart_item_input_schema,
    cart_item_update_schema,
    order_schema,
)
from utils import (
    success_response,
    error_response,
    validation_error_response,
)

# Initialize the blueprint here
shop_bp = Blueprint("shop", __name__)


@shop_bp.route("/cart", methods=["GET"])
@jwt_required()
def get_cart():
    user_id = get_jwt_identity()
    cart_items = CartItem.query.filter_by(user_id=user_id).all()
    return success_response(data=cart_items_schema.dump(cart_items))


@shop_bp.route("/cart/items", methods=["POST"])
@jwt_required()
def add_to_cart():
    user_id = get_jwt_identity()
    json_data = request.get_json()
    if not json_data:
        return error_response("Request body must be JSON", status=400, code="INVALID_JSON")

    errors = cart_item_input_schema.validate(json_data)
    if errors:
        return validation_error_response(errors)

    product_id = json_data["product_id"]
    quantity = json_data["quantity"]

    product = Product.query.get(product_id)
    if not product:
        return error_response("Product not found", status=404, code="NOT_FOUND")

    existing = CartItem.query.filter_by(user_id=user_id, product_id=product_id).first()
    if existing:
        existing.quantity += quantity
        db.session.commit()
        return success_response(data=cart_item_schema.dump(existing), status=200)

    cart_item = CartItem(user_id=user_id, product_id=product_id, quantity=quantity)
    db.session.add(cart_item)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return error_response("Failed to add item to cart", status=409, code="CONFLICT")

    return success_response(data=cart_item_schema.dump(cart_item), status=201)


@shop_bp.route("/cart/items/<int:product_id>", methods=["PATCH"])
@jwt_required()
def update_cart_item(product_id):
    user_id = get_jwt_identity()
    json_data = request.get_json()
    if not json_data:
        return error_response("Request body must be JSON", status=400, code="INVALID_JSON")

    errors = cart_item_update_schema.validate(json_data)
    if errors:
        return validation_error_response(errors)

    cart_item = CartItem.query.filter_by(user_id=user_id, product_id=product_id).first()
    if not cart_item:
        return error_response("Cart item not found", status=404, code="NOT_FOUND")

    cart_item.quantity = json_data["quantity"]
    db.session.commit()
    return success_response(data=cart_item_schema.dump(cart_item))


@shop_bp.route("/cart/items/<int:product_id>", methods=["DELETE"])
@jwt_required()
def remove_cart_item(product_id):
    user_id = get_jwt_identity()
    cart_item = CartItem.query.filter_by(user_id=user_id, product_id=product_id).first()
    if not cart_item:
        return error_response("Cart item not found", status=404, code="NOT_FOUND")

    db.session.delete(cart_item)
    db.session.commit()
    return success_response(message="Item removed from cart")


@shop_bp.route("/cart", methods=["DELETE"])
@jwt_required()
def clear_cart():
    user_id = get_jwt_identity()
    CartItem.query.filter_by(user_id=user_id).delete()
    db.session.commit()
    return success_response(message="Cart cleared")


@shop_bp.route("/checkout", methods=["POST"])
@jwt_required()
def checkout():
    user_id = get_jwt_identity()

    cart_items = CartItem.query.filter_by(user_id=user_id).all()
    if not cart_items:
        return error_response("Cart is empty", status=400, code="EMPTY_CART")

    product_ids = sorted(item.product_id for item in cart_items)

    try:
        with db.session.begin_nested():
            locked_products = {}
            for pid in product_ids:
                product = db.session.query(Product).with_for_update().filter(Product.id == pid).first()
                if not product:
                    return error_response(f"Product with id {pid} not found", status=404, code="NOT_FOUND")
                locked_products[pid] = product

            total = Decimal("0.00")
            order_items_data = []

            for cart_item in cart_items:
                product = locked_products[cart_item.product_id]
                requested_qty = cart_item.quantity

                if product.inventory_count < requested_qty:
                    return error_response(
                        f"Insufficient inventory for product '{product.name}' (requested {requested_qty}, available {product.inventory_count})",
                        status=409,
                        code="CONFLICT"
                    )

                product.inventory_count -= requested_qty
                product.version_id += 1

                line_total = product.price * requested_qty
                total += line_total

                order_items_data.append({
                    "product_id": product.id,
                    "product_name": product.name,
                    "quantity": requested_qty,
                    "unit_price": product.price,
                })

            order = Order(user_id=user_id, total_amount=total, status="completed")
            db.session.add(order)
            db.session.flush()

            for item_data in order_items_data:
                order_item = OrderItem(order_id=order.id, **item_data)
                db.session.add(order_item)

            CartItem.query.filter_by(user_id=user_id).delete()

        db.session.commit()

    except OperationalError as e:
        db.session.rollback()
        if "deadlock" in str(e).lower() or "lock" in str(e).lower():
            return error_response("Checkout failed due to concurrent modification. Please retry.", status=409, code="CONFLICT")
        return error_response("Database error during checkout", status=500, code="INTERNAL_ERROR")
    except IntegrityError:
        db.session.rollback()
        return error_response("Checkout failed due to data conflict. Please retry.", status=409, code="CONFLICT")
    except Exception:
        db.session.rollback()
        return error_response("An error occurred during checkout", status=500, code="INTERNAL_ERROR")

    order = Order.query.get(order.id)
    return success_response(data=order_schema.dump(order), status=201)