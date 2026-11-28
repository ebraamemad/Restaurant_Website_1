from decimal import Decimal

import pytest
from fastapi import HTTPException

from app.models import OrderItem, ProductWeightOption
from app.ordering import resolve_priced_lines
from app.schemas import CartItemIn


def _weight_option(db, product, name="نصف كيلو", grams=500, price="55.00"):
    option = ProductWeightOption(
        product_id=product.id,
        name=name,
        grams=grams,
        price=Decimal(price),
        is_active=True,
        sort_order=0,
    )
    db.add(option)
    db.flush()
    return option


class TestPieceProducts:
    def test_piece_product_keeps_current_price_and_quantity(self, db, menu):
        menu.selling_mode = "piece"
        db.commit()

        lines = resolve_priced_lines(
            db,
            [CartItemIn(product_id=menu.id, quantity=3)],
        )

        assert lines[0].unit_price == Decimal("50.00")
        assert lines[0].line_total == Decimal("150.00")
        assert lines[0].weight_option is None


class TestWeightProducts:
    def test_independent_weight_prices_are_read_from_database(self, db, menu):
        menu.selling_mode = "weight"
        quarter = _weight_option(db, menu, "ربع كيلو", 250, "30.00")
        half = _weight_option(db, menu, "نصف كيلو", 500, "55.00")
        db.commit()

        quarter_lines = resolve_priced_lines(
            db,
            [CartItemIn(product_id=menu.id, quantity=2, weight_option_id=quarter.id)],
        )
        half_lines = resolve_priced_lines(
            db,
            [CartItemIn(product_id=menu.id, quantity=2, weight_option_id=half.id)],
        )

        assert quarter_lines[0].unit_price == Decimal("30.00")
        assert quarter_lines[0].line_total == Decimal("60.00")
        assert half_lines[0].unit_price == Decimal("55.00")
        assert half_lines[0].line_total == Decimal("110.00")

    def test_weight_option_is_required(self, db, menu):
        menu.selling_mode = "weight"
        db.commit()

        with pytest.raises(HTTPException) as exc:
            resolve_priced_lines(
                db,
                [CartItemIn(product_id=menu.id, quantity=1)],
            )

        assert exc.value.status_code == 400

    def test_inactive_or_foreign_weight_option_is_rejected(self, db, menu):
        menu.selling_mode = "weight"
        inactive = _weight_option(db, menu, "نصف كيلو", 500, "55.00")
        inactive.is_active = False
        db.commit()

        with pytest.raises(HTTPException):
            resolve_priced_lines(
                db,
                [CartItemIn(product_id=menu.id, quantity=1, weight_option_id=inactive.id)],
            )

    def test_weight_option_cannot_be_sent_for_piece_product(self, db, menu):
        menu.selling_mode = "piece"
        option = _weight_option(db, menu, "كيلو", 1000, "100.00")
        db.commit()

        with pytest.raises(HTTPException):
            resolve_priced_lines(
                db,
                [CartItemIn(product_id=menu.id, quantity=1, weight_option_id=option.id)],
            )


class TestWeightSnapshots:
    def test_snapshot_survives_later_price_change(self, db, menu):
        menu.selling_mode = "weight"
        option = _weight_option(db, menu, "نصف كيلو", 500, "55.00")
        db.commit()

        lines = resolve_priced_lines(
            db,
            [CartItemIn(product_id=menu.id, quantity=2, weight_option_id=option.id)],
        )
        line = lines[0]
        order_item = OrderItem(
            product_name=line.display_name,
            unit_price=line.unit_price,
            quantity=line.quantity,
            line_total=line.line_total,
            weight_option_id=line.weight_option.id,
            weight_option_name_snapshot=line.weight_option.name,
            weight_grams_snapshot=line.weight_option.grams,
            weight_unit_price_snapshot=line.weight_option.price,
            weight_ordered_quantity_snapshot=line.quantity,
        )

        option.price = Decimal("70.00")
        db.commit()

        assert order_item.weight_option_name_snapshot == "نصف كيلو"
        assert order_item.weight_grams_snapshot == 500
        assert order_item.weight_unit_price_snapshot == Decimal("55.00")
        assert order_item.weight_ordered_quantity_snapshot == 2
        assert order_item.line_total == Decimal("110.00")
