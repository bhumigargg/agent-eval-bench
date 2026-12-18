"""Generate the git repo for the git-bisect-regression task.

A small pricing library evolves over 38 commits. Commit "Add coupon stacking
via apply_coupons" introduces a 1-paisa rounding regression (floor division
instead of round-half-up) *and* a feature that later commits depend on, so
reverting the whole commit is not a valid fix.

Commit dates/authors are fixed, so hashes are reproducible.
"""
import os
import shutil
import subprocess
from pathlib import Path

TASK = Path(__file__).resolve().parents[2] / "tasks" / "git-bisect-regression"
REPO = TASK / "environment" / "repo"
CULPRIT_SUBJECT = "Add coupon stacking via apply_coupons"


def pricing_py(s: dict) -> str:
    """Render cartcalc/pricing.py for a given feature state."""
    t = s.get("typed", False)
    out = ['"""Cart pricing. All money is integer paise (1 rupee = 100 paise)."""']
    if not s.get("int_round"):
        out.append("from decimal import ROUND_HALF_UP, Decimal")
    if s.get("item"):
        out.append("from dataclasses import dataclass")
    out.append("")
    out.append("GST_PERCENT = 18")
    if s.get("shipping") or s.get("shipping_consts"):
        out.append("FREE_SHIPPING_THRESHOLD = 49900  # paise, on the pre-discount subtotal")
        out.append("SHIPPING_FEE = 4900")
    if s.get("cap"):
        out.append("MAX_DISCOUNT_PERCENT = 50")
    out.append("")
    if s.get("item"):
        out += ["", "@dataclass(frozen=True)", "class Item:",
                "    price_paise: int", "    qty: int", ""]
    sig = "def round_half_up(num: int, den: int) -> int:" if t else "def round_half_up(num, den):"
    out += ["", sig, '    """Divide num/den and round halves up (num, den >= 0)."""']
    if s.get("int_round"):
        out.append("    return (2 * num + den) // (2 * den)")
    else:
        out.append("    return int((Decimal(num) / Decimal(den)).quantize(Decimal(1), rounding=ROUND_HALF_UP))")
    out.append("")
    sig = "def line_total(price_paise: int, qty: int) -> int:" if t else "def line_total(price_paise, qty):"
    out += ["", sig]
    if s.get("validation"):
        out += ["    if qty < 0 or price_paise < 0:", '        raise ValueError("price and quantity must be non-negative")']
    out += ["    return price_paise * qty", ""]

    if s.get("coupons"):
        sig = ("def apply_coupons(subtotal: int, coupons=()) -> int:" if t else "def apply_coupons(subtotal, coupons=()):")
        out += ["", sig, '    """Apply percentage coupons one after another (stacking)."""', "    amount = subtotal",
                "    for pct in coupons:"]
        out.append("        amount -= round_half_up(amount * pct, 100)" if s.get("fixed")
                   else "        amount -= amount * pct // 100")
        if s.get("cap"):
            out += ["    floor_amount = subtotal - round_half_up(subtotal * MAX_DISCOUNT_PERCENT, 100)",
                    "    return max(amount, floor_amount)"]
        else:
            out.append("    return amount")
        out.append("")
        sig = ("def apply_discount(amount: int, pct: int) -> int:" if t else "def apply_discount(amount, pct):")
        out += ["", sig, "    return apply_coupons(amount, [pct])", ""]
    else:
        sig = ("def apply_discount(amount: int, pct: int) -> int:" if t else "def apply_discount(amount, pct):")
        out += ["", sig, "    return amount - round_half_up(amount * pct, 100)", ""]

    sig = "def add_gst(amount: int) -> int:" if t else "def add_gst(amount):"
    out += ["", sig, "    return amount + round_half_up(amount * GST_PERCENT, 100)", ""]

    out += ["", "def _lines(items):"]
    if s.get("item"):
        out += ["    for it in items:", "        if isinstance(it, Item):", "            yield it.price_paise, it.qty",
                "        else:", "            yield it"]
    else:
        out += ["    yield from items"]
    out.append("")

    if s.get("coupons"):
        sig = "def cart_total(items, discount_pct: int = 0, coupons=()) -> int:" if t else "def cart_total(items, discount_pct=0, coupons=()):"
        out += ["", sig]
        if s.get("docstrings"):
            out.append('    """Total payable in paise: subtotal, then coupons, then GST."""')
        out += ["    subtotal = sum(line_total(p, q) for p, q in _lines(items))",
                "    all_coupons = ([discount_pct] if discount_pct else []) + list(coupons)",
                "    return add_gst(apply_coupons(subtotal, all_coupons))", ""]
    else:
        sig = "def cart_total(items, discount_pct: int = 0) -> int:" if t else "def cart_total(items, discount_pct=0):"
        out += ["", sig,
                "    subtotal = sum(line_total(p, q) for p, q in _lines(items))",
                "    return add_gst(apply_discount(subtotal, discount_pct))", ""]

    if s.get("shipping"):
        out += ["", "def checkout(items, coupons=()) -> int:" if t else "def checkout(items, coupons=()):"]
        if s.get("docstrings"):
            out.append('    """Cart total plus shipping (free above the threshold)."""')
        out += ["    items = list(items)",
                "    subtotal = sum(line_total(p, q) for p, q in _lines(items))",
                "    shipping = 0 if subtotal >= FREE_SHIPPING_THRESHOLD else SHIPPING_FEE",
                "    return cart_total(items, coupons=coupons) + shipping", ""]
    if s.get("format"):
        out += ["", "def format_inr(paise: int) -> str:" if t else "def format_inr(paise):",
                '    sign = "-" if paise < 0 else ""', "    paise = abs(paise)",
                '    return f"{sign}\\u20b9{paise // 100:,}.{paise % 100:02d}"', ""]
    return "\n".join(out).rstrip() + "\n"


