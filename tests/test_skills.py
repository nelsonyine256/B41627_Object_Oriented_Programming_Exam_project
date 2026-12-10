import pytest

from job_market_analyser.errors import JobMarketError
from job_market_analyser.skills import SkillExtractor


def test_finds_common_skills(extractor):
    found = extractor.extract("We use Python, SQL and Power BI daily.")
    assert {"Python", "SQL", "Power BI"} <= set(found)


def test_word_boundaries(extractor):
    found = extractor.extract("Experience with PostgreSQL and JavaScript.")
    assert "PostgreSQL" in found and "JavaScript" in found
    assert "SQL" not in found and "Java" not in found  # not matched inside longer words


def test_ambiguous_words_need_capital_letters(extractor):
    assert "React" not in extractor.extract("You must react quickly to events.")
    assert "React" in extractor.extract("Building UIs with React.")
    assert "R" in extractor.extract("Python, R, SQL")
    assert "R" not in extractor.extract("Our R&D team")


def test_symbols_in_names(extractor):
    found = extractor.extract("C++, C#, Node.js and .NET experience; M&E background")
    assert {"C++", "C#", "Node.js", ".NET", "Monitoring & Evaluation"} <= set(found)


def test_empty_text_and_empty_dictionary():
    assert SkillExtractor({"A": {"aliases": ["a skill"]}}).extract("") == []
    with pytest.raises(JobMarketError):
        SkillExtractor({})


def test_missing_file_raises_clear_error(tmp_path):
    with pytest.raises(JobMarketError):
        SkillExtractor.from_file(tmp_path / "nope.json")


def test_category_lookup(extractor):
    assert extractor.category_of("Python") == "Programming Languages"
    assert extractor.category_of("Unknown skill") == "Other"
