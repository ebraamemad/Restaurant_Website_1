from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is required for cart JavaScript tests")
def test_weight_steps_pricing_and_piece_quantities_in_cart_javascript() -> None:
    source_path = Path(__file__).resolve().parents[1] / "app" / "static" / "js" / "cart.js"
    script = r"""
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const source = fs.readFileSync(process.argv[1], "utf8");
const storeStart = source.indexOf("function storeCart()");
const productStart = source.indexOf("function productDetail(");
assert.ok(storeStart >= 0 && productStart > storeStart);
const context = {
  Cart: { added: null, add(item) { this.added = item; } },
  window: { location: { href: "" } },
};
vm.createContext(context);
vm.runInContext(source.slice(storeStart, productStart) + source.slice(productStart), context);

const weight = context.productDetail(
  { id: 1, name: "تفاح", selling_mode: "weight", base_price: 80 },
  [],
  [],
  []
);
weight.init();
assert.equal(weight.totalPrice(), 20);
assert.deepEqual([1, 2, 3, 4, 5].map((q) => {
  weight.selectWeightQuantity(q);
  return weight.totalPrice();
}), [20, 40, 60, 80, 100]);
weight.selectWeightQuantity(4);
weight.inc();
assert.equal(weight.quantity, 5);
assert.equal(weight.totalPrice(), 100);
weight.inc();
assert.equal(weight.quantity, 6);
weight.dec();
assert.equal(weight.quantity, 5);
weight.selectWeightQuantity(1);
weight.dec();
assert.equal(weight.quantity, 1);
for (let i = 0; i < 1000; i += 1) weight.inc();
assert.equal(weight.quantity, 1001);
weight.addToCart();
assert.equal(context.Cart.added.quantity, 1001);
assert.equal(context.Cart.added.sellingMode, "weight");
assert.equal(context.Cart.added.weightOptionId, undefined);

const piece = context.productDetail(
  { id: 2, name: "قطعة", selling_mode: "piece", base_price: 80 },
  [],
  [],
  []
);
piece.init();
piece.inc();
assert.equal(piece.quantity, 2);
assert.equal(piece.totalPrice(), 160);
piece.dec();
piece.dec();
assert.equal(piece.quantity, 1);

const cart = context.storeCart();
cart.persist = () => {};
cart.refreshPreview = () => {};
const weightLine = { sellingMode: "weight", quantity: 4, weightOptions: [] };
cart.increaseQty(weightLine);
assert.equal(weightLine.quantity, 5);
cart.decreaseQty(weightLine);
assert.equal(weightLine.quantity, 4);
cart.decreaseQty(weightLine);
cart.decreaseQty(weightLine);
cart.decreaseQty(weightLine);
cart.decreaseQty(weightLine);
assert.equal(weightLine.quantity, 1);
const pieceLine = { sellingMode: "piece", quantity: 1, weightOptions: [] };
cart.increaseQty(pieceLine);
assert.equal(pieceLine.quantity, 2);
"""
    result = subprocess.run(
        ["node", "-e", script, str(source_path)],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
