from update_profile import (
    ProfileStats,
    build_quest_tracker,
    build_recent_table,
    calculate_rank,
    render_progress_bar,
    replace_section,
)


def test_calculate_rank_current_baseline():
    stats = ProfileStats(commits=416, prs=21, issues=12, reviews=0, stars=24, followers=286)
    result = calculate_rank(stats)
    assert result.level == "B"
    assert 38.0 < result.score_pct < 40.0
    assert 60.0 < result.top_percentile < 62.0


def test_calculate_rank_a_plus_target():
    stats = ProfileStats(commits=1200, prs=200, issues=100, reviews=15, stars=130, followers=350)
    result = calculate_rank(stats)
    assert result.level == "A+"
    assert result.score_pct >= 87.5
    assert result.top_percentile <= 12.5


def test_build_quest_tracker_renders_table_and_bar():
    stats = ProfileStats(commits=416, prs=21, issues=12, reviews=0, stars=24, followers=286)
    md = build_quest_tracker(stats)
    assert "Current Rank: `B`" in md
    assert "Next milestone: **`B+`**" in md
    assert "⭐ Stars" in md
    assert "👀 PR Reviews" in md


def test_render_progress_bar_bounds():
    assert render_progress_bar(0, 100, width=10) == "░" * 10
    assert render_progress_bar(150, 100, width=10) == "█" * 10


def test_replace_section_updates_marker_cleanly():
    doc = "before\n<!-- TEST:START -->\nold\n<!-- TEST:END -->\nafter"
    updated = replace_section(doc, "TEST", "new content")
    assert updated == "before\n<!-- TEST:START -->\nnew content\n<!-- TEST:END -->\nafter"


def test_build_recent_table_excludes_noise():
    repos = [
        {
            "name": "agenticSOC",
            "description": "Multi-agent SOC",
            "language": "Python",
            "stargazers_count": 3,
            "pushed_at": "2026-12-23T00:00:00Z",
        },
        {
            "name": "nbajpai-code",
            "description": "Profile repo",
            "language": "Python",
            "stargazers_count": 4,
            "pushed_at": "2026-12-24T00:00:00Z",
        },
    ]
    table = build_recent_table(repos, limit=5)
    assert "agenticSOC" in table
    assert "nbajpai-code/nbajpai-code" not in table
