"""Compute tools: a safe calculator and a two-stage DCF with sensitivity table."""

from __future__ import annotations

import ast
import math
import operator

from .base import Source, ToolResult, tool

_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
        ast.Div: operator.truediv, ast.Pow: operator.pow, ast.USub: operator.neg,
        ast.UAdd: operator.pos, ast.Mod: operator.mod}
_FUNCS = {"sqrt": math.sqrt, "log": math.log, "exp": math.exp, "abs": abs,
          "min": min, "max": max, "round": round}

CALC_SOURCE = Source("Calculation (from figures cited above)")


def safe_eval(expr: str) -> float:
    def ev(node):
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](ev(node.left), ev(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](ev(node.operand))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _FUNCS:
            return _FUNCS[node.func.id](*[ev(a) for a in node.args])
        raise ValueError("Only numbers, + - * / ** %, and sqrt/log/exp/abs/min/max/round are allowed.")
    return ev(ast.parse(expr.replace("^", "**"), mode="eval"))


@tool("calculate", "Evaluate arithmetic exactly, e.g. '(1520.5/1210.0)**(1/3)-1'. Use this instead of "
      "doing maths in your head.",
      {"expression": {"type": "string"}}, ["expression"], group="compute")
def calculate(expression: str) -> ToolResult:
    return ToolResult({"expression": expression, "result": safe_eval(expression)}, [])


def dcf_value(fcf: float, growth: float, years: int, terminal_growth: float, discount_rate: float,
              net_debt: float, shares: float) -> dict:
    if discount_rate <= terminal_growth:
        raise ValueError("discount_rate must be greater than terminal_growth.")
    pv, f = 0.0, fcf
    flows = []
    for t in range(1, years + 1):
        f *= 1 + growth
        d = f / (1 + discount_rate) ** t
        flows.append({"year": t, "fcf": f, "pv": d})
        pv += d
    terminal = f * (1 + terminal_growth) / (discount_rate - terminal_growth)
    pv_terminal = terminal / (1 + discount_rate) ** years
    ev = pv + pv_terminal
    equity_value = ev - net_debt
    return {"enterprise_value": ev, "equity_value": equity_value,
            "value_per_share": equity_value / shares, "pv_explicit": pv,
            "pv_terminal": pv_terminal, "terminal_share_of_value": pv_terminal / ev, "flows": flows}


@tool("dcf", "Two-stage discounted cash flow. Give the latest free cash flow, growth for the explicit "
      "years, terminal growth, discount rate (cost of equity/WACC), net debt and shares outstanding, in "
      "consistent units (e.g. ₹ crore and crore shares). Returns value per share and a sensitivity grid "
      "over discount rate and terminal growth. State every assumption you used.",
      {"fcf": {"type": "number", "description": "Latest annual free cash flow"},
       "growth": {"type": "number", "description": "Annual FCF growth in explicit period, e.g. 0.12"},
       "years": {"type": "integer", "default": 5},
       "terminal_growth": {"type": "number", "description": "e.g. 0.05 (nominal, India)"},
       "discount_rate": {"type": "number", "description": "e.g. 0.12"},
       "net_debt": {"type": "number", "description": "Debt minus cash; negative if net cash"},
       "shares": {"type": "number", "description": "Shares outstanding, same unit scale"},
       "current_price": {"type": "number", "description": "Optional, to show the gap"}},
      ["fcf", "growth", "terminal_growth", "discount_rate", "net_debt", "shares"], group="compute")
def dcf(fcf: float, growth: float, terminal_growth: float, discount_rate: float, net_debt: float,
        shares: float, years: int = 5, current_price: float | None = None) -> ToolResult:
    base = dcf_value(fcf, growth, years, terminal_growth, discount_rate, net_debt, shares)
    grid = {}
    for dr in (discount_rate - 0.01, discount_rate, discount_rate + 0.01):
        row = {}
        for tg in (terminal_growth - 0.01, terminal_growth, terminal_growth + 0.01):
            key = f"tg={tg:.1%}"
            row[key] = (dcf_value(fcf, growth, years, tg, dr, net_debt, shares)["value_per_share"]
                        if dr > tg else None)
        grid[f"dr={dr:.1%}"] = row
    values = [v for r in grid.values() for v in r.values() if v is not None]
    out = {"inputs": {"fcf": fcf, "growth": growth, "years": years, "terminal_growth": terminal_growth,
                      "discount_rate": discount_rate, "net_debt": net_debt, "shares": shares},
           "base_case": {k: v for k, v in base.items() if k != "flows"},
           "sensitivity_value_per_share": grid,
           "range_value_per_share": [min(values), max(values)]}
    if current_price:
        out["price_vs_base_value"] = current_price / base["value_per_share"] - 1
    if base["terminal_share_of_value"] > 0.75:
        out["warning"] = ("Over 75% of value comes from the terminal value: the result depends heavily "
                          "on long-run assumptions.")
    return ToolResult(out, [])
