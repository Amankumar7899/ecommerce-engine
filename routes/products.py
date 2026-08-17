from flask import Blueprint, request
from sqlalchemy import desc

from extensions import db
from models import Product
from schemas import product_schema, products_schema
from utils import success_response, error_response


products_bp = Blueprint("products", __name__, url_prefix="/api/products")


@products_bp.route("", methods=["GET"])
def list_products():
    page = request.args.get("page", 1, type=int)
    per_page = min(request.args.get("per_page", 20, type=int), 100)

    pagination = Product.query.order_by(desc(Product.created_at)).paginate(
        page=page, per_page=per_page, error_out=False
    )

    return success_response(
        data={
            "items": products_schema.dump(pagination.items),
            "pagination": {
                "page": pagination.page,
                "per_page": pagination.per_page,
                "total": pagination.total,
                "pages": pagination.pages,
            },
        }
    )


@products_bp.route("/<int:product_id>", methods=["GET"])
def get_product(product_id):
    product = Product.query.get(product_id)
    if not product:
        return error_response("Product not found", status=404, code="NOT_FOUND")

    return success_response(data=product_schema.dump(product))