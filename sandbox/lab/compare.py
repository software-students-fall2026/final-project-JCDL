"""Compare two versions of a model: what changed, and what that does.

Both versions run with the same seed, so they get the same random numbers.
Any difference in the results then comes from the change, not from luck.
"""

from lab import model as models

# Keys that are words for people, not rules, so changing them changes nothing.
IGNORED = {"notes", "title", "description", "label"}


def differences(before, after, path=""):
    """Every rule that differs between two versions, as (where, before, after).

    Notes, titles and descriptions are left out. A step is named by its id,
    so the list reads like "death > params > steepness".
    """
    if isinstance(before, dict) and isinstance(after, dict):
        found = []
        for key in sorted(set(before) | set(after), key=str):
            if key in IGNORED:
                continue
            where = f"{path} > {key}" if path else str(key)
            found += differences(before.get(key), after.get(key), where)
        return found
    if (
        isinstance(before, list)
        and isinstance(after, list)
        and len(before) == len(after)
    ):
        found = []
        for index, (one, two) in enumerate(zip(before, after)):
            name = one.get("id", index) if isinstance(one, dict) else index
            where = f"{path} > {name}" if path else str(name)
            found += differences(one, two, where)
        return found
    return [] if before == after else [(path, before, after)]


def _mean(numbers):
    """The average, or None for an empty list."""
    return sum(numbers) / len(numbers) if numbers else None


def compare(before, after, values, times, seed):
    """Run both versions `times` times with the same seed and compare them.

    Returns a dict with:
    - "outcomes": one row per outcome with runs and shares before and after,
      and the change in runs and in percentage points;
    - "amounts": per amount step, how many draws and their average, before
      and after;
    - "summary": one plain sentence per outcome that changed.
    """
    counts_before, amounts_before = models.run_many(before, values, times, seed)
    counts_after, amounts_after = models.run_many(after, values, times, seed)
    rows = outcome_rows(counts_before, counts_after, times)
    return {
        "outcomes": rows,
        "amounts": amount_stats(amounts_before, amounts_after),
        "summary": summarise(rows, times),
    }


def outcome_rows(counts_before, counts_after, times):
    """One row per outcome: runs and shares before and after, and the change."""
    rows = []
    for outcome in sorted(set(counts_before) | set(counts_after), key=str):
        runs_before, runs_after = counts_before[outcome], counts_after[outcome]
        rows.append(
            {
                "outcome": "nothing decided" if outcome is None else outcome,
                "before_runs": runs_before,
                "after_runs": runs_after,
                "before_share": runs_before / times,
                "after_share": runs_after / times,
                "change_runs": runs_after - runs_before,
                "change_points": 100 * (runs_after - runs_before) / times,
            }
        )
    return rows


def amount_stats(amounts_before, amounts_after):
    """Per amount step: how many draws, and their average, before and after."""
    stats = {}
    for key in sorted(set(amounts_before) | set(amounts_after)):
        drawn_before = amounts_before.get(key, [])
        drawn_after = amounts_after.get(key, [])
        stats[key] = {
            "before_count": len(drawn_before),
            "after_count": len(drawn_after),
            "before_mean": _mean(drawn_before),
            "after_mean": _mean(drawn_after),
        }
    return stats


def summarise(rows, times):
    """One sentence per outcome that changed, biggest change first."""
    changed = [row for row in rows if row["change_runs"]]
    changed.sort(key=lambda row: abs(row["change_runs"]), reverse=True)
    sentences = []
    for row in changed:
        more = "more" if row["change_runs"] > 0 else "fewer"
        sentences.append(
            f"{row['outcome']}: {row['before_share']:.1%} → {row['after_share']:.1%} "
            f"({row['change_points']:+.1f} points, {abs(row['change_runs']):,} {more} "
            f"out of {times:,} runs)"
        )
    return sentences or ["No outcome changed."]
