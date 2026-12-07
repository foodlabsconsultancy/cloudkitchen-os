"""GST for restaurant services (SAC/HSN 9963), 5% without input tax credit.

Prices are treated as tax-inclusive. For orders placed through an e-commerce
operator (Swiggy, Zomato), the operator pays this GST under Section 9(5) of the
CGST Act, so those invoices are flagged supplied_via_eco and reported separately.
Have your CA confirm rates and treatment before going live.
"""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

GST_RATE = Decimal("0.05")
HSN_RESTAURANT = "9963"
ECO_CHANNELS = {"swiggy", "zomato"}
PAISA = Decimal("0.01")


@dataclass(frozen=True)
class GstSplit:
    taxable_value: Decimal
    cgst: Decimal
    sgst: Decimal
    igst: Decimal
    total: Decimal


def split_inclusive(total: Decimal, interstate: bool) -> GstSplit:
    total = Decimal(total).quantize(PAISA, ROUND_HALF_UP)
    taxable = (total / (1 + GST_RATE)).quantize(PAISA, ROUND_HALF_UP)
    tax = total - taxable
    if interstate:
        return GstSplit(taxable, Decimal("0.00"), Decimal("0.00"), tax, total)
    cgst = (tax / 2).quantize(PAISA, ROUND_HALF_UP)
    return GstSplit(taxable, cgst, tax - cgst, Decimal("0.00"), total)
