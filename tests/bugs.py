"""Planted bugs that the Rattle/AnTT proofs (and tests) must refuse.

Each entry is `(filename, old_snippet, new_snippet, description)` where `old_snippet`
appears exactly once in `centproof/src/<filename>`.
"""

BUGS = [
    (
        "sum.rt",
        "match total.checked_add(item) {\n            Some(next) => {\n                total = next;\n            }\n            None => return None,\n        }",
        "total = total.wrapping_add(item);",
        "wrapping add instead of checked_add silently wraps on u64 overflow",
    ),
    (
        "sum.rt",
        "while i < slice.len() {",
        "while i + 1 < slice.len() {",
        "off-by-one loop bound skips the final element of lines",
    ),
    (
        "allocate.rt",
        "if i < r {",
        "if i <= r {",
        "off-by-one remainder comparison gives q+1 to an extra recipient",
    ),
    (
        "allocate.rt",
        "out.push(q + 1);",
        "out.push(q);",
        "drops remainder cents so parts do not sum to total",
    ),
    (
        "percent.rt",
        "q + (q % 2u128)",
        "q + 1u128",
        "uses HalfUp instead of banker's tie-to-even on HalfEven exact 5000 tie",
    ),
    (
        "percent.rt",
        "q + (q % 2u128)",
        "q",
        "always rounds down on HalfEven exact 5000 tie (wrong when q is odd)",
    ),
    (
        "percent.rt",
        "if rem >= 5000u128 {",
        "if rem > 5000u128 {",
        "off-by-one on HalfUp tie (rem == 5000 rounds down instead of up)",
    ),
    (
        "percent.rt",
        "Rounding::Down => q,",
        "Rounding::Down => if rem > 0u128 { q + 1u128 } else { q },",
        "rounds up instead of down in Rounding::Down mode",
    ),
    (
        "percent.rt",
        "if rounded <= u64::MAX as u128 {",
        "if rounded < u64::MAX as u128 {",
        "off-by-one overflow check rejects exact u64::MAX result as None",
    ),
]
