"""Accepts tool calls that are clear but not worded exactly like our schema.

We don't control who calls /mcp. A client may send `dishId` for `dish_id`, a harmless extra such
as `restaurant_id` on add_to_cart, or null for every filter it doesn't use. Refusing those helps
nobody. The published schema stays strict, so a careful client still knows exactly what to send.

Two things keep this safe. Only the wording of a call is changed, and every rule in app/core
still runs. And nothing is dropped in silence: the reply says what was ignored, so an assistant
can't believe it changed the delivery address.
"""

import logging
import re
from typing import Any

from fastmcp.exceptions import ToolError, ValidationError
from fastmcp.server.middleware import CallNext, Middleware, MiddlewareContext
from mcp_types import TextContent

_OTHER_NAMES = {
    "search_restaurants": {
        "q": "query", "search": "query", "search_query": "query", "text": "query",
        "keyword": "query", "keywords": "query", "name": "query", "dish": "query",
        "dish_name": "query", "location": "city", "cuisine_type": "cuisine",
        "veg": "veg_only", "is_veg": "veg_only", "vegetarian": "veg_only",
        "vegetarian_only": "veg_only", "pure_veg": "veg_only", "price_max": "max_price",
        "budget": "max_price", "max_budget": "max_price", "rating": "min_rating",
        "rating_min": "min_rating", "max_eta": "max_eta_minutes", "eta": "max_eta_minutes",
        "eta_max": "max_eta_minutes", "max_delivery_time": "max_eta_minutes",
        "max_delivery_minutes": "max_eta_minutes", "min_spice": "min_spice_level",
        "max_spice": "max_spice_level", "sort": "sort_by", "max_results": "limit",
    },
    "get_menu": {
        "id": "restaurant_id", "restaurant": "restaurant_id", "restaurant_name": "restaurant_id",
        "q": "query", "search": "query", "veg": "veg_only", "is_veg": "veg_only",
        "budget": "max_price", "max_spice": "max_spice_level", "min_spice": "min_spice_level",
    },
    "add_to_cart": {
        "id": "dish_id", "dish": "dish_id", "item_id": "dish_id", "item": "dish_id",
        "menu_item_id": "dish_id", "qty": "quantity", "count": "quantity",
        "clear_cart": "start_new_cart", "replace_cart": "start_new_cart",
    },
    "preview_order": {"budget": "max_total", "max_price": "max_total", "limit": "max_total"},
    "place_order": {
        "id": "confirmation_id", "confirmation": "confirmation_id",
        "confirm_id": "confirmation_id", "preview_id": "confirmation_id",
    },
    "track_order": {"id": "order_id", "order": "order_id"},
    "cancel_order": {"id": "order_id", "order": "order_id"},
}  # fmt: skip
_ADDRESS = re.compile("address|location|lat|lng|lon|area|pincode")


class LenientArguments(Middleware):
    async def on_call_tool(self, context: MiddlewareContext, call_next: CallNext) -> Any:
        tool = await context.fastmcp_context.fastmcp.get_tool(context.message.name)
        if tool is None:
            return await call_next(context)
        arguments, ignored = tidy(
            tool.name, context.message.arguments or {}, set(tool.parameters["properties"])
        )
        message = context.message.model_copy(update={"arguments": arguments})
        try:
            result = await call_next(context.copy(message=message))
        except ValidationError as error:
            raise ToolError(f"BAD_INPUT: {_explain(error)}", log_level=logging.INFO) from None
        if ignored:
            result.content.append(TextContent(type="text", text=_what_was_ignored(ignored)))
        return result


def tidy(tool: str, sent: dict, known: set[str]) -> tuple[dict, list[str]]:
    """The arguments under our names, and the names of those we don't use."""
    items = sent.get("items")
    if tool == "add_to_cart" and isinstance(items, list) and items:
        if len(items) > 1:
            raise ToolError("BAD_INPUT: Add one dish per call. Call add_to_cart for each dish.")
        first = items[0] if isinstance(items[0], dict) else {"dish_id": items[0]}
        sent = {**{k: v for k, v in sent.items() if k != "items"}, **first}

    arguments, ignored = {}, []
    # Exact names first, so "id" can't replace a proper "dish_id" in the same call.
    for key, value in sorted(sent.items(), key=lambda pair: pair[0] not in known):
        if value is None or value == "":
            continue
        name = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", key).lower().replace("-", "_")
        name = name if name in known else _OTHER_NAMES.get(tool, {}).get(name, name)
        if name in known and name not in arguments:
            arguments[name] = value
        else:
            ignored.append(key)
    return arguments, ignored


def _what_was_ignored(names: list[str]) -> str:
    text = f"Ignored, because this tool has no such input: {', '.join(names)}."
    if any(_ADDRESS.search(name.lower()) for name in names):
        text += " Orders always go to the address in the user's profile. No tool can change it."
    return text


def _explain(error: ValidationError) -> str:
    """Short and free of internals: "quantity: Input should be greater than or equal to 0"."""
    problems = error.__cause__.errors() if error.__cause__ else []
    return "; ".join(f"{'.'.join(map(str, p['loc']))}: {p['msg']}" for p in problems)
