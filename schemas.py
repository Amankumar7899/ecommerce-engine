from marshmallow import fields, validate, validates, ValidationError
from flask_marshmallow import Marshmallow
from models import User, Product, CartItem, Order, OrderItem
from extensions import ma


class UserSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = User
        load_instance = True
        include_fk = True
        exclude = ("_password_hash", "cart_items", "orders")

    password = fields.String(load_only=True, required=True, validate=validate.Length(min=8))


class UserLoginSchema(ma.Schema):
    email = fields.Email(required=True)
    password = fields.String(required=True, load_only=True)


class ProductSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = Product
        load_instance = True
        include_fk = True
        exclude = ("cart_items", "order_items")


class CartItemSchema(ma.SQLAlchemyAutoSchema):
    product = fields.Nested(ProductSchema, only=("id", "name", "price", "inventory_count"))

    class Meta:
        model = CartItem
        load_instance = True
        include_fk = True
        exclude = ("user",)


class CartItemInputSchema(ma.Schema):
    product_id = fields.Integer(required=True)
    quantity = fields.Integer(required=True, validate=validate.Range(min=1))


class CartItemUpdateSchema(ma.Schema):
    quantity = fields.Integer(required=True, validate=validate.Range(min=1))


class OrderItemSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = OrderItem
        load_instance = True
        include_fk = True
        exclude = ("order", "product")


class OrderSchema(ma.SQLAlchemyAutoSchema):
    items = fields.List(fields.Nested(OrderItemSchema))

    class Meta:
        model = Order
        load_instance = True
        include_fk = True
        exclude = ("user",)


user_schema = UserSchema()
user_login_schema = UserLoginSchema()
product_schema = ProductSchema()
products_schema = ProductSchema(many=True)
cart_item_schema = CartItemSchema()
cart_items_schema = CartItemSchema(many=True)
cart_item_input_schema = CartItemInputSchema()
cart_item_update_schema = CartItemUpdateSchema()
order_schema = OrderSchema()
orders_schema = OrderSchema(many=True)
order_item_schema = OrderItemSchema()