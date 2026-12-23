"""What can happen while Genie answers one message.

The model, the simple commands and the plain rules all act through this class. So each check is
written once, and none of the three can skip it.
"""

import json
import re
from collections.abc import Container, Iterable
from typing import Literal

from pydantic import BaseModel, ValidationError

from app.core import catalog, diet, hindi, menus
from app.core.cart import MAX_QUANTITY
from app.core.match import answers_to, named_places
from app.core.views import rupees
from app.core.wishes import MEAT, describe, tokens
from app.genie import listen, prompt, speak
from app.genie.memory import Memory, Situation, Waiting
from app.genie.models import Reply
from app.genie.tools import Emit, Refused, Tools

CARDS = 6
_PER_PERSON = re.compile(r"\b(?:each|apiece|per (?:person|head|plate|portion|dish|piece))\b")


class Turn:
    def __init__(self, now: Situation, tools: Tools, said: str, emit: Emit):
        self.user, self.memory, self.history, self.cart, self.usual = now
        self.tools, self.message = tools, said
        self.said = hindi.in_latin(said)
        self.wants: list[str] = []  # after Genie asked if they want it or not
        self.leaves_out: set[str] = set()  # allergens, as they did not clearly want them
        self.read(self.said)
        self.may_ask = not self.memory.asked  # never two open questions in a row
        self.memory.asked = False
        if listen.ALSO.search(self.said.lower()):
            self.memory.suggested = {}  # "also a raita" takes up what is in the cart

        self.text = ""
        self.replies: list[Reply] = []  # of the models, for the evals
        self.finished = False  # after a preview, a question or an order, nothing may follow
        self.showed_dishes = False
        self.waiting, self.memory.waiting = self.memory.waiting, None  # for this message
        self.withdrew = False  # took back its own idea, as it breaks a rule they named
        self.order: dict | None = None  # that a tool has just shown
        self.their_choice = False  # they picked it themselves, so it is not just Genie's idea
        self._new_paragraph = False
        self._emit = emit
        self._cart_at_start = _portions(self.cart)
        # Ids that a tool has shown. A model that makes one up may hit a real dish, just not the
        # one it talks about.
        self._shown = {d["dish_id"] for d in [*self.memory.on_screen, *self.cart["items"]]}
        # The last answer was about an order they placed, so "when will it come?" is, too.
        self.just_ordered = bool(now.history) and any(
            event["type"] == "order" for event in now.history[-1].events
        )
        self._already_done: dict[str, str] = {}
        self._from_elsewhere: dict[str, int] = {}  # refused, as the cart has another restaurant

    def read(self, request: str) -> None:
        """Finds out what they want. `request` is what they said, or its translation."""
        self.request = request
        self.wishes = catalog.understand(request)
        self.wishes.avoid_allergens = sorted({*self.wishes.avoid_allergens, *self.leaves_out})
        self.wanted_place = named_places(request, menus.current().restaurants)
        # "Under 300" is about the whole order, unless they say "each".
        per_person = _PER_PERSON.search(request.lower())
        self.new_limit = None if per_person else self.wishes.max_price
        yes_or_no = listen.says_yes(self.said) or listen.says_no(self.said)
        self.names_nothing = yes_or_no or not (
            self.wishes.unknown
            or self.wishes.cannot_check
            or describe(self.wishes)
            or self.wanted_place.label
        )

    def waits_for(self, kind: str) -> bool:
        """Whether the last message of Genie ended with this kind of question."""
        return self.waiting is not None and self.waiting.kind == kind

    @property
    def cart_changed(self) -> bool:
        return _portions(self.cart) != self._cart_at_start

    @property
    def only_an_idea(self) -> bool:
        """The cart holds just what Genie proposed, and they have not taken it up yet."""
        return bool(self.cart["items"]) and _portions(self.cart) == self.memory.suggested

    @property
    def order_comes_next(self) -> bool:
        """This answer ends with the order and "Shall I place it?", so it can't ask anything else.
        After two questions, nobody knows what a yes means."""
        still_waiting = self.waits_for("order") and not self.showed_dishes
        return bool(self.cart["items"]) and (self.cart_changed or still_waiting)

    # --- Talking ---

    def say(self, sentence: str) -> None:
        """A sentence written by code. It gets its own paragraph."""
        self.new_paragraph()
        self.write(sentence)
        self.new_paragraph()

    def new_paragraph(self) -> None:
        self._new_paragraph = bool(self.text)

    def write(self, piece: str) -> None:
        if self._new_paragraph:
            piece, self._new_paragraph = "\n\n" + piece.lstrip(), False
        elif not self.text:
            piece = piece.lstrip()
        self.text += piece
        self._emit("text", {"text": piece})

    def ask(self, question: str, options: list[str], waiting: Waiting | None = None) -> None:
        self.memory.waiting = waiting
        self.memory.asked = waiting is None or waiting.kind == "quantity"
        self._emit("question", {"question": question, "options": options})
        self.say(question)
        self.finished = True

    # --- Finding food ---

    async def find(self, tool: str, wanted: dict, skip: Container[str] = ()) -> dict:
        """Searches, and adds what the user said wherever a model left it out.

        `skip` holds ids of dishes that they have seen already.
        """
        wanted = {**wanted, "query": self._with_their_rules(str(wanted.get("query") or ""))}
        limits = {"max_price": self.new_limit}
        if tool == "search_restaurants":
            limits["max_eta_minutes"] = self.wishes.max_eta_minutes
            limits["min_rating"] = self.wishes.min_rating
        wanted |= {name: said for name, said in limits.items() if said and not wanted.get(name)}

        result = self._that_they_can_have(await self.tools.call(tool, **wanted), skip)
        dishes, exact = _dishes_in(result)
        self._shown |= {d["dish_id"] for d in dishes}
        if dishes:
            self.memory.on_screen = dishes[:CARDS]
            self.memory.seen += [d["dish_id"] for d in dishes[:CARDS]]
            self.showed_dishes = True
            self._emit("dishes", {"dishes": dishes[:CARDS], "exact": exact})
        return result

    def _with_their_rules(self, query: str) -> str:
        """ "Biryani" becomes "biryani, only vegetarian, no peanut" if that is what they said."""
        has, said = catalog.understand(query), self.wishes
        needed = self.memory.diet
        # In "a chicken biryani and a veg biryani", the veg is only about the second one.
        if said.diet_for_all or not any(MEAT & set(dish.split()) for dish in said.dishes):
            needed = diet.stricter(needed, said.diet or "nonveg")
        missing = []
        asked_for = (has.diet_for_all and has.diet) or "nonveg"
        if diet.stricter(asked_for, needed) != asked_for:
            missing.append(f"only {speak.DIETS[needed].lower()}")
        allergens = set(self.memory.allergens) - set(has.avoid_allergens)
        missing += [f"no {a.replace('_', ' ')}" for a in sorted(allergens)]
        disliked = dict.fromkeys([*self.memory.dislikes, *said.avoid_words])
        missing += [f"no {word}" for word in disliked if word not in has.avoid_words]
        return ", ".join(filter(None, [query, *missing]))

    def _that_they_can_have(self, result: dict, skip: Container[str]) -> dict:
        """The profile's rules are already applied. This adds those said in the chat."""

        def fine(dishes: list[dict]) -> list[dict]:
            ids = {d["dish_id"] for d in dishes if not self.against_chat_rules(d["dish_id"])}
            return [d for d in dishes if d["dish_id"] in ids and d["dish_id"] not in skip]

        if "restaurant" in result:
            return result | {"dishes": fine(result["dishes"])}
        places = [
            r | {"matching_dishes": dishes}
            for r in result["restaurants"]
            if (dishes := fine(r["matching_dishes"]))
        ]
        return result | {"restaurants": places, "alternatives": fine(result["alternatives"])}

    # --- The cart ---

    async def change_cart(
        self, dish_id: str, quantity: int = 1, mode: str = "add", *, new_cart: bool = False
    ) -> None:
        if quantity > MAX_QUANTITY:
            raise Refused(f"TOO_MANY: The most of one dish in an order is {MAX_QUANTITY}.")
        if quantity and (why := self.against_chat_rules(dish_id, "the user")):
            name = menus.current().dish[dish_id].name
            raise Refused(f"BLOCKED_IN_THIS_CHAT: {name} {why}. Suggest another dish.")
        change = {"dish_id": dish_id, "quantity": quantity, "mode": mode}
        if new_cart:
            change["start_new_cart"] = True
        try:
            cart = await self.tools.call("add_to_cart", **change)
        except Refused as refusal:
            if refusal.code != "DIFFERENT_RESTAURANT":
                raise
            if not self.only_an_idea:
                self._from_elsewhere[dish_id] = quantity
                raise Refused(
                    f"DIFFERENT_RESTAURANT: The cart has food from {self.cart['restaurant_name']}, "
                    "and an order comes from one restaurant. The user will be asked to choose."
                ) from None
            # The cart only holds an idea of Genie's that they did not take up, so it can go.
            old = speak.listed(line["name"] for line in self.cart["items"])
            cart = await self.tools.call("add_to_cart", **change, start_new_cart=True)
            self.say(f"I took {old} out, because an order comes from one restaurant.")
        self.cart = cart
        self._shown |= {line["dish_id"] for line in cart["items"]}
        self._emit("cart", cart)

    async def add_all(self, dishes: dict[str, int], new_cart: bool = False) -> bool:
        """False if they come from another restaurant than what is in the cart."""
        for dish_id, quantity in dishes.items():
            try:
                await self.change_cart(dish_id, quantity, new_cart=new_cart)
            except Refused as refusal:
                if refusal.code != "DIFFERENT_RESTAURANT":
                    raise
            new_cart = False
        return not self._from_elsewhere

    async def take_out(self, dish_ids: Iterable[str]) -> None:
        for dish_id in list(dish_ids):
            await self.change_cart(dish_id, 0, "set")

    def in_cart(self, words: str) -> list[dict]:
        """The dishes in the cart that "the masala dosa" can mean."""
        named = [set(dish.split()) for dish in catalog.understand(words).dishes]
        lines = [(line, set(tokens(line["name"]))) for line in self.cart["items"]]
        exact = [line for line, name in lines if name == set(tokens(words))]
        return exact or [line for line, name in lines if any(dish <= name for dish in named)]

    async def settle_restaurant(self) -> None:
        """Asks before a cart that someone filled is emptied for another restaurant."""
        wanted, self._from_elsewhere = self._from_elsewhere, {}
        wanted = {d: n for d, n in wanted.items() if not self.against_chat_rules(d)}
        if wanted and not self.cart["items"]:
            # A model may add the new dish first and take the old one out after that.
            await self.add_all(wanted)
        elif wanted:
            names = speak.listed(menus.current().dish[dish_id].name for dish_id in wanted)
            self.ask(
                f"Your cart has food from {self.cart['restaurant_name']}, and an order comes from "
                f"one restaurant. Shall I empty it and add {names}?",
                ["Yes, switch", "No, keep my cart"],
                Waiting(kind="add", dishes=wanted, new_cart=True),
            )

    def against_chat_rules(self, dish_id: str, who: str = "you") -> str | None:
        """Why a dish breaks something said in this chat. The profile is checked by the tools."""
        dish, m = menus.current().dish.get(dish_id), self.memory
        if dish is None:
            return None  # the tool will say that it doesn't exist
        inside = sorted(diet.dish_allergens(dish) & set(m.allergens))
        inside += [word for word in m.dislikes if answers_to(tokens(dish.name), word)]
        if inside:
            return f"contains {diet.in_words(inside)}, which {who} said to avoid in this chat"
        if not diet.fits_diet(m.diet, dish):
            return f"does not fit the {speak.DIETS[m.diet]} diet {who} named in this chat"
        return None

    async def withdraw(self) -> bool:
        """Takes out what Genie itself proposed, if it breaks a rule that they have just named."""
        ids = [line["dish_id"] for line in self.cart["items"]]
        if not (self.only_an_idea and any(self.against_chat_rules(d) for d in ids)):
            return False
        names = speak.listed(line["name"] for line in self.cart["items"])
        await self.take_out(ids)
        self.say(f"Then {names} {'is' if len(ids) == 1 else 'are'} out.")
        self.withdrew = True
        return True

    # --- Ordering ---

    async def preview(self) -> None:
        """Shows the order and asks for a yes. Every order starts here, whoever prepared it."""
        await self.settle_restaurant()
        if self.finished:
            return
        limit = {"max_total": self.new_limit} if self.new_limit else {}
        preview = await self.tools.call("preview_order", **limit)
        if unsafe := [i for i in preview["items"] if self.against_chat_rules(i["dish_id"])]:
            # Added with the buttons, or before they mentioned the allergy.
            reasons = [f"{i['name']} {self.against_chat_rules(i['dish_id'])}." for i in unsafe]
            self.ask(
                f"{' '.join(reasons)} Shall I take {'that' if len(unsafe) == 1 else 'them'} out?",
                ["Yes, take it out", "No, keep it"],
                Waiting(kind="take_out", dishes={i["dish_id"]: 0 for i in unsafe}),
            )
            return
        earlier = self.memory.limit
        over = preview["total"] - earlier if earlier and not self.new_limit else 0
        if over > 0 and over != preview["over_budget_by"]:  # the summary tells the other one
            self.say(f"This is {rupees(over)} more than the {rupees(earlier)} you named earlier.")
            self.memory.limit = None  # said once, and not again at every change
        self.memory.waiting = Waiting(kind="order", confirmation_id=preview["confirmation_id"])
        self._emit("preview", preview)
        self.say(preview["summary"])
        self.finished = True

    async def show_order(self) -> None:
        """The preview when code asks for it, so a refusal needs an answer for the user."""
        try:
            await self.preview()
        except Refused as refusal:
            if refusal.code != "OVER_LIMIT":
                raise
            self.ask(
                f"{speak.for_person(refusal.message)} Shall I show you the order anyway?",
                ["Yes, that's fine", "Find something cheaper"],
                Waiting(kind="over_limit"),
            )

    async def place(self, waiting: Waiting) -> None:
        """Only called after a clear yes to the preview that was the last thing on the screen."""
        try:
            result = await self.tools.call("place_order", confirmation_id=waiting.confirmation_id)
        except Refused as refusal:
            await self._could_not_place(refusal, waiting)
            return
        if result["status"] == "needs_second_yes":
            await self.show_order()
            return
        order = result["order"]
        self.order_is(order)
        self.say(
            f"Done! Order {order['order_id']} is placed. {order['restaurant_name']} is on it, and "
            f"it should reach you in about {order['eta_minutes']} minutes. You can cancel until it "
            "leaves the kitchen."
        )
        self.cart = {**self.cart, "items": [], "total": 0}
        # The next request starts from a clean slate, apart from what they can't eat.
        m = self.memory
        self.memory = Memory(diet=m.diet, allergens=m.allergens, dislikes=m.dislikes)

    async def _could_not_place(self, refusal: Refused, waiting: Waiting) -> None:
        again = {
            "ORDER_CHANGED": "Something changed since I showed you this order, so I checked again.",
            "CONFIRMATION_EXPIRED": "That was a while ago, so I checked everything again.",
            "INVALID_CONFIRMATION": "I had to check that order again.",
            "CONFIRMATION_USED": "I had to check that order again.",
        }
        order_id = re.search(r"\bORD-\w+", refusal.message)
        if refusal.code == "CONFIRMATION_USED" and order_id:
            # The order went through, but our reply about it got lost.
            order = await self.tools.call("track_order", order_id=order_id[0])
            self.order_is(order)
            self.say(f"That order is already placed: {order['order_id']}. {order['message']}")
        elif refusal.code in again:
            self.say(again[refusal.code])
            await self.show_order()
        elif refusal.code == "TRY_AGAIN":
            self.memory.waiting = waiting
            self.say("I couldn't reach Twiggy just now. Say yes again in a few seconds.")
        else:
            raise refusal

    def order_is(self, order: dict) -> None:
        self.order = order
        self._emit("order", order)

    # --- What a model may do ---

    async def use(self, name: str, arguments: str) -> str:
        """Runs a tool call of the model, and returns what happened in short form."""
        try:
            sent = json.loads(arguments or "{}")
        except ValueError:
            sent = None
        if not isinstance(sent, dict):
            return "REFUSED. The arguments have to be a JSON object."
        sent = {key: value for key, value in sent.items() if value is not None}
        call = f"{name} {json.dumps(sent, sort_keys=True)}"
        if call in self._already_done:  # some models repeat a call, and "add" would count twice
            return f"You already did this. The result was:\n{self._already_done[call]}"
        try:
            result = await self._use(name, sent)
        except Refused as refusal:
            return f"REFUSED. {refusal.message}"
        except ValidationError as wrong:
            return f"REFUSED. Wrong input: {wrong.errors()[0]['msg']}."
        if name in ("search_restaurants", "get_menu", "add_to_cart"):
            self._already_done[call] = result
        return result

    async def _use(self, name: str, sent: dict) -> str:
        match name:
            case "search_restaurants" | "get_menu":
                return prompt.in_short(name, await self.find(name, sent))
            case "add_to_cart":
                change = _Change.model_validate(sent)
                dish_id = change.dish_id.strip().upper()
                if dish_id not in self._shown and dish_id not in self.said.upper():
                    raise Refused("UNKNOWN_DISH: Use a dish id that a tool gave you in this chat.")
                await self.change_cart(dish_id, change.quantity, change.mode)
                return prompt.cart_in_short(self.cart)
            case "view_cart":
                self.cart = await self.tools.call(name)
                return prompt.cart_in_short(self.cart)
            case "preview_order":
                await self.preview()
                return "Shown to the user."
            case "cancel_order" if not listen.MAY_CANCEL.search(self.said.lower()):
                raise Refused("NOT_ASKED: The user did not ask to cancel anything.")
            case "track_order" | "cancel_order":
                order = await self.tools.call(name, **sent)
                self.order_is(order)
                return prompt.in_short(name, order)
            case "ask_user":
                if self.cart_changed:
                    raise Refused("CART_CHANGED: Call preview_order. It asks for their yes.")
                if not self.may_ask:
                    raise Refused("ALREADY_ASKED: You asked last time. Now choose for them.")
                question = str(sent.get("question") or "What do you feel like?")
                self.ask(question, _texts(sent.get("options"))[:4])
                return "Asked."
            case "avoid_allergens":
                return self.avoid(_texts(sent.get("allergens")))
        raise Refused(f"UNKNOWN_TOOL: There is no tool called {name} here.")

    def avoid(self, named: list[str]) -> str:
        """Adds to what may not be in the food. Nothing a model does can take it away again."""
        tags = sorted({tag for name in named for tag in diet.allergens_named(name)})
        unknown = [name for name in named if not diet.allergens_named(name)]
        if set(tags) - set(self.memory.allergens):
            self.memory.allergens = sorted({*self.memory.allergens, *tags})
            self.rules_changed()
        text = f"Noted: {', '.join(tags)}." if tags else ""
        if unknown:
            text += f" The menus don't list {speak.listed(unknown)}. Tell them you can't check it."
        return text.strip() or "Nothing to note."

    def rules_changed(self) -> None:
        m = self.memory
        self._emit("noted", {"diet": m.diet, "allergens": m.allergens, "dislikes": m.dislikes})

    # --- At the end ---

    async def finish(self, show_order: bool = False) -> None:
        """Whatever was done or forgotten, a changed cart is always shown before anyone says yes."""
        if self.finished:
            return
        await self.settle_restaurant()
        if self.finished:
            return
        if self.order_comes_next or (show_order and self.cart["items"]):
            await self.show_order()
        elif self.cart_changed and not self.withdrew:
            self.say("Your cart is empty now. What would you like instead?")

    def remember_whose_idea(self) -> None:
        """A cart that holds only Genie's own idea can be replaced without asking first."""
        if self.cart_changed:
            now = _portions(self.cart)
            theirs = self.their_choice or self._cart_at_start.keys() & now.keys()
            self.memory.suggested = {} if theirs else now


class _Change(BaseModel):
    """The inputs of add_to_cart, as a model sends them."""

    dish_id: str
    quantity: int = 1
    mode: Literal["add", "set"] = "add"


def _texts(sent: object) -> list[str]:
    """A list of words, also from a model that sends "peanut, soy"."""
    items = sent if isinstance(sent, list) else str(sent or "").split(",")
    return [text for item in items if (text := str(item).strip())]


def _portions(cart: dict) -> dict[str, int]:
    return {line["dish_id"]: line["quantity"] for line in cart["items"]}


def _dishes_in(result: dict) -> tuple[list[dict], bool]:
    """All dishes in a search or menu reply, the best of each restaurant first."""
    if place := result.get("restaurant"):
        where = {"restaurant_id": place["restaurant_id"], "restaurant_name": place["name"]}
        return [d | where for d in result["dishes"]], True
    if not result["restaurants"]:
        return result["alternatives"], False
    ranked = [
        (rank, d | {"restaurant_id": r["restaurant_id"], "restaurant_name": r["name"]})
        for r in result["restaurants"]
        for rank, d in enumerate(r["matching_dishes"])
    ]
    return [d for _, d in sorted(ranked, key=lambda pair: pair[0])], True
