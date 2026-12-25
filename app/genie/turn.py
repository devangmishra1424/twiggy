"""What can happen while Genie answers one message.

The model, the simple commands and the plain rules all act through this class. So each check is
written once, and none of the three can skip it.
"""

import json
import re
from collections import Counter
from collections.abc import Container, Iterable
from typing import Literal, NamedTuple

from pydantic import BaseModel, ValidationError

from app import db
from app.core import catalog, diet, hindi, menus, wording
from app.core.cart import MAX_QUANTITY
from app.core.match import answers_to, named_places
from app.core.recommend import base_name
from app.core.views import rupees
from app.core.wishes import MEAT, Wishes, describe, food_words, tokens
from app.genie import group, listen, named, phrases, prompt, speak
from app.genie.memory import Memory, Situation, Undo, Waiting, cart_now, order_in_question
from app.genie.models import Reply
from app.genie.tools import Emit, Refused, Tools

CARDS = 6
_PER_PERSON = re.compile(
    r"\b(?:each|apiece|per (?:person|head|plate|portion|dish|piece))\b|\d a (?:head|plate|piece)\b"
)
# "Paneer tikka with naan" and "a full meal" can be more than one dish.
_SEVERAL = re.compile(r"\b(?:and|with|plus|aur|both|different|meal)\b|[&+]")
_OF_THESE = re.compile(r"\b(?:which|these|those|them|ones?)\b")


class Wanted(NamedTuple):
    """The whole request, from all messages about it: "two dosas", and then "under 300 please"."""

    text: str
    wishes: Wishes
    counts: dict[str, int]  # portions of each dish they named
    portions: int  # of a dish they did not name, as in "dinner for two"
    in_all: int
    limits: dict[str, int]  # for a search: what one portion may cost
    too_many: bool

    def portions_of(self, name: str) -> int:
        """`name` is from the menu."""
        if len(self.counts) == 1:
            return self.in_all
        words = set(tokens(name))
        fitting = (n for dish, n in self.counts.items() if set(tokens(dish)) <= words)
        return next(fitting, self.portions)


