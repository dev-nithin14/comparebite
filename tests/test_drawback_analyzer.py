"""Tests for DrawbackAnalyzer."""

from src.comparison.drawback_analyzer import DrawbackAnalyzer


def test_drawback_analyzer_repeated_vs_isolated_and_balance():
    reviews = [
        {"review_id": "1", "review_rating": "Rated 1.0", "review_text": "Very slow service, waited 40 mins."},
        {"review_id": "2", "review_rating": "Rated 2.0", "review_text": "Service was slow and late."},
        {"review_id": "3", "review_rating": "Rated 2.0", "review_text": "Food was overpriced for the portion."},
        {"review_id": "4", "review_rating": "Rated 5.0", "review_text": "Delicious masala dosa and great coffee!"},
    ]

    analyzer = DrawbackAnalyzer()
    res = analyzer.analyze("Test Cafe", reviews)

    assert res["status"] == "analyzed"
    assert len(res["positive_highlights"]) == 1

    issues = {c["issue"]: c for c in res["concerns"]}
    assert issues["Service Delays"]["frequency_type"] == "repeated_concern"
    assert issues["Service Delays"]["supporting_review_count"] == 2
    assert issues["Service Delays"]["summary"].startswith("Customers reported:")

    assert issues["Pricing"]["frequency_type"] == "isolated_complaint"
    assert issues["Pricing"]["supporting_review_count"] == 1


def test_drawback_analyzer_insufficient_evidence():
    analyzer = DrawbackAnalyzer()
    res = analyzer.analyze("Empty Cafe", [])
    assert res["status"] == "insufficient_evidence"
