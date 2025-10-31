import pytest
from pydantic import ValidationError

from mcp_serp_scraper.schemas import (
    OrganicResult,
    PageResult,
    SerpSearchInput,
    SerpSearchOutput,
)


def test_serp_input_requires_valid_page_range() -> None:
    with pytest.raises(ValidationError):
        SerpSearchInput.model_validate({"q": "test", "pages": 0})
    with pytest.raises(ValidationError):
        SerpSearchInput.model_validate({"q": "test", "pages": 11})


def test_serp_input_normalization() -> None:
    model = SerpSearchInput.model_validate({"q": " apple inc ", "pages": 2, "gl": "US", "hl": "EN"})
    assert model.q == "apple inc"
    assert model.gl == "us"
    assert model.hl == "en"


def test_serp_output_accepts_nested_results() -> None:
    payload = {
        "query": "apple inc",
        "pages_requested": 1,
        "pages_returned": 1,
        "location": "United States",
        "gl": "us",
        "hl": "en",
        "results": [
            {
                "page": 1,
                "searchParameters": {"q": "apple inc", "page": 1},
                "organic": [
                    {"title": "Apple", "link": "https://www.apple.com/", "position": 1},
                    {"title": "Apple - Wikipedia", "link": "https://en.wikipedia.org/wiki/Apple_Inc.", "position": 2},
                ],
            }
        ],
    }

    model = SerpSearchOutput.model_validate(payload)
    assert model.results[0].organic[0].title == "Apple"


def test_organic_result_requires_title_and_link() -> None:
    with pytest.raises(ValidationError):
        OrganicResult.model_validate({"title": "", "link": "", "position": 1})

    with pytest.raises(ValidationError):
        PageResult.model_validate({"page": 1, "searchParameters": {}, "organic": [{"title": "Missing link"}]})
