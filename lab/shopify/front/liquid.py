"""What Shopify adds to Liquid. The library brings the tags and filters of the language itself."""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping
from html import escape
from pathlib import Path
from typing import Any, cast

from liquid import (
    AbstractTag,
    Block,
    CachingFileSystemLoader,
    Environment,
    FalsyStrictUndefined,
    FilterContext,
    Parser,
    RenderContext,
    StringBuffer,
    render_block,
)
from liquid.expressions import KeywordArgument
from liquid.tokens import TOKEN_TAG_END, Token

CDN = "/cdn/shop"
# Under this name a page keeps the function that renders its groups of sections.
GROUPS = "__groups"

_FORMS = {"product": "/cart/add", "customer": "/contact"}
_PLACEHOLDER = re.compile(r"{{\s*(\w+)\s*}}")


class _ShopifyTag(AbstractTag):
    blank = False
    tag = ""

    def __init__(self, token: Token) -> None:
        self.token = token

    async def render_async(self, context: RenderContext, buffer: StringBuffer) -> None:
        self.render(context, buffer)


class StyleTag(_ShopifyTag):
    tag = "style"

    def __init__(self, token: Token, block: Block) -> None:
        super().__init__(token)
        self.block = block

    @classmethod
    def parse(cls, token: Token, parser: Parser) -> StyleTag:
        return cls(token, _until_end(cls.tag, parser))

    def render(self, context: RenderContext, buffer: StringBuffer) -> None:
        buffer.write("<style data-shopify>")
        render_block(self.block, context, buffer)
        buffer.write("</style>")


class FormTag(_ShopifyTag):
    """Shopify knows where each kind of form goes, and marks it with its kind."""

    tag = "form"

    def __init__(self, token: Token, arguments: list[Any], block: Block) -> None:
        super().__init__(token)
        self.arguments, self.block = arguments, block

    @classmethod
    def parse(cls, token: Token, parser: Parser) -> FormTag:
        return cls(token, parser.parse_arguments(), _until_end(cls.tag, parser))

    def render(self, context: RenderContext, buffer: StringBuffer) -> None:
        kind = str(self.arguments[0].evaluate(context))
        extra = {
            each.name.value: each.expr.evaluate(context)
            for each in self.arguments
            if isinstance(each, KeywordArgument)
        }
        buffer.write(_tag("form", {"method": "post", "action": _FORMS[kind], **extra}))
        buffer.write(_tag("input", {"type": "hidden", "name": "form_type", "value": kind}))
        render_block(self.block, context, buffer)
        buffer.write("</form>")


class SectionsTag(_ShopifyTag):
    """`{% sections 'header-group' %}`: the sections that a JSON file of the theme lists."""

    tag = "sections"

    def __init__(self, token: Token, group: str) -> None:
        super().__init__(token)
        self.group = group

    @classmethod
    def parse(cls, token: Token, parser: Parser) -> SectionsTag:
        group = parser.parse_string_literal().value
        _end_of_tag(parser)
        return cls(token, group)

    def render(self, context: RenderContext, buffer: StringBuffer) -> None:
        render_group = cast("Callable[[str], str]", context.resolve(GROUPS))
        buffer.write(render_group(self.group))


def _end_of_tag(parser: Parser) -> None:
    parser.carry_whitespace_control()
    parser.eat(TOKEN_TAG_END)


def _until_end(tag: str, parser: Parser) -> Block:
    _end_of_tag(parser)
    block = parser.parse_block(end=(f"end{tag}",))
    parser.eat_empty_tag(f"end{tag}")
    return block


def _tag(name: str, attributes: Mapping[str, object]) -> str:
    written = "".join(f' {key}="{escape(str(value))}"' for key, value in attributes.items())
    return f"<{name}{written}>"


def _asset_url(versions: Mapping[str, str]) -> Callable[..., str]:
    def asset_url(_: FilterContext, name: object) -> str:
        return f"{CDN}/t/1/assets/{name}?v={versions[str(name)]}"

    return asset_url


def _handleize(_: FilterContext, value: object) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(value).lower()).strip("-")


def _image_url(_: FilterContext, image: Any, *, width: int) -> str:
    return f"{image['src']}?width={min(width, image['width'])}"


def _json(_: FilterContext, value: object) -> str:
    return json.dumps(value, ensure_ascii=False).replace("</", "<\\/")


def _money(_: FilterContext, cents: object) -> str:
    amount = int(str(cents))
    return f"€{amount // 100}.{amount % 100:02}"


def _preload_tag(_: FilterContext, url: object, **attributes: object) -> str:
    return _tag("link", {"href": url, "rel": "preload", **attributes})


def _stylesheet_tag(_: FilterContext, url: object) -> str:
    return _tag("link", {"href": url, "rel": "stylesheet", "type": "text/css", "media": "all"})


def _translate(words: Mapping[str, Any]) -> Callable[..., str]:
    def translate(_: FilterContext, key: object, **values: object) -> str:
        found: Any = words
        for part in str(key).split("."):
            found = found[part]
        return _PLACEHOLDER.sub(lambda match: escape(str(values[match[1]])), found)

    return translate


def environment(theme: Path, versions: Mapping[str, str]) -> Environment:
    """Nothing is escaped by itself, as on Shopify. The theme has to say `escape`."""
    words = json.loads((theme / "locales" / "en.default.json").read_text(encoding="utf-8"))
    env = Environment(
        loader=CachingFileSystemLoader(theme / "snippets", ext=".liquid"),
        undefined=FalsyStrictUndefined,
    )
    env.tags["form"] = FormTag
    env.tags["sections"] = SectionsTag
    env.tags["style"] = StyleTag
    env.filters["asset_url"] = _asset_url(versions)
    env.filters["handleize"] = _handleize
    env.filters["image_url"] = _image_url
    env.filters["json"] = _json
    env.filters["money"] = _money
    env.filters["preload_tag"] = _preload_tag
    env.filters["stylesheet_tag"] = _stylesheet_tag
    env.filters["t"] = _translate(words)
    return env
