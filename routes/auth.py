from flask import Blueprint, request
from flask_jwt_extended import (
    create_access_token,
    create_refresh_token,
    jwt_required,
    get_jwt_identity,
)
from sqlalchemy.exc import IntegrityError

from extensions import db
from models import User
from schemas import user_schema, user_login_schema
from utils import success_response, error_response, validation_error_response


auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.route("/register", methods=["POST"])
def register():
    json_data = request.get_json()
    if not json_data:
        return error_response("Request body must be JSON", status=400, code="INVALID_JSON")

    errors = user_schema.validate(json_data)
    if errors:
        return validation_error_response(errors)

    user = User(email=json_data["email"])
    user.set_password(json_data["password"])

    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return error_response("Email already registered", status=409, code="CONFLICT")

    access_token = create_access_token(identity=user.id)
    refresh_token = create_refresh_token(identity=user.id)

    return success_response(
        data={
            "access_token": access_token,
            "refresh_token": refresh_token,
            "user": user_schema.dump(user),
        },
        status=201,
    )


@auth_bp.route("/login", methods=["POST"])
def login():
    json_data = request.get_json()
    if not json_data:
        return error_response("Request body must be JSON", status=400, code="INVALID_JSON")

    errors = user_login_schema.validate(json_data)
    if errors:
        return validation_error_response(errors)

    user = User.query.filter_by(email=json_data["email"]).first()
    if not user or not user.check_password(json_data["password"]):
        return error_response("Invalid credentials", status=401, code="UNAUTHORIZED")

    access_token = create_access_token(identity=user.id)
    refresh_token = create_refresh_token(identity=user.id)

    return success_response(
        data={
            "access_token": access_token,
            "refresh_token": refresh_token,
            "user": user_schema.dump(user),
        }
    )


@auth_bp.route("/refresh", methods=["POST"])
@jwt_required(refresh=True)
def refresh():
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    if not user:
        return error_response("User not found", status=404, code="NOT_FOUND")

    access_token = create_access_token(identity=user.id)
    return success_response(data={"access_token": access_token})