class Turn:
    def __init__(self, now: Situation, tools: Tools, said: str, emit: Emit):
        self.user, self.memory, self.history, self.cart, self.usual, self.for_friends = now
        self.tools, self.message = tools, said
        self.said = phrases.corrected(hindi.in_latin(said))
        self.waiting, self.memory.waiting = self.memory.waiting, None  # for this message
        self.wants: list[str] = []  # after Genie asked if they want it or not
        self.leaves_out: set[str] = set()  # allergens or fish, as they did not clearly want them
        self.read(self.said)
        self._back_to_their_own_diet()
        self.may_ask = not self.memory.asked  # never two open questions in a row
        self.memory.asked = False
        if listen.ALSO.search(self.said.lower()):
            self.memory.suggested = {}  # "also a raita" takes up what is in the cart

        self.text = ""
        self.replies: list[Reply] = []  # of the models, for the evals
        self.no_model = False  # one was needed, and all were resting. Also for the evals.
        self.finished = False  # after a preview, a question or an order, nothing may follow
        self.found: dict[str, dict] = {}  # dish cards by id, from the searches for this message
        self.exact = True  # these are what they asked for, and not only the closest
        self._cards_fit = False  # the cards shown for this message are such ones
        self.nothing_fits = False  # by code's own search, whatever a model finds after that
        self._why_not = ""  # the reason, from the last search that found only substitutes
        self.explained = False  # why it is this dish
        self.withdrew = False  # took back its own idea, as it breaks a rule they named
        self.proposed: dict | None = None  # what a model adds, though they have to agree first
        self.order: dict | None = None  # that a tool has just shown
        self.their_choice = False  # they picked it themselves, so it is not just Genie's idea
        self.goes_on = False  # there is more to do before the order is shown
        self._new_paragraph = False
        self._emit = emit
        self._cart_at_start = portions_in_cart(self.cart)
        self._cart_for_model = portions_in_cart(self.cart)
        # Ids that a tool has shown. A model that makes one up may hit a real dish, just not the
        # one it talks about.
        self._shown = {d["dish_id"] for d in [*self.memory.in_view, *self.cart["items"]]}
        self.last_order = order_in_question(now.history)
        self.just_ordered = self.last_order is not None
        self._already_done: dict[str, str] = {}
        self._from_elsewhere: dict[str, int] = {}  # refused, as the cart has another restaurant

    def read(self, request: str) -> None:
        """Finds out what they want. `request` is what they said, or its translation."""
        self.request = request
        dinner_for = self.waits_for("quantity") and not self.waiting.foods  # and not "2 of what?"
        self.group = group.read(
            request,
            planning=self.planning,
            so_far=self.memory.plan.people if self.memory.plan else None,
            before=self.waiting.quantity if dinner_for else None,
            refines=bool(self.memory.last_request),
        )
        self.wishes = catalog.understand(self.group.text if self.group else request)
        allergens = self.leaves_out & {*diet.ALLERGENS}
        self.wishes.avoid_allergens = sorted({*self.wishes.avoid_allergens, *allergens})
        self.wishes.avoid_words += self.leaves_out - allergens - {*self.wishes.avoid_words}
        self.wanted_place = named_places(request, menus.current().restaurants)
        self.only_looks = listen.only_looks(request)
        # "Under 300" is about the whole order, unless they say "each".
        per_person = _PER_PERSON.search(request.lower())
        self.new_limit = None if per_person else self.wishes.max_price
        yes_or_no = listen.says_yes(self.said) or listen.says_no(self.said)
        self.names_nothing = yes_or_no or not (
            self.wishes.unknown
            or self.wishes.cannot_check
            or self.wishes.unstated
            or describe(self.wishes)
            or self.wanted_place.label
        )

    def go_on_with(self, words: str) -> None:
        """What they had asked for before Genie's question is their message now."""
        self.said = self.message = words
        self.waiting, self.last_order, self.just_ordered = None, None, False
        self.read(words)

    def wanted(self) -> Wanted:
        text = self.memory.last_request or self.request
        wishes = catalog.understand(text)
        portions = wishes.people or 1
        if self.waits_for("quantity") and not self.wishes.people:  # "2 of what?"
            portions = self.waiting.quantity
        counts = {dish: wishes.portions.get(dish, portions) for dish in wishes.dishes}
        too_many = max([portions, *counts.values()]) > MAX_QUANTITY
        portions = min(portions, MAX_QUANTITY)
        counts = {dish: min(n, MAX_QUANTITY) for dish, n in counts.items()}
        in_all = (max if wishes.either else sum)(counts.values() or [portions])
        each = (self.new_limit or 0) // in_all
        limits = {"max_price": each} if each else {}
        return Wanted(text, wishes, counts, portions, in_all, limits, too_many)

    @property
    def names_something_new(self) -> bool:
        """Food or a restaurant that is neither on the screen nor in the cart. Whatever a model
        says about it without a search is made up."""
        if listen.asks_about_it(self.said):
            return False
        a_mood = self.wishes.tastes or self.wishes.like or self.wishes.weather
        if a_mood and not _OF_THESE.search(self.said.lower()):
            return True  # "something crunchy as well", unlike "which one is crunchy?"
        if self.names_nothing:
            return False
        cards = self.memory.in_view
        in_view = {self.cart["restaurant_id"], *(dish["restaurant_id"] for dish in cards)}
        if self.wanted_place.places and not any(p.id in in_view for p in self.wanted_place.places):
            return True
        nothing_in_view = not (cards or self.cart["items"])
        return nothing_in_view or self.not_in_view(self.wishes.dishes)

    def not_in_view(self, dishes: list[str]) -> bool:
        """Whether one of these names is neither on the screen nor in the cart."""
        ids = [dish["dish_id"] for dish in [*self.memory.in_view, *self.cart["items"]]]
        return any(not any(_is_a(i, name) for i in ids) for name in dishes)

    @property
    def most_spice(self) -> int | None:
        """They asked for something mild, or had a dish swapped for a milder one."""
        said = catalog.understand(self.memory.last_request).max_spice_level
        both = [level for level in (said, self.memory.max_spice) if level is not None]
        return min(both, default=None)

    def waits_for(self, *kinds: str) -> bool:
        """Whether the last message of Genie ended with this kind of question."""
        return self.waiting is not None and self.waiting.kind in kinds

    @property
    def planning(self) -> bool:
        """They talk about a meal for several people."""
        return self.memory.plan is not None and self.memory.plan.is_on

    def leave_the_plan(self) -> None:
        """They have moved on to single dishes. Who eats what is kept for the next plan."""
        if plan := self.memory.plan:
            plan.is_on, plan.meals = False, []
        self._back_to_their_own_diet()

    def _back_to_their_own_diet(self) -> None:
        """ "I'm vegetarian" counts for every dish again, once nothing in the cart is for the
        friends who eat everything."""
        m = self.memory
        dishes = [menus.current().dish[line["dish_id"]] for line in self.cart["items"]]
        if not self.planning and all(diet.fits_diet(m.own_diet, dish) for dish in dishes):
            m.diet, m.own_diet = diet.stricter(m.diet, m.own_diet), "nonveg"

    @property
    def cart_changed(self) -> bool:
        return portions_in_cart(self.cart) != self._cart_at_start

    @property
    def taken_out(self) -> set[str]:
        """The dishes that were in the cart when this message came."""
        return self._cart_at_start.keys() - portions_in_cart(self.cart).keys()

    def hand_over(self) -> None:
        """What code did up to here is not the work of the model that comes next."""
        self._cart_for_model = portions_in_cart(self.cart)

    @property
    def model_changed_cart(self) -> bool:
        return portions_in_cart(self.cart) != self._cart_for_model

    @property
    def only_an_idea(self) -> bool:
        """The cart holds just what Genie proposed, and they have not taken it up yet."""
        return bool(self.cart["items"]) and portions_in_cart(self.cart) == self.memory.suggested

    @property
    def order_comes_next(self) -> bool:
        """This answer ends with the order and "Shall I place it?", so it can't ask anything else.
        After two questions, nobody knows what a yes means."""
        still_waiting = self.waits_for("order") and not self.found
        return bool(self.cart["items"]) and (self.cart_changed or still_waiting)

    @property
    def only_substitutes(self) -> bool:
        """Nothing is quite what they asked for."""
        return self.nothing_fits or bool(self.found and not self.exact)

    @property
    def has_to_agree(self) -> bool:
        """Before a model adds a dish: they only look around, or it is not what they asked for.
        Someone who has an order going sees every change to it before they say yes."""
        changes_an_order = self.cart["items"] or (self._cart_at_start and not self.withdrew)
        return self.only_looks or (self.only_substitutes and not changes_an_order)

    @property
    def only_the_order_is_missing(self) -> bool:
        """They want one dish, and it has just been added. Showing the order needs no model, and
        the free ones allow only so many calls a day."""
        if self._cart_at_start or len(self.cart["items"]) != 1:
            return False
        want, line = self.wanted(), self.cart["items"][0]
        dishes, one_of_them = want.wishes.dishes, want.wishes.either
        several = _SEVERAL.search(want.text.lower()) or (len(dishes) > 1 and not one_of_them)
        too_dear = self.new_limit and self.cart["total"] > self.new_limit
        if several or want.wishes.unknown or too_dear:
            return False
        right_dish = (any if one_of_them else all)(_is_a(line["dish_id"], d) for d in dishes)
        return right_dish and line["quantity"] == want.portions_of(line["name"])

    def above_their_limit(self, dish: dict) -> bool:
        """What they have just named is firm, for all portions together."""
        if self.new_limit is None:
            return False
        return dish["price"] * self.wanted().portions_of(dish["name"]) > self.new_limit

    # --- Talking ---

    def say(self, sentence: str) -> None:
        """A sentence written by code. It gets its own paragraph."""
        self.new_paragraph()
        self._write(sentence)
        self.new_paragraph()

    def say_why(self, picked: list[dict], place: str) -> None:
        self.say(speak.why_picked(picked, place))
        self.explained = True

    def say_why_nothing_fits(self, result: dict, want: Wanted) -> None:
        """`result` is of a search with their own words."""
        if self.nothing_fits:  # said already, if a model gave up after that
            return
        self.nothing_fits = True
        why = wording.for_person(result["note"] or "")
        if want.in_all > 1 and want.limits:
            each, limit = rupees(want.limits["max_price"]), rupees(self.new_limit)
            why = f"For {want.in_all} portions within {limit}, one can cost {each}. {why}"
        self.say(why or "Nothing like that fits what you told me.")

    def _say_why_not(self) -> None:
        """Why they don't get what they asked for, if a model did not explain it."""
        if self._why_not and not self.text:
            self.say(self._why_not)

    def new_paragraph(self) -> None:
        self._new_paragraph = bool(self.text)

    def write(self, piece: str) -> None:
        """A piece of what a model says."""
        self.explained = self.explained or bool(self.found)
        self._write(piece)

    def _write(self, piece: str) -> None:
        if self._new_paragraph:
            piece, self._new_paragraph = "\n\n" + piece.lstrip(), False
        elif not self.text:
            piece = piece.lstrip()
        self.text += piece
        self._emit("text", {"text": piece})

    def ask(self, question: str, options: list[str], waiting: Waiting | None = None) -> None:
        waiting = waiting or Waiting(kind="choice", options=options)
        self.memory.waiting, self.memory.asked = waiting, waiting.is_open
        self._emit("question", {"question": question, "options": options})
        self.say(question)
        self.finished = True

    def _admit_what_is_missing(self) -> None:
        """A search for "truffle dosa" finds other dosas, and a model may keep that to itself."""
        missing = [word for word in self.wishes.unknown if word not in self.text.lower()]
        if missing and self.found:
            self.say(f"No menu mentions {speak.quoted(missing, 'or')}.")

    def let_them_choose(
        self, instead: dict[str, int] | None = None, these: str = "Here is what fits best."
    ) -> None:
        """`instead` holds what is taken out once they have chosen."""
        self._admit_what_is_missing()
        question = "Which one would you like instead?" if instead else "Which one shall I add?"
        waiting = Waiting(kind="card", dishes=instead or {})
        self.ask(f"{these} {question}", [], waiting)

    def which_meal(self, before: str = "", options: list[str] | None = None) -> None:
        """`options` are the meals themselves, unless there is something better to suggest."""
        meals = self.memory.plan.meals
        names = [f"The meal from {meal['restaurant_name']}" for meal in meals]
        if len(meals) == 1:
            question, options = "Shall I take it?", ["Yes, take it", *(options or [])]
        else:
            question, options = "Which one shall I take?", options or names
        waiting = Waiting(kind="meal", meal=1 if len(meals) == 1 else 0)
        self.ask(f"{before} {question}".strip(), options, waiting)

    def offer(self, dish: dict, question: str = "Shall I add {}?") -> None:
        """A yes to the question adds the dish, without a model."""
        self.put_first([dish])
        self._say_why_not()
        self._admit_what_is_missing()
        portions = self.wanted().portions_of(dish["name"])
        what = dish["name"] if portions == 1 else f"{portions} x {dish['name']}"
        price = rupees(dish["price"] * portions)
        what = f"{what} from {dish['restaurant_name']} for {price}"
        elsewhere = dish["restaurant_id"] != self.cart["restaurant_id"]
        if self.cart["items"] and elsewhere and not self.only_an_idea:
            self.ask_to_switch(what, {dish["dish_id"]: portions})
            return
        self.ask(
            question.format(what),
            ["Yes, add it", "No, something else"],
            Waiting(kind="add", dishes={dish["dish_id"]: portions}),
        )

    def ask_to_switch(self, what: str, dishes: dict[str, int]) -> None:
        too = " Your friends' dishes go, too." if self.for_friends else ""
        self.ask(
            f"Your cart has food from {self.cart['restaurant_name']}, and an order comes from one "
            f"restaurant.{too} Shall I empty it and add {what}?",
            ["Yes, switch", "No, keep my cart"],
            Waiting(kind="add", dishes=dishes, new_cart=True),
        )

    # --- Finding food ---

    async def find(self, tool: str, wanted: dict, skip: Container[str] = ()) -> dict:
        """Searches, and adds what the user said wherever a model left it out.

        `skip` holds ids of dishes that they have seen already.
        """
        limits = {"max_price": self.new_limit}
        if tool == "search_restaurants":
            limits["max_eta_minutes"] = self.wishes.max_eta_minutes
            limits["min_rating"] = self.wishes.min_rating
        wanted |= {name: said for name, said in limits.items() if said and not wanted.get(name)}
        result = await self.look_up(tool, wanted, self.wishes, skip)
        dishes, exact = dishes_in_reply(result)
        place = result.get("restaurant")
        if place and not (place["is_open"] and place["city"] == self.user.city):
            dishes = []  # a model may read that menu, but nothing on it can be ordered
        self._shown |= {d["dish_id"] for d in dishes}
        if dishes:
            self.found |= {d["dish_id"]: d for d in dishes}
            asked = catalog.understand(str(wanted.get("query") or ""))
            in_their_order = wanted.get("sort_by") or asked.sort_by
            ordered = dishes if in_their_order else varied(dishes)
            # A model's own search may name a higher price than they did, or no time.
            fitting = self._within_their_limits(ordered) if exact else []
            if fitting:
                self._show(fitting[:CARDS], True)
            elif not self._cards_fit:  # near matches don't push away what does fit
                self._show(ordered[:CARDS], False)
            self.exact = exact
            self._why_not = "" if exact else wording.for_person(result["note"] or "")
        return result

    async def look_up(
        self, tool: str, wanted: dict, said: Wishes, skip: Container[str] = ()
    ) -> dict:
        """Searches with the rules of this chat and those in `said`, and shows nothing."""
        wanted = {**wanted, "query": self._with_their_rules(str(wanted.get("query") or ""), said)}
        if self.memory.max_spice is not None:
            wanted.setdefault("max_spice_level", self.memory.max_spice)
        return self._that_they_can_have(await self.tools.call(tool, **wanted), skip)

    def show_together(self, table: BaseModel) -> None:
        self._emit("together", table.model_dump(mode="json"))

    def show_meals(self, meals: list[dict], **about) -> None:
        self.memory.plan.meals = meals
        self.memory.on_screen = []
        self._shown |= {dish["dish_id"] for dish in self.memory.in_view}
        self._emit("meals", {"meals": meals, **about})

    def show_cards(self, dishes: list[dict]) -> None:
        """Dishes that `look_up` has found."""
        self._shown |= {dish["dish_id"] for dish in dishes}
        self.found |= {dish["dish_id"]: dish for dish in dishes}
        self._show(dishes[:CARDS], exact=True)
        self.exact = True

    def _show(self, cards: list[dict], exact: bool) -> None:
        self.leave_the_plan()
        self._cards_fit = exact
        self.memory.on_screen = cards
        self.memory.seen += [d["dish_id"] for d in cards if d["dish_id"] not in self.memory.seen]
        self._emit("dishes", {"dishes": cards, "exact": exact})

    def _within_their_limits(self, dishes: list[dict]) -> list[dict]:
        """Those that keep to the price, time and rating that they have just named."""
        time, rating = self.wishes.max_eta_minutes, self.wishes.min_rating
        return [
            dish
            for dish in dishes
            if not self.above_their_limit(dish)
            and not (time and dish["eta_minutes"] > time)
            and not (rating and dish["rating"] < rating)
        ]

    def _cards(self) -> dict[str, dict]:
        """What they can see now, and what has been found since. All of it fits their rules."""
        cards = {dish["dish_id"]: dish for dish in self.memory.on_screen} | self.found
        return {id_: dish for id_, dish in cards.items() if not self.against_chat_rules(id_)}

    def dishes_in(self, text: str) -> list[dict]:
        """The dish cards that a model's text speaks of."""
        return speak.dishes_named_in(text, list(self._cards().values()))

    def put_first(self, dishes: list[dict]) -> None:
        """So that "the first one" means the same on the screen and in the text."""
        if self._cards_fit:  # one that a model only mentions, as too dear, joins no such cards
            dishes = self._within_their_limits(dishes)
        ids = {dish["dish_id"] for dish in dishes}
        others = [dish for dish in self.memory.on_screen if dish["dish_id"] not in ids]
        cards = [*dishes, *others][:CARDS]
        if self.found and cards != self.memory.on_screen:
            self._show(cards, self._cards_fit)
        else:
            self.memory.on_screen = cards

    def _with_their_rules(self, query: str, said: Wishes) -> str:
        """ "Biryani" becomes "biryani, only vegetarian, no peanut" if that is what they said."""
        has, needed = catalog.understand(query), self.memory.diet
        # In "a chicken biryani and a veg biryani", the veg is only about the second one.
        if said.diet_for_all or not any(MEAT & set(dish.split()) for dish in said.dishes):
            needed = diet.stricter(needed, said.diet or "nonveg")
        missing = []
        asked_for = (has.diet_for_all and has.diet) or "nonveg"
        if diet.stricter(asked_for, needed) != asked_for:
            missing.append(f"only {diet.DIET_NAMES[needed].lower()}")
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
            async with db.reading() as session:
                cart, self.for_friends = await cart_now(session, self.user)
            self._cart_is(cart, portions_in_cart(self.cart))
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
        kept = portions_in_cart(self.cart)
        if cart["restaurant_id"] != self.cart["restaurant_id"]:
            kept = {}
        already = kept.get(dish_id, 0) if mode == "add" else 0
        self._cart_is(cart, kept | {dish_id: already + quantity})
        self._shown |= {line["dish_id"] for line in cart["items"]}
        self._emit("cart", cart | {"note": wording.note_for_person(cart["note"])})

    def _cart_is(self, cart: dict, own: dict[str, int]) -> None:
        """`own` is what Genie expects in the cart now. All else was changed by a friend or on the
        page while Genie was thinking, and it counts as if it had been so from the start."""
        now = portions_in_cart(cart)
        more, less = Counter(now) - Counter(own), Counter(own) - Counter(now)
        self._cart_at_start = dict(Counter(self._cart_at_start) + more - less)
        self._cart_for_model = dict(Counter(self._cart_for_model) + more - less)
        self.cart = cart

    async def add_all(
        self, dishes: dict[str, int], mode: str = "add", new_cart: bool = False
    ) -> bool:
        """False if they come from another restaurant than what is in the cart."""
        for dish_id, quantity in dishes.items():
            try:
                await self.change_cart(dish_id, quantity, mode, new_cart=new_cart)
            except Refused as refusal:
                if refusal.code != "DIFFERENT_RESTAURANT":
                    raise
            new_cart = False
        return not self._from_elsewhere

    async def take_out(self, dish_ids: Iterable[str]) -> None:
        for dish_id in list(dish_ids):
            await self.change_cart(dish_id, 0, "set")

    async def exchange(self, line: dict, dish_id: str, quantity: int = 0) -> None:
        """Puts another dish in the place of one in the cart. The same dish on a friend's plate
        stays, unless it is all there is."""
        theirs = self.for_friends.get(line["dish_id"], 0)
        own = line["quantity"] - theirs or line["quantity"]
        await self.change_cart(line["dish_id"], line["quantity"] - own, "set")
        await self.add_all({dish_id: quantity or own})

    def in_cart(self, words: str) -> list[dict]:
        """The dishes in the cart that "the masala dosa" can mean, or "just the dosa" after a
        question."""
        kinds = {"name", "keep"} if self.waits_for("quantity") else {"name"}
        for meant in named.readings(words, self.cart["items"]):
            if (about := phrases.read_about(meant.sentence, True)) and about.kind in kinds:
                return meant.lines
        return []

    async def settle_restaurant(self) -> None:
        """Asks before a cart that someone filled is emptied for another restaurant."""
        wanted, self._from_elsewhere = self._from_elsewhere, {}
        wanted = {d: n for d, n in wanted.items() if not self.against_chat_rules(d)}
        if wanted and not self.cart["items"]:
            # A model may add the new dish first and take the old one out after that.
            await self.add_all(wanted)
        elif wanted:
            self._admit_what_is_missing()
            menu = menus.current()
            dishes = [menu.dish[dish_id] for dish_id in wanted]
            places = {menu.restaurant(dish.restaurant_id).name for dish in dishes}
            place = f" from {places.pop()}" if len(places) == 1 else ""
            self.ask_to_switch(speak.listed(dish.name for dish in dishes) + place, wanted)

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
            return f"does not fit the {diet.DIET_NAMES[m.diet]} diet {who} named in this chat"
        return None

    async def withdraw(self) -> bool:
        """Takes out what Genie itself proposed, if it breaks a rule that they have just named.
        True if nothing is left, so that they need another idea."""
        broken = [x for x in self.cart["items"] if self.against_chat_rules(x["dish_id"])]
        if not (self.only_an_idea and broken):
            return False
        if self.planning:  # a meal for four is no meal any more without the main dish
            broken = self.cart["items"]
        names = speak.listed(line["name"] for line in broken)
        await self.take_out(line["dish_id"] for line in broken)
        self.say(f"Then {names} {'is' if len(broken) == 1 else 'are'} out.")
        self.withdrew = not self.cart["items"]
        return self.withdrew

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
        new = portions_in_cart(self.cart).keys() - self._cart_at_start.keys()
        picked = [dish for dish_id, dish in self.found.items() if dish_id in new]
        if picked and not (self.explained or self.their_choice):  # a model often says nothing
            self._say_why_not()
            self.say_why(picked, preview["restaurant_name"])
        self._admit_what_is_missing()
        self.memory.waiting = Waiting(kind="order", confirmation_id=preview["confirmation_id"])
        self._emit("preview", preview)
        self.say(preview["summary"])
        self.finished = True

    async def show_order(self) -> None:
        """The preview when code asks for it, so a refusal needs an answer for the user."""
        if self.goes_on:
            return
        try:
            await self.preview()
        except Refused as refusal:
            if refusal.code != "OVER_LIMIT":
                raise
            self.ask(
                f"{wording.for_person(refusal.message)} Shall I show you the order anyway?",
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
        self.cart, self._cart_at_start = {**self.cart, "items": [], "total": 0}, {}
        # The next request starts from a clean slate, apart from what they can't eat.
        m = self.memory
        eats = diet.stricter(m.diet, m.own_diet)
        self.memory = Memory(diet=eats, allergens=m.allergens, dislikes=m.dislikes)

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
                card = self._cards().get(dish_id)
                is_new = change.quantity and dish_id not in portions_in_cart(self.cart)
                if card and is_new and self.has_to_agree:
                    self.proposed = self.proposed or card
                    return "The user has to agree first, so they are asked."
                await self.change_cart(dish_id, change.quantity, change.mode)
                return prompt.cart_in_short(self.cart)
            case "view_cart":
                self._cart_is(await self.tools.call(name), portions_in_cart(self.cart))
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
                possible = {o: self._can_have(o) for o in _texts(sent.get("options"))}
                if self.only_substitutes and True not in possible.values():
                    raise Refused("NOTHING_FITS: Offer them the closest alternative, by its name.")
                self.ask(question, [o for o in possible if possible[o] is not False][:4])
                return "Asked."
            case "avoid_allergens":
                return self.avoid(_texts(sent.get("allergens")))
        raise Refused(f"UNKNOWN_TOOL: There is no tool called {name} here.")

    def _can_have(self, option: str) -> bool | None:
        """Whether an answer that a model suggests is food that they can order here. None if it
        names no food, such as "Mild"."""
        wish, menu = catalog.understand(option), menus.current()
        if not (wish.dishes or wish.unknown):
            return None
        named = [set(tokens(name)) for name in wish.dishes]
        return any(
            any(words <= food_words(dish.name, place.cuisine) for words in named)
            and not diet.why_blocked(self.user, dish)
            and not self.against_chat_rules(dish.id)
            for place in menu.in_city(self.user.city)
            if place.is_open
            for dish in menu.dishes[place.id]
        )

    def avoid(self, named: list[str]) -> str:
        """Adds to what may not be in the food. Nothing a model does can take it away again."""
        tags = sorted({tag for name in named for tag in diet.allergens_named(name)})
        unknown = [name for name in named if not diet.allergens_named(name)]
        if set(tags) - set(self.memory.allergens):
            self.memory.allergens = sorted({*self.memory.allergens, *tags})
            self.rules_changed()
            if self.proposed and self.against_chat_rules(self.proposed["dish_id"]):
                self.proposed = None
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
        if self.finished or self.goes_on:
            return
        await self.settle_restaurant()
        if self.finished:
            return
        if self.order_comes_next or (show_order and self.cart["items"]):
            await self.show_order()
        elif self.cart_changed and not self.withdrew:
            self.say("Your cart is empty now. What would you like instead?")

    def remember_whose_idea(self) -> None:
        """A cart that holds only Genie's own idea can be replaced without asking first. So can
        one with a planned meal, by another meal."""
        if not self.cart_changed:
            return
        now, plan = portions_in_cart(self.cart), self.memory.plan
        theirs = self.their_choice or self._cart_at_start.keys() & now.keys()
        self.memory.suggested = {} if theirs else now
        self.memory.undo = Undo(before=self._cart_at_start, after=now)
        if plan and now in map(portions_in, plan.meals):
            plan.taken = now
        else:
            self.leave_the_plan()


class _Change(BaseModel):
    """The inputs of add_to_cart, as a model sends them."""

    dish_id: str
    quantity: int = 1
    mode: Literal["add", "set"] = "add"


def _texts(sent: object) -> list[str]:
    """A list of words, also from a model that sends "peanut, soy"."""
    items = sent if isinstance(sent, list) else str(sent or "").split(",")
    return [text for item in items if (text := str(item).strip())]


def _is_a(dish_id: str, name: str) -> bool:
    """Whether a dish answers to "dosa" or "south indian"."""
    if (dish := menus.current().dish.get(dish_id)) is None:
        return False
    cuisine = menus.current().restaurant(dish.restaurant_id).cuisine
    return set(tokens(name)) <= food_words(dish.name, cuisine)


def portions_in(meal: dict) -> dict[str, int]:
    return {dish["dish_id"]: dish["quantity"] for dish in meal["dishes"]}


def portions_in_cart(cart: dict) -> dict[str, int]:
    return {line["dish_id"]: line["quantity"] for line in cart["items"]}


def varied(dishes: list[dict]) -> list[dict]:
    """Different dishes first: a second kitchen's rasmalai waits until everything else has had a
    card. Within that, the order stays as it was."""
    seen: Counter[str] = Counter()
    turns = []
    for dish in dishes:
        kind = base_name(dish["name"])
        turns.append(seen[kind])
        seen[kind] += 1
    return [dish for _, dish in sorted(zip(turns, dishes, strict=True), key=lambda pair: pair[0])]


def dishes_in_reply(result: dict) -> tuple[list[dict], bool]:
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
