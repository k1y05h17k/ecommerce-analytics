"""Evaluate Olist domains, keys, relationship coverage and temporal consistency."""

from collections.abc import Callable

import pandas as pd

from src.validation.olist_schema import PRIMARY_KEYS

ORDER_STATUSES = frozenset(
    "approved canceled created delivered invoiced processing shipped unavailable".split()
)
PAYMENT_TYPES = frozenset("boleto credit_card debit_card not_defined voucher".split())
STATES = frozenset(
    "AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO".split()
)
RELATIONSHIPS = (
    ("orders", "customer_id", "customers", "customer_id", "1:1", "clientes dos pedidos"),
    ("order_items", "order_id", "orders", "order_id", "N:1", "itens por pedido"),
    ("order_payments", "order_id", "orders", "order_id", "N:1", "pagamentos por pedido"),
    ("order_reviews", "order_id", "orders", "order_id", "N:1", "avaliações por pedido"),
    ("order_items", "product_id", "products", "product_id", "N:1", "categoria dos itens"),
    ("order_items", "seller_id", "sellers", "seller_id", "N:1", "vendedor dos itens"),
    (
        "products",
        "product_category_name",
        "category_translation",
        "product_category_name",
        "N:1",
        "tradução da categoria",
    ),
    (
        "customers",
        "customer_zip_code_prefix",
        "geolocation",
        "geolocation_zip_code_prefix",
        "N:N",
        "cobertura geográfica dos clientes",
    ),
    (
        "sellers",
        "seller_zip_code_prefix",
        "geolocation",
        "geolocation_zip_code_prefix",
        "N:N",
        "cobertura geográfica dos vendedores",
    ),
)
CANDIDATES = {
    "customers": [("customer_unique_id",)],
    "orders": [("customer_id",)],
    "order_reviews": [("review_id",), ("order_id",), ("order_id", "review_id")],
    "geolocation": [
        ("geolocation_zip_code_prefix",),
        ("geolocation_zip_code_prefix", "geolocation_city", "geolocation_state"),
        (
            "geolocation_zip_code_prefix",
            "geolocation_lat",
            "geolocation_lng",
            "geolocation_city",
            "geolocation_state",
        ),
    ],
}


def validate_keys(name: str, frame: pd.DataFrame) -> None:
    if key := PRIMARY_KEYS.get(name):
        nulls = int(frame[key].isna().any(axis=1).sum())
        duplicates = int(frame.duplicated(key, keep=False).sum())
        if nulls or duplicates:
            raise ValueError(
                f"{name} {key}: chave inválida, {nulls} nulos e {duplicates} duplicados."
            )


def key_profile(frame: pd.DataFrame, columns: list[str]) -> dict:
    keys = frame[columns].dropna()
    duplicates = keys.duplicated(keep=False)
    return {
        "columns": columns,
        "null_rows": len(frame) - len(keys),
        "distinct": len(keys.drop_duplicates()),
        "repeated_keys": len(keys.loc[duplicates].drop_duplicates()),
        "repeated_key_rows": int(duplicates.sum()),
    }


def finding(
    name: str,
    column: str,
    rule: str,
    count: int,
    total: int,
    severity: str,
    treatment: str,
    reason: str,
    impact: str,
) -> dict:
    return {
        "dataset": name,
        "column": column,
        "rule": rule,
        "affected_rows": count,
        "input_rows": total,
        "affected_percent": round(100 * count / total, 6) if total else 0,
        "severity": severity,
        "treatment": treatment,
        "rationale": reason,
        "analytical_impact": impact,
    }


RecordFinding = Callable[[str, str, str, int, str, str, str, str], None]


def assess_keys(tables: dict[str, pd.DataFrame], record: RecordFinding) -> dict:
    keys = {}
    for name, frame in tables.items():
        validate_keys(name, frame)
        candidates = CANDIDATES.get(name, [])
        if name in PRIMARY_KEYS:
            candidates = [tuple(PRIMARY_KEYS[name]), *candidates]
        keys[name] = [key_profile(frame, list(columns)) for columns in candidates]
        duplicates = int(frame.duplicated(keep=False).sum())
        record(
            name,
            "*",
            "exact_duplicate_rows",
            duplicates,
            "LOW",
            "preservar",
            "As linhas fazem parte da distribuição e os grãos analíticos são controlados.",
            "Contagens do Processed representam linhas de origem.",
        )
        for column, count in frame.isna().sum().items():
            record(
                name,
                column,
                "null_fields",
                int(count),
                "LOW",
                "preservar nulo",
                "A origem admite ausência nesse campo ou o campo está completo.",
                "Campos opcionais podem reduzir cobertura das análises correspondentes.",
            )
        for column in candidates:
            if list(column) != PRIMARY_KEYS.get(name):
                count = next(
                    k["repeated_key_rows"] for k in keys[name] if k["columns"] == list(column)
                )
                record(
                    name,
                    " + ".join(column),
                    "repeated_candidate_key",
                    count,
                    "MEDIUM",
                    "preservar e usar somente o grão validado",
                    "Uma chave candidata pode se repetir.",
                    "Usar a chave isoladamente pode multiplicar linhas.",
                )
    return keys


