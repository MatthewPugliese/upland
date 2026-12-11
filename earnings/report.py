"""Plain-text report of the plans."""

from __future__ import annotations

from earnings.optimize import Plan
from earnings.portfolio import Portfolio


def render(portfolio: Portfolio, plans: list[Plan]) -> str:
    lines: list[str] = []
    if portfolio.upx_on_chain is not None:
        lines.append(f"UPX on chain: {_upx(portfolio.upx_on_chain)}")
    lines.append(f"Budget: {_upx(portfolio.budget)} UPX")
    lines.append(f"Season rate: {portfolio.rate * 100:.2f}%")
    if portfolio.owned:
        lines.append(f"Properties: {len(portfolio.owned)}")
    if portfolio.notes:
        lines.append("")
        lines.extend(portfolio.notes)
    if not plans:
        lines.append("")
        lines.append("No mint or buy inside this budget raises annual UPX.")
        if not portfolio.candidates:
            lines.append(
                "Pass --candidate PROPERTY_ID for each property to price, "
                "or add candidates to the portfolio file."
            )
        return "\n".join(lines) + "\n"

    lines.append("")
    lines.append(f"{len(plans)} options, highest annual increase first.")
    upgrades = [plan for plan in plans if plan.kind == "upgrade"]
    finishes = [plan for plan in plans if plan.kind == "finish"]
    if upgrades and finishes and upgrades[0].delta_annual > finishes[0].delta_annual:
        lines.append(
            "A full collection can still be the better buy. "
            f"Upgrading one adds {_upx(upgrades[0].delta_annual)} UPX a year. "
            f"Finishing a partial collection adds {_upx(finishes[0].delta_annual)} UPX a year."
        )
    for index, plan in enumerate(plans, start=1):
        lines.append("")
        lines.append(f"{index}. {_title(plan)}")
        lines.append(
            f"   Spend {_upx(plan.cost)} UPX. "
            f"Annual {_upx(plan.annual_before)} -> {_upx(plan.annual_after)} "
            f"(+{_upx(plan.delta_annual)})."
        )
        if plan.payback_years is not None:
            lines.append(
                f"   {_upx(plan.delta_annual / 12)} UPX more per month. "
                f"Payback {plan.payback_years:.1f} years."
            )
        if plan.one_time > 0:
            lines.append(
                f"   One-time collection bonus: {_upx(plan.one_time)} UPX. "
                "That bonus is paid once and is separate from the annual figure."
            )
        for note in plan.notes:
            lines.append(f"   {note}")
        if plan.estimated:
            lines.append("   Yield for this plan uses an estimated mint or the public yield.")
        if plan.capped:
            lines.append("   The collection search hit its limit, so this ranking can miss a better slotting.")
        lines.append(f"   UPX left: {_upx(portfolio.budget - plan.cost)}")
    return "\n".join(lines) + "\n"


def _title(plan: Plan) -> str:
    names = ", ".join(item.label for item in plan.purchases)
    kind = {
        "upgrade": "Upgrade a full collection",
        "finish": "Finish a collection",
        "mixed": "Finish and upgrade",
        "base": "Base yield only",
    }.get(plan.kind, plan.kind)
    return f"{kind}: {names}"


def _upx(value: float) -> str:
    if abs(value - round(value)) < 0.001:
        return f"{value:,.0f}"
    return f"{value:,.2f}"
