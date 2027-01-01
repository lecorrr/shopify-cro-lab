"""The theme, rendered without a server around it."""

import json
from pathlib import Path

import pytest

from crolab.trials_folder import read_plans
from lab.shopify.catalogue import BY_HANDLE
from lab.shopify.front.drops import PAGES, Drop, cart_drop, collection_drop, product_drop
from lab.shopify.front.theme import Page, Theme
from lab.shopify.store import Line

THEME = Path("theme")
FRAMED_ECLIPSE = Line(variant=811005, quantity=2)


def render(page: Page, *lines: Line) -> str:
    return Theme(THEME).render(page, "/collections/plants", cart_drop([*lines]), "<!-- head -->")


@pytest.mark.parametrize(
    ("page", "text"),
    [
        (Page("index", "Hangwell"), "Good walls start with one nail"),
        (Page("cart", "Your cart"), "Your cart is empty."),
        (Page("404", "Not found"), "This wall is empty"),
        (Page("page", "Delivery", {"page": PAGES["delivery"]}), "What delivery costs"),
        (Page("collection", "All", {"collection": collection_drop("all")}), "Contour No. 9"),
        *(
            (Page("product", each.title, {"product": product_drop(each)}), "Add to cart")
            for each in BY_HANDLE.values()
        ),
    ],
)
def test_every_template_renders(page: Page, text: str) -> None:
    html = render(page)
    assert text in html
    assert "<!-- head -->" in html


def test_every_template_of_the_theme_is_used() -> None:
    names = {file.stem for file in (THEME / "templates").iterdir()}
    assert names == {"index", "cart", "404", "page", "collection", "product"}


def test_prices_are_written_in_euros_and_the_cart_adds_them_up() -> None:
    html = render(Page("cart", "Your cart"), FRAMED_ECLIPSE, Line(811001, 1))
    assert "€88.95 each" in html
    assert "<strong>€202.85</strong>" in html
    assert '<span class="count" aria-label="3 in the cart">3</span>' in html


def test_the_menu_shows_where_the_customer_is() -> None:
    assert '<a href="/collections/plants" aria-current="page">Plants</a>' in render(
        Page("index", "Hangwell")
    )


def test_a_variant_in_the_address_is_chosen_already() -> None:
    drop = product_drop(BY_HANDLE["eclipse"], selected=811005)
    html = render(Page("product", "Eclipse", {"product": drop}))
    assert "<span data-price>€88.95</span>" in html
    chosen = [part for part in html.split("<input")[1:] if "checked" in part.split(">")[0]]
    assert [part.split('value="')[1].split('"')[0] for part in chosen] == ["50 × 70 cm", "Oak"]


def test_a_variant_in_the_address_is_chosen_whatever_the_page_opens_with() -> None:
    drop = product_drop(BY_HANDLE["eclipse"], selected=811005)
    draft = Theme(THEME).set_otherwise({"opens_with": "largest_size"})
    html = draft.render(Page("product", "Eclipse", {"product": drop}), "/", cart_drop([]), "")
    assert "<span data-price>€88.95</span>" in html


@pytest.mark.parametrize(
    ("changes", "shown"),
    [
        ({"form_on_a_phone": "below_the_price"}, "product__about--below-the-price"),
        ({"opens_with": "largest_size"}, "<span data-price>€59.95</span>"),
        ({"shows_a_room": True}, 'style="--width: 30; --height: 40"'),
        ({"trial": "low-button"}, "Shopify.analytics.publish('crolab:trial_seen'"),
    ],
)
def test_a_draft_differs_from_the_published_theme_in_its_settings(
    changes: Drop, shown: str
) -> None:
    eclipse = Page("product", "Eclipse", {"product": product_drop(BY_HANDLE["eclipse"])})
    published = Theme(THEME)
    draft = published.set_otherwise(changes)
    assert shown in draft.render(eclipse, "/", cart_drop([]), "")
    assert shown not in published.render(eclipse, "/", cart_drop([]), "")


def test_every_plan_changes_what_the_page_of_a_print_shows() -> None:
    eclipse = Page("product", "Eclipse", {"product": product_drop(BY_HANDLE["eclipse"])})
    published = Theme(THEME)
    now = published.render(eclipse, "/", cart_drop([]), "")
    for plan in read_plans(Path("trials")).values():
        draft = published.set_otherwise(plan.draft.settings)
        assert draft.render(eclipse, "/", cart_drop([]), "") != now


@pytest.mark.parametrize(
    ("changes", "wrong"),
    [
        ({"colour": "red"}, "The theme has no setting colour"),
        ({"opens_with": "any"}, "opens_with is smallest_size or largest_size, and not any"),
    ],
)
def test_a_draft_cannot_be_set_to_what_the_theme_does_not_know(changes: Drop, wrong: str) -> None:
    with pytest.raises(ValueError, match=wrong):
        Theme(THEME).set_otherwise(changes)


@pytest.fixture
def small_theme(tmp_path: Path) -> Path:
    files: dict[str, object] = {
        "config/settings_data.json": {"current": {}},
        "config/settings_schema.json": [],
        "locales/en.default.json": {},
        "templates/index.json": {
            "sections": {"hero": {"type": "hero", "settings": {"headign": "Walls"}}},
            "order": ["hero"],
        },
    }
    for folder in ("assets", "config", "locales", "sections", "snippets", "templates"):
        (tmp_path / folder).mkdir()
    for name, content in files.items():
        (tmp_path / name).write_text(json.dumps(content))
    (tmp_path / "sections/hero.liquid").write_text(
        """{% schema %}{"name": "Hero"}{% endschema %}"""
    )
    return tmp_path


def test_a_setting_that_the_section_does_not_have_is_an_error(small_theme: Path) -> None:
    with pytest.raises(ValueError, match="Hero has no setting headign"):
        Theme(small_theme).render(Page("index", "Home"), "/", {}, "")
