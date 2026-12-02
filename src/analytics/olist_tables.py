"""Build order and item datasets at their validated grains from Processed Parquet."""

from pathlib import Path

import pandas as pd
import pyarrow as pa


def left_join(
    left: pd.DataFrame,
    right: pd.DataFrame,
    key: str,
    cardinality: str,
    audit: list[dict],
    name: str,
) -> pd.DataFrame:
    if right[key].isna().any():
        raise ValueError(f"{name}: chave nula no lado direito.")
    result = left.merge(right, on=key, how="left", validate=cardinality, indicator=True, sort=False)
    if len(result) != len(left):
        raise ValueError(f"{name}: junção alterou o grão.")
    audit.append(
        {
            "name": name,
            "key": key,
            "validate": cardinality,
            "left_rows": len(left),
            "right_rows": len(right),
            "output_rows": len(result),
            "unmatched_left_rows": int((result["_merge"] == "left_only").sum()),
        }
    )
    return result.drop(columns="_merge")


def select_reviews(reviews: pd.DataFrame, audit: list[dict]) -> pd.DataFrame:
    valid = reviews["review_score"].between(1, 5) & (
        reviews["review_answer_timestamp"] >= reviews["review_creation_date"]
    )
    eligible = reviews.loc[valid.fillna(False)].copy()
    eligible["source_row"] = range(len(eligible))
    selected = eligible.sort_values(
        ["order_id", "review_answer_timestamp", "review_creation_date", "review_id", "source_row"],
        ascending=[True, False, False, True, True],
    ).drop_duplicates("order_id")
    audit.append(
        {
            "name": "select_reviews_per_order",
            "input_rows": len(reviews),
            "invalid_rows": len(reviews) - len(eligible),
            "output_rows": len(selected),
            "extra_eligible_reviews": len(eligible) - len(selected),
            "orders_with_multiple_eligible_reviews": int(
                eligible.loc[eligible.duplicated("order_id", keep=False), "order_id"].nunique()
            ),
        }
    )
    return selected.drop(columns="source_row")


def orders_analytics(
    orders: pd.DataFrame,
    customers: pd.DataFrame,
    reviews: pd.DataFrame,
    audit: list[dict],
) -> pd.DataFrame:
    result = left_join(orders, customers, "customer_id", "one_to_one", audit, "orders_customers")
    reviews = select_reviews(reviews, audit)
    result = left_join(result, reviews, "order_id", "one_to_one", audit, "orders_reviews")
    actual = result["order_delivered_customer_date"]
    estimate = result["order_estimated_delivery_date"]
    purchase = result["order_purchase_timestamp"]
    result["logistics_eligible"] = (
        (
            (result["order_status"] == "delivered")
            & (actual >= purchase)
            & (estimate.dt.date >= purchase.dt.date)
        )
        .fillna(False)
        .astype("bool[pyarrow]")
    )
    result["review_eligible"] = result["review_score"].notna().astype("bool[pyarrow]")
    return result


def items_analytics(
    items: pd.DataFrame,
    products: pd.DataFrame,
    categories: pd.DataFrame,
    sellers: pd.DataFrame,
    audit: list[dict],
) -> pd.DataFrame:
    result = left_join(items, products, "product_id", "many_to_one", audit, "items_products")
    result = left_join(
        result, categories, "product_category_name", "many_to_one", audit, "items_categories"
    )
    result = left_join(result, sellers, "seller_id", "many_to_one", audit, "items_sellers")
    key_and_money = ["order_id", "order_item_id", "price", "freight_value"]
    if not result[key_and_money].equals(items[key_and_money].reset_index(drop=True)):
        raise ValueError("Items Analytics: chaves ou valores monetários divergentes após joins.")
    audit.append(
        {
            "name": "items_monetary_reconciliation",
            "rows_before": len(items),
            "rows_after": len(result),
            **{
                column: {"before": str(items[column].sum()), "after": str(result[column].sum())}
                for column in ("price", "freight_value")
            },
        }
    )
    result["amount_eligible"] = (
        ((result["price"] >= 0) & (result["freight_value"] >= 0))
        .fillna(False)
        .astype("bool[pyarrow]")
    )
    return result


CUSTOMER_COLUMNS = [
    "customer_id",
    "customer_unique_id",
    "customer_zip_code_prefix",
    "customer_city",
    "customer_state",
]
REVIEW_COLUMNS = [
    "order_id",
    "review_id",
    "review_score",
    "review_creation_date",
    "review_answer_timestamp",
]


def build_analytics(processed: Path, audit: list[dict]) -> dict[str, pa.Table]:
    def read(name: str, columns: list[str] | None = None) -> pd.DataFrame:
        return pd.read_parquet(
            processed / f"{name}.parquet", columns=columns, dtype_backend="pyarrow"
        )

    orders = orders_analytics(
        read("orders"),
        read("customers", CUSTOMER_COLUMNS),
        read("order_reviews", REVIEW_COLUMNS),
        audit,
    )
    items = items_analytics(
        read("order_items"),
        read("products", ["product_id", "product_category_name"]),
        read("category_translation"),
        read("sellers", ["seller_id", "seller_state"]),
        audit,
    )
    return {
        "orders_analytics": pa.Table.from_pandas(
            orders, preserve_index=False
        ).replace_schema_metadata(None),
        "order_items_analytics": pa.Table.from_pandas(
            items, preserve_index=False
        ).replace_schema_metadata(None),
    }