def assess_relationships(tables: dict[str, pd.DataFrame], record: RecordFinding) -> list[dict]:
    checks = []
    for child, fk, parent, pk, expected, purpose in RELATIONSHIPS:
        left, right = tables[child][fk], tables[parent][pk]
        lc, rc = left.dropna().value_counts(), right.dropna().value_counts()
        common = lc.index.intersection(rc.index)
        left_match, right_match = lc.loc[common], rc.loc[common]
        observed = (
            f"{'N' if (left_match > 1).any() else '1'}:{'N' if (right_match > 1).any() else '1'}"
            if len(common)
            else "sem_chaves_comuns"
        )
        if expected in {"1:1", "N:1"} and (rc > 1).any():
            raise ValueError(
                f"{child}.{fk} → {parent}.{pk}: lado direito incompatível com {expected}."
            )
        if expected == "1:1" and (lc > 1).any():
            raise ValueError(f"{child}.{fk} → {parent}.{pk}: lado esquerdo incompatível com 1:1.")
        missing = int(left.notna().sum()) - int(left_match.sum())
        right_unmatched = int(right.notna().sum()) - int(right_match.sum())
        checks.append(
            {
                "left": child,
                "left_key": fk,
                "right": parent,
                "right_key": pk,
                "expected": expected,
                "observed_on_matches": observed,
                "left_rows": len(left),
                "right_rows": len(right),
                "matched_keys": len(common),
                "left_unmatched_rows": missing,
                "left_null_rows": int(left.isna().sum()),
                "right_unmatched_rows": right_unmatched,
                "right_null_rows": int(right.isna().sum()),
                "projected_inner_rows": int((left_match * right_match).sum()),
            }
        )
        record(
            child,
            fk,
            f"unmatched_reference:{parent}.{pk}",
            missing,
            "MEDIUM",
            "preservar e sinalizar ausência",
            "A referência não está na distribuição.",
            f"Reduz a cobertura de {purpose}.",
        )
        record(
            parent,
            pk,
            f"unreferenced_by:{child}.{fk}",
            right_unmatched,
            "LOW",
            "preservar",
            "A presença da entidade independe da presença do evento associado.",
            f"Uma junção interna excluiria linhas de {purpose}.",
        )
    return checks


