"""Authoritative column, type, nullability and grain contracts for Olist v2."""

import pyarrow as pa
import pyarrow.compute as pc

TEXT = pa.string()
INTEGER = pa.int64()
MONEY = pa.decimal128(16, 2)
TIME = pa.timestamp("s")
FLOAT = pa.float64()

# A question mark marks a nullable field. Dimensions with repeated source keys
# (reviews and geolocation) intentionally declare no primary key.
CONTRACTS = {
    "customers": (
        "customer_id customer_unique_id customer_zip_code_prefix customer_city customer_state",
        {},
    ),
    "geolocation": (
        "geolocation_zip_code_prefix geolocation_lat geolocation_lng geolocation_city geolocation_state",
        {FLOAT: "geolocation_lat geolocation_lng"},
    ),
    "order_items": (
        "order_id order_item_id product_id seller_id shipping_limit_date price freight_value",
        {INTEGER: "order_item_id", TIME: "shipping_limit_date", MONEY: "price freight_value"},
    ),
    "order_payments": (
        "order_id payment_sequential payment_type payment_installments payment_value",
        {INTEGER: "payment_sequential payment_installments", MONEY: "payment_value"},
    ),
    "order_reviews": (
        "review_id order_id review_score review_comment_title? review_comment_message? "
        "review_creation_date review_answer_timestamp",
        {INTEGER: "review_score", TIME: "review_creation_date review_answer_timestamp"},
    ),
    "orders": (
        "order_id customer_id order_status order_purchase_timestamp order_approved_at? "
        "order_delivered_carrier_date? order_delivered_customer_date? order_estimated_delivery_date",
        {
            TIME: "order_purchase_timestamp order_approved_at order_delivered_carrier_date "
            "order_delivered_customer_date order_estimated_delivery_date"
        },
    ),
    "products": (
        "product_id product_category_name? product_name_lenght? product_description_lenght? "
        "product_photos_qty? product_weight_g? product_length_cm? product_height_cm? product_width_cm?",
        {
            INTEGER: "product_name_lenght product_description_lenght product_photos_qty product_weight_g "
            "product_length_cm product_height_cm product_width_cm"
        },
    ),
    "sellers": ("seller_id seller_zip_code_prefix seller_city seller_state", {}),
    "category_translation": ("product_category_name product_category_name_english", {}),
}

PRIMARY_KEYS = {
    "customers": ["customer_id"],
    "order_items": ["order_id", "order_item_id"],
    "order_payments": ["order_id", "payment_sequential"],
    "orders": ["order_id"],
    "products": ["product_id"],
    "sellers": ["seller_id"],
    "category_translation": ["product_category_name"],
}


def source_name(name: str) -> str:
    if name == "category_translation":
        return "product_category_name_translation.csv"
    return f"olist_{name}_dataset.csv"


def schema_for(name: str) -> pa.Schema:
    columns, types = CONTRACTS[name]
    by_column = {column: dtype for dtype, names in types.items() for column in names.split()}
    return pa.schema(
        [
            pa.field(
                column.removesuffix("?"),
                by_column.get(column.removesuffix("?"), TEXT),
                nullable=column.endswith("?"),
            )
            for column in columns.split()
        ]
    )


def validate_schema(name: str, raw: pa.Table) -> pa.Table:
    schema = schema_for(name)
    if set(raw.column_names) != set(schema.names) or len(raw.column_names) != len(schema):
        missing = sorted(set(schema.names) - set(raw.column_names))
        extra = sorted(set(raw.column_names) - set(schema.names))
        raise ValueError(
            f"{name}: colunas ausentes={missing}, extras={extra} ou cabeçalho duplicado."
        )

    columns = []
    for field in schema:
        values = raw[field.name]
        if values.null_count and not field.nullable:
            raise ValueError(
                f"{name}.{field.name}: {values.null_count} nulos em campo obrigatório."
            )
        if field.type != TEXT:
            if field.type == TIME:
                pattern = r"^[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}$"
            elif field.type == MONEY:
                pattern = r"^-?[0-9]+(\.[0-9]{1,2})?$"
            elif field.type == INTEGER:
                pattern = r"^-?[0-9]+(\.0+)?$" if name == "products" else r"^-?[0-9]+$"
            else:
                pattern = r"^-?[0-9]+(\.[0-9]+)?([eE][+-]?[0-9]+)?$"
            valid = pc.match_substring_regex(values, pattern)
            if field.type == TIME:
                valid = pc.and_(valid, pc.invert(pc.starts_with(values, "0000-")))
            if pc.any(pc.invert(valid)).as_py():
                count = pc.sum(pc.invert(valid)).as_py()
                raise ValueError(
                    f"{name}.{field.name}: {count} valores incompatíveis com {field.type}."
                )
            if field.type == INTEGER and name == "products":
                values = pc.replace_substring_regex(values, r"\.0+$", "")
            try:
                values = pc.cast(values, field.type, safe=True)
            except pa.ArrowInvalid:
                # Arrow errors can include the source value. Keep logs structural.
                raise ValueError(
                    f"{name}.{field.name}: conversão inválida para {field.type}."
                ) from None
            if field.type == FLOAT and pc.any(pc.invert(pc.is_finite(values))).as_py():
                raise ValueError(f"{name}.{field.name}: coordenada não finita.")
        columns.append(values)
    return pa.Table.from_arrays(columns, schema=schema)
