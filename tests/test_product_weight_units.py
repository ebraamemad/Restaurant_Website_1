from decimal import Decimal

import pytest
from fastapi import HTTPException

from app.models import Addon, OrderItem, ProductWeightOption
from app.ordering import resolve_priced_lines
from app.schemas import CartItemIn, ReorderLine
from app.utils import format_weight_quantity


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
    @pytest.mark.parametrize(
        ("quarters", "expected_total"),
        [
            (1, "20.00"),
            (2, "40.00"),
            (3, "60.00"),
            (4, "80.00"),
            (5, "100.00"),
            (6, "120.00"),
        ],
    )
    def test_quarter_kilo_pricing_uses_product_price_without_weight_options(
        self, db, menu, quarters, expected_total
    ):
        menu.selling_mode = "weight"
        menu.base_price = Decimal("80.00")
        db.commit()

        line = resolve_priced_lines(
            db,
            [CartItemIn(product_id=menu.id, quantity=quarters)],
        )[0]

        assert line.unit_price == Decimal("80.00")
        assert line.line_total == Decimal(expected_total)
        assert line.weight_option is None

    def test_weight_addon_is_added_without_changing_base_weight_calculation(
        self, db, menu
    ):
        menu.selling_mode = "weight"
        menu.base_price = Decimal("80.00")
        addon = Addon(
            product_id=menu.id,
            name="إضافة",
            price=Decimal("5.00"),
            is_active=True,
        )
        db.add(addon)
        db.commit()

        line = resolve_priced_lines(
            db,
            [CartItemIn(product_id=menu.id, quantity=2, addon_ids=[addon.id])],
        )[0]

        assert line.addons_total == Decimal("5.00")
        assert line.line_total == Decimal("45.00")

    def test_independent_weight_prices_are_read_from_database(self, db, menu):
        menu.selling_mode = "weight"
        quarter = _weight_option(db, menu, "ربع كيلو", 250, "30.00")
        half = _weight_option(db, menu, "نصف كيلو", 500, "55.00")
        db.commit()

        quarter_lines = resolve_priced_lines(
            db,
            [CartItemIn(product_id=menu.id, quantity=1, weight_option_id=quarter.id)],
        )
        half_lines = resolve_priced_lines(
            db,
            [CartItemIn(product_id=menu.id, quantity=2, weight_option_id=half.id)],
        )

        assert quarter_lines[0].unit_price == Decimal("30.00")
        assert quarter_lines[0].line_total == Decimal("30.00")
        assert half_lines[0].unit_price == Decimal("55.00")
        assert half_lines[0].line_total == Decimal("55.00")

    @pytest.mark.parametrize(
        ("quarters", "label"),
        [
            (1, "1/4 كيلو"),
            (2, "1/2 كيلو"),
            (3, "3/4 كيلو"),
            (4, "1 كيلو"),
            (5, "1 و1/4 كيلو"),
            (6, "1 و1/2 كيلو"),
            (7, "1 و1/3 كيلو"),
            (8, "2 كيلو"),
        ],
    )
    def test_quarter_quantity_labels(self, quarters, label):
        expected = {
            7: "1 و3/4 كيلو",
        }.get(quarters, label)
        assert format_weight_quantity(quarters) == expected

    def test_quantity_must_match_exact_weight_option(self, db, menu):
        menu.selling_mode = "weight"
        half = _weight_option(db, menu, "نصف كيلو", 500, "55.00")
        db.commit()

        with pytest.raises(HTTPException) as exc:
            resolve_priced_lines(
                db,
                [CartItemIn(product_id=menu.id, quantity=1, weight_option_id=half.id)],
            )
        assert exc.value.status_code == 400

    def test_negative_and_zero_quantities_are_rejected(self):
        with pytest.raises(Exception):
            CartItemIn(product_id=1, quantity=0)
        with pytest.raises(Exception):
            CartItemIn(product_id=1, quantity=-1)
        with pytest.raises(Exception):
            CartItemIn(product_id=1, quantity=1.5)

    def test_quantity_has_no_arbitrary_999_limit(self):
        assert CartItemIn(product_id=1, quantity=1000).quantity == 1000
        assert ReorderLine(product_id=1, quantity=1000).quantity == 1000

    def test_weight_option_is_not_required_for_product_price_calculation(self, db, menu):
        menu.selling_mode = "weight"
        menu.base_price = Decimal("80.00")
        db.commit()

        line = resolve_priced_lines(
            db,
            [CartItemIn(product_id=menu.id, quantity=1)],
        )[0]
        assert line.line_total == Decimal("20.00")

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
        assert order_item.line_total == Decimal("55.00")
