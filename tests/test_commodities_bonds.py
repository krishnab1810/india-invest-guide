import numpy as np
import pandas as pd
import pytest

from indiainvest.data import bonds, commodities, mutual_funds as mf


def test_rupee_conversion_units():
    idx = pd.bdate_range("2026-01-01", periods=3)
    prices = pd.DataFrame({"GC=F": [3110.35] * 3, "SI=F": [31.1035] * 3, "BZ=F": [80.0] * 3,
                           "INR=X": [90.0] * 3}, index=idx)
    out = commodities.to_rupee_series(prices)
    # $3110.35/oz × ₹90 → per 10 g = 3110.35 × 90 × 10 / 31.1035 = ₹90,000
    assert out["Gold (₹ per 10 g)"].iloc[-1] == pytest.approx(90_000)
    # $31.1035/oz × ₹90 → per kg = ₹90,000
    assert out["Silver (₹ per kg)"].iloc[-1] == pytest.approx(90_000)
    assert out["Brent crude (₹ per barrel)"].iloc[-1] == pytest.approx(7_200)
    assert commodities.to_rupee_series(prices.drop(columns="INR=X")) == {}


def test_fred_parse_and_summary():
    months = pd.date_range("2021-01-01", "2026-10-01", freq="MS")
    long_csv = "observation_date,INDIRLTLT01STM\n" + "\n".join(
        f"{d:%Y-%m-%d},{6 + i * 0.02:.2f}" for i, d in enumerate(months))
    short_csv = "observation_date,INDIR3TIB01STM\n" + "\n".join(f"{d:%Y-%m-%d},5.0" for d in months)
    ten = bonds.parse_fred_csv(long_csv)
    three = bonds.parse_fred_csv(short_csv)
    assert ten.iloc[0] == pytest.approx(0.06)
    s = bonds.summary({"10-year government bond yield": ten, "3-month interbank rate": three})
    t = s["10-year government bond yield"]
    assert t["month"] == "2026-10"
    assert t["change_12m"] == pytest.approx(12 * 0.0002)
    assert s["term_spread"]["latest"] == pytest.approx(t["latest"] - 0.05)


def test_fred_csv_with_missing_values():
    s = bonds.parse_fred_csv("DATE,X\n2026-01-01,7.1\n2026-02-01,.\n2026-03-01,7.3\n")
    assert len(s) == 2 and s.iloc[-1] == pytest.approx(0.073)


@pytest.mark.parametrize("raw,clean", [
    ("Short Term Fund", "Short Duration Fund"),
    ("Banking and PSU Debt Fund", "Banking and PSU Fund"),
    ("Dynamic Asset Allocation or Balanced Advantage", "Balanced Advantage / Dynamic Asset Allocation"),
    ("Balanced Advantage Fund/ Dynamic Asset Allocation", "Balanced Advantage / Dynamic Asset Allocation"),
    ("ELSS- Tax Saver Fund", "ELSS"),
    ("Liquid Fund", "Liquid Fund"),
])
def test_category_aliases(raw, clean):
    assert mf.normalise_category(raw) == clean
