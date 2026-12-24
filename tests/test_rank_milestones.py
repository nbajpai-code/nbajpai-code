from __future__ import annotations

from update_profile import ProfileStats, calculate_rank


def test_rank_progression_across_tier_boundaries():
    b_rank = calculate_rank(ProfileStats(commits=200, prs=10, issues=5, reviews=0, stars=5, followers=20))
    b_plus = calculate_rank(ProfileStats(commits=430, prs=45, issues=25, reviews=10, stars=24, followers=286))
    a_minus = calculate_rank(ProfileStats(commits=470, prs=88, issues=66, reviews=16, stars=24, followers=286))
    a_rank = calculate_rank(ProfileStats(commits=800, prs=120, issues=80, reviews=16, stars=85, followers=286))
    a_plus = calculate_rank(ProfileStats(commits=1500, prs=250, issues=120, reviews=20, stars=250, followers=350))

    assert b_rank.level in ("B", "C+", "C")
    assert b_plus.level == "B+"
    assert a_minus.level == "A-"
    assert a_rank.level == "A"
    assert a_plus.level in ("A+", "S")
    assert b_rank.score_pct < b_plus.score_pct < a_minus.score_pct < a_rank.score_pct < a_plus.score_pct