def assess_domains(tables: dict[str, pd.DataFrame], record: RecordFinding) -> None:
    def domain(
        name: str,
        column: str,
        rule: str,
        invalid: pd.Series,
        impact: str,
        treatment: str = "preservar e sinalizar",
    ) -> None:
        record(
            name,
            column,
            rule,
            int(invalid.sum()),
            "MEDIUM",
            treatment,
            "Regra de domínio ou consistência do campo na fonte.",
            impact,
        )

    for table, value, allowed in (
        ("orders", "order_status", ORDER_STATUSES),
        ("order_payments", "payment_type", PAYMENT_TYPES),
        ("customers", "customer_state", STATES),
        ("sellers", "seller_state", STATES),
        ("geolocation", "geolocation_state", STATES),
    ):
        domain(
            table,
            value,
            "unknown_domain_value",
            ~tables[table][value].isin(allowed),
            "Afeta filtros ou seleção de coortes.",
        )
    for table, prefix in (
        ("customers", "customer"),
        ("sellers", "seller"),
        ("geolocation", "geolocation"),
    ):
        zipcode = f"{prefix}_zip_code_prefix"
        domain(
            table,
            zipcode,
            "invalid_zip_prefix",
            ~tables[table][zipcode].str.fullmatch(r"[0-9]{5}"),
            "Afeta cruzamentos por CEP.",
        )
    for table, frame in tables.items():
        for column in frame.columns:
            if column.endswith("_id") and column != "order_item_id":
                domain(
                    table,
                    column,
                    "invalid_identifier_format",
                    ~frame[column].str.fullmatch(r"[0-9a-f]{32}"),
                    "Afeta chaves e cruzamentos.",
                )
    for table, columns in (
        ("order_items", ("price", "freight_value")),
        ("order_payments", ("payment_value",)),
    ):
        for column in columns:
            domain(
                table,
                column,
                "negative_money",
                tables[table][column] < 0,
                "Afeta reconciliação monetária.",
                "preservar e marcar item inelegível quando aplicável",
            )
    for table, column, minimum in (
        ("order_items", "order_item_id", 1),
        ("order_payments", "payment_sequential", 1),
        ("order_payments", "payment_installments", 0),
        ("products", "product_weight_g", 0),
        ("products", "product_length_cm", 0),
        ("products", "product_height_cm", 0),
        ("products", "product_width_cm", 0),
        ("products", "product_name_lenght", 0),
        ("products", "product_description_lenght", 0),
        ("products", "product_photos_qty", 0),
    ):
        domain(
            table,
            column,
            "below_domain_minimum",
            tables[table][column] < minimum,
            "Afeta interpretação de ordinais, quantidades e atributos.",
        )
    geo = tables["geolocation"]
    for column, limit in (("geolocation_lat", 90), ("geolocation_lng", 180)):
        domain(
            "geolocation",
            column,
            "invalid_coordinate",
            (geo[column] < -limit) | (geo[column] > limit),
            "Afeta uso de coordenadas.",
        )
    orders = tables["orders"]
    for early, late in (
        ("order_purchase_timestamp", "order_approved_at"),
        ("order_purchase_timestamp", "order_delivered_carrier_date"),
        ("order_purchase_timestamp", "order_delivered_customer_date"),
        ("order_approved_at", "order_delivered_carrier_date"),
        ("order_approved_at", "order_delivered_customer_date"),
        ("order_delivered_carrier_date", "order_delivered_customer_date"),
    ):
        domain(
            "orders",
            f"{early} → {late}",
            "reversed_timestamps",
            orders[late] < orders[early],
            "Afeta interpretação de intervalos logísticos.",
        )
    domain(
        "orders",
        "order_estimated_delivery_date",
        "estimate_before_purchase_day",
        orders["order_estimated_delivery_date"].dt.date
        < orders["order_purchase_timestamp"].dt.date,
        "Afeta comparação de pontualidade.",
    )
    domain(
        "orders",
        "order_delivered_customer_date",
        "delivered_status_without_date",
        (orders["order_status"] == "delivered") & orders["order_delivered_customer_date"].isna(),
        "Pedido fica inelegível para logística.",
    )
    domain(
        "orders",
        "order_status",
        "actual_delivery_date_with_other_status",
        (orders["order_status"] != "delivered") & orders["order_delivered_customer_date"].notna(),
        "Pedido fica inelegível para logística.",
    )
    purchase_by_order = orders.set_index("order_id")["order_purchase_timestamp"]
    items = tables["order_items"]
    domain(
        "order_items",
        "shipping_limit_date",
        "shipping_limit_before_purchase",
        items["shipping_limit_date"] < items["order_id"].map(purchase_by_order),
        "Afeta análises do prazo de expedição.",
    )
    review = tables["order_reviews"]
    domain(
        "order_reviews",
        "review_creation_date",
        "review_created_before_purchase_day",
        review["review_creation_date"].dt.date < review["order_id"].map(purchase_by_order).dt.date,
        "Afeta a interpretação temporal da avaliação.",
    )
    domain(
        "order_reviews",
        "review_score",
        "score_outside_1_to_5",
        ~review["review_score"].between(1, 5),
        "Avaliação inelegível para satisfação.",
        "preservar no Processed e excluir da seleção",
    )
    domain(
        "order_reviews",
        "review_answer_timestamp",
        "answer_before_creation",
        review["review_answer_timestamp"] < review["review_creation_date"],
        "Avaliação inelegível para satisfação.",
        "preservar no Processed e excluir da seleção",
    )


def assess(tables: dict[str, pd.DataFrame]) -> dict:
    findings = []

    def record(
        name: str,
        column: str,
        rule: str,
        count: int,
        severity: str,
        treatment: str,
        reason: str,
        impact: str,
    ) -> None:
        findings.append(
            finding(
                name, column, rule, count, len(tables[name]), severity, treatment, reason, impact
            )
        )

    keys = assess_keys(tables, record)
    relationships = assess_relationships(tables, record)
    assess_domains(tables, record)
    return {"keys": keys, "relationships": relationships, "findings": findings}