def tests_py(s: dict) -> str:
    """The repo's own tests. They pass at every commit and do NOT catch the bug."""
    out = ["from cartcalc.pricing import *", "", "",
           "def test_line_total():", "    assert line_total(19999, 3) == 59997", "", "",
           "def test_gst():", "    assert add_gst(10000) == 11800", "", "",
           "def test_cart_total_no_discount():", "    assert cart_total([(10000, 2)]) == 23600", "", "",
           "def test_cart_total_with_discount():", "    assert cart_total([(10000, 1)], discount_pct=10) == 10620", ""]
    if s.get("validation"):
        out += ["", "def test_negative_qty_rejected():", "    import pytest", "    with pytest.raises(ValueError):",
                "        line_total(100, -1)", ""]
    if s.get("item"):
        out += ["", "def test_item_dataclass():", "    assert cart_total([Item(10000, 2)]) == 23600", ""]
    if s.get("coupon_tests"):
        out += ["", "def test_coupon_stacking():", "    # 10% then 20% of 10000 -> 9000 -> 7200",
                "    assert apply_coupons(10000, [10, 20]) == 7200", ""]
    if s.get("checkout_tests"):
        out += ["", "def test_checkout_shipping():", "    assert checkout([(10000, 1)]) == 11800 + SHIPPING_FEE",
                "    assert checkout([(50000, 1)]) == 59000", ""]
    if s.get("cap_tests"):
        out += ["", "def test_discount_cap():", "    assert apply_coupons(10000, [40, 40]) == 5000", ""]
    if s.get("format_tests"):
        out += ["", "def test_format_inr():", '    assert format_inr(123456) == "\\u20b91,234.56"', ""]
    return "\n".join(out).rstrip() + "\n"


def cli_py(s: dict) -> str:
    out = ['"""Tiny CLI: python -m cartcalc.cli PRICE_PAISE:QTY ..."""', "import argparse", "",
           "from cartcalc.pricing import cart_total" + (", format_inr" if s.get("format") else ""), "", "",
           "def main(argv=None):", "    ap = argparse.ArgumentParser()", '    ap.add_argument("items", nargs="+")']
    if s.get("cli_discount"):
        out.append('    ap.add_argument("--discount", type=int, default=0)')
    if s.get("cli_coupon"):
        out.append('    ap.add_argument("--coupon", type=int, action="append", default=[])')
    out += ["    args = ap.parse_args(argv)",
            '    items = [tuple(int(x) for x in s.split(":")) for s in args.items]']
    kw = []
    if s.get("cli_discount"):
        kw.append("discount_pct=args.discount")
    if s.get("cli_coupon"):
        kw.append("coupons=args.coupon")
    out.append(f"    total = cart_total(items{', ' if kw else ''}{', '.join(kw)})")
    if s.get("cli_breakdown"):
        out.append('    print(f"items: {len(items)}")')
    out.append("    print(format_inr(total))" if s.get("format") else "    print(total)")
    out += ["", "", 'if __name__ == "__main__":', "    main()"]
    return "\n".join(out) + "\n"


