from flask import jsonify
from werkzeug.exceptions import HTTPException


def success_response(data=None, status=200, message=None):
    response = {"success": True}
    if message:
        response["message"] = message
    if data is not None:
        response["data"] = data
    return jsonify(response), status


def error_response(message, status=400, code=None, details=None):
    response = {"success": False, "error": message}
    if code:
        response["code"] = code
    if details:
        response["details"] = details
    return jsonify(response), status


def validation_error_response(errors):
    return error_response(
        "Validation failed",
        status=422,
        code="VALIDATION_ERROR",
        details=errors
    )


def handle_http_exception(e: HTTPException):
    return error_response(
        e.description,
        status=e.code,
        code=e.name.upper().replace(" ", "_")
    )


def handle_generic_exception(e):
    return error_response(
        "An internal server error occurred",
        status=500,
        code="INTERNAL_ERROR"
    )