# (subject, state changes, extra files {path: content or callable}, tag)
README = "# cartcalc\n\nCart pricing for the shop. Money is integer paise.\n"
COMMITS = [
    ("Initial commit: project skeleton", {}, {"README.md": README, "cartcalc/__init__.py": "", ".gitignore": "__pycache__/\n*.pyc\n.pytest_cache/\n"}, None),
    ("Add paise-based line totals", {}, {}, None),
    ("Add percentage discount", {}, {}, None),
    ("Add GST calculation", {}, {}, None),
    ("Add cart_total", {}, {}, None),
    ("Add basic tests", {"has_tests": True}, {}, None),
    ("Add CLI entry point", {"cli": True}, {}, None),
    ("Docs: usage in README", {}, {"README.md": README + "\n## Usage\n\n    python -m cartcalc.cli 19999:3\n"}, "v1.0"),
    ("Add type hints to pricing", {"typed": True}, {}, None),
    ("CLI: support --discount flag", {"cli_discount": True}, {}, None),
    ("Add input validation for negative quantities", {"validation": True}, {}, None),
    ("Tests: cover validation", {}, {}, None),
    ("Refactor round_half_up to integer arithmetic", {"int_round": True}, {}, None),
    ("README: document rounding rules", {}, {"README.md": README + "\n## Rounding\n\nEvery percentage is rounded half-up to the nearest paisa.\n"}, None),
    ("Add Item dataclass", {"item": True}, {}, None),
    ("Accept Item objects in cart_total", {}, {}, None),
    ("Tests: Item support", {}, {}, None),
    ("CLI: print item count", {"cli_breakdown": True}, {}, None),
    (CULPRIT_SUBJECT, {"coupons": True}, {}, None),
    ("Tests: coupon stacking", {"coupon_tests": True}, {}, None),
    ("Add free-shipping threshold constants", {"shipping_consts": True}, {}, None),
    ("Add checkout() with shipping fee", {"shipping": True}, {}, None),
    ("Tests: checkout", {"checkout_tests": True}, {}, None),
    ("Lint: line lengths", {}, {"setup.cfg": "[flake8]\nmax-line-length = 110\n"}, None),
    ("CLI: repeatable --coupon option", {"cli_coupon": True}, {}, None),
    ("Docs: coupons", {}, {"docs/coupons.md": "# Coupons\n\nCoupons stack: each one applies to the already-discounted amount.\n"}, None),
    ("Add format_inr helper", {"format": True}, {}, None),
    ("CLI: print totals as rupees", {}, {}, None),
    ("Tests: format_inr", {"format_tests": True}, {}, None),
    ("Bump version to 1.1", {"version": "1.1.0"}, {}, "v1.1"),
    ("Cap total discount at 50%", {"cap": True}, {}, None),
    ("Tests: discount cap", {"cap_tests": True}, {}, None),
    ("Add CHANGELOG", {}, {"CHANGELOG.md": "# Changelog\n\n## 1.2.0\n- Discount cap\n\n## 1.1.0\n- Coupons, checkout, INR formatting\n"}, None),
    ("Bump version to 1.2", {"version": "1.2.0"}, {}, "v1.2"),
    ("Docs: contributing guide", {}, {"CONTRIBUTING.md": "Run `python -m pytest` before sending a change.\n"}, None),
    ("Docs: bulk pricing note", {}, {"docs/bulk.md": "Bulk pricing is not supported yet.\n"}, None),
    ("Add docstrings", {"docstrings": True}, {}, None),
    ("Docs: README badges", {}, {"README.md": README + "\n![tests](https://img.shields.io/badge/tests-passing-green)\n"}, None),
]


def git(*args, env=None):
    subprocess.run(["git", *args], cwd=REPO, check=True, env=env, capture_output=True)


def main():
    shutil.rmtree(REPO, ignore_errors=True)
    REPO.mkdir(parents=True)
    git("init", "-q", "-b", "main")
    state = {"version": "1.0.0"}
    base = 1704067200  # 2024-01-01
    for i, (subject, changes, files, tag) in enumerate(COMMITS):
        state.update(changes)
        stage = i + 1
        # pricing.py appears progressively in the first few commits
        if stage >= 2:
            (REPO / "cartcalc").mkdir(exist_ok=True)
            (REPO / "cartcalc" / "pricing.py").write_text(pricing_py(state))
        if state.get("has_tests"):
            (REPO / "tests").mkdir(exist_ok=True)
            (REPO / "tests" / "test_pricing.py").write_text(tests_py(state))
        if state.get("cli"):
            (REPO / "cartcalc" / "cli.py").write_text(cli_py(state))
        (REPO / "cartcalc").mkdir(exist_ok=True)
        (REPO / "cartcalc" / "__init__.py").write_text(f'__version__ = "{state["version"]}"\n')
        for path, content in files.items():
            p = REPO / path
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content)
        git("add", "-A")
        when = f"{base + i * 86400 * 3} +0530"
        env = {**os.environ, "GIT_AUTHOR_NAME": "Shop Dev", "GIT_AUTHOR_EMAIL": "dev@shop.example",
               "GIT_COMMITTER_NAME": "Shop Dev", "GIT_COMMITTER_EMAIL": "dev@shop.example",
               "GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when}
        git("commit", "-q", "--allow-empty", "-m", subject, env=env)
        if tag:
            git("tag", tag, env=env)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout.strip()
    culprit = subprocess.run(["git", "log", "--format=%H", f"--grep=^{CULPRIT_SUBJECT}$"], cwd=REPO,
                             capture_output=True, text=True).stdout.strip()
    (TASK / "tests").mkdir(exist_ok=True)
    (TASK / "tests" / "repo_facts.json").write_text(
        f'{{"original_head": "{head}", "culprit": "{culprit}"}}\n')
    bundle = TASK / "environment" / "repo.bundle"
    bundle.unlink(missing_ok=True)
    subprocess.run(["git", "bundle", "create", str(bundle), "--all"], cwd=REPO, check=True, capture_output=True)
    shutil.rmtree(REPO)  # ship as a bundle so the outer project repo can track it
    print("head", head, "culprit", culprit)


if __name__ == "__main__":
    main()
