/** The shapes of the server's replies. They follow app/core/views.py. */

export type Diet = "veg" | "jain" | "eggetarian" | "nonveg";
export type VegType = "veg" | "egg" | "nonveg";

export interface Profile {
  email: string | null;
  name: string;
  city: string;
  area: string | null;
  address: string;
  diet: Diet;
  allergens: string[];
  budget: number | null;
}

export interface Persona {
  key: string;
  name: string;
  diet: Diet;
  allergens: string[];
  city: string;
  budget: number;
}

export interface Meta {
  cities: Record<string, string[]>;
  diets: Diet[];
  allergens: string[];
  people: Persona[];
}

export interface Session {
  token: string;
  user: Profile;
}

export interface Dish {
  dish_id: string;
  restaurant_id: string;
  name: string;
  price: number;
  veg_type: VegType;
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[];
  rating: number;
  prep_minutes: number;
  eta_minutes: number;
  why: string[];
}

/** As in a search, where the restaurant stands around it. */
export type SuggestedDish = Omit<Dish, "restaurant_id">;

export interface CatalogueDish extends Dish {
  /** Why this user can't have it, or null if they can. */
  blocked: string | null;
}

export interface Restaurant {
  restaurant_id: string;
  name: string;
  city: string;
  cuisine: string;
  rating: number;
  price_band: number;
  is_open: boolean;
  open_hours: string;
  distance_km: number;
  eta_minutes: number;
}

export interface Catalogue {
  city: string;
  restaurants: Restaurant[];
  dishes: CatalogueDish[];
}

export interface PlannedDish extends SuggestedDish {
  quantity: number;
  /** The strictest diet among those who eat it. */
  picked_for: Diet;
}

/** Food for several people from one kitchen. */
export interface Meal {
  restaurant_id: string;
  restaurant_name: string;
  cuisine: string;
  rating: number;
  dishes: PlannedDish[];
  /** What could take the place of one of them. */
  others: SuggestedDish[];
  total: number;
  /** For one person. */
  each: number;
  eta_minutes: number;
  /** Such as "Lowest price", of all these meals. */
  best_at: string[];
  why: string[];
}

/** A meal that Genie shows. */
export type PlanChoice = Omit<Meal, "others">;

export interface Meals {
  people: number;
  meals: Meal[];
  /** Only when nothing fits: how these are different. */
  note: string | null;
}

/** What suits the weather, the hour and this person. */
export interface Ideas {
  weather: { kind: "rain" | "heat" | "cold"; says: string } | null;
  searches: string[];
  /** For Genie. */
  messages: string[];
}

export interface DishMatches {
  understood_as: string | null;
  dish_ids: string[];
  closest: string[];
  blocked_matches: { name: string; reason: string }[];
  note: string | null;
}

export interface CartLine {
  dish_id: string;
  name: string;
  veg_type: VegType;
  quantity: number;
  unit_price: number;
  line_total: number;
}

export interface CartDish extends CartLine {
  spice_level: number;
}

export interface Cart {
  restaurant_id: string | null;
  restaurant_name: string | null;
  items: CartDish[];
  total: number;
  contains: string[];
  eta_minutes: number | null;
  budget: number | null;
  over_budget_by: number;
  note: string | null;
}

export interface Preview {
  confirmation_id: string;
  expires_at: string;
  restaurant_id: string;
  restaurant_name: string;
  items: CartLine[];
  total: number;
  contains: string[];
  delivery_address: string;
  eta_minutes: number;
  over_budget_by: number;
  needs_second_yes: boolean;
  is_second_check: boolean;
  summary: string;
}

export type OrderStatus =
  "PLACED" | "ACCEPTED" | "PREPARING" | "OUT_FOR_DELIVERY" | "DELIVERED" | "CANCELLED";

export interface Order {
  order_id: string;
  status: OrderStatus;
  message: string;
  restaurant_id: string;
  restaurant_name: string;
  items: CartLine[];
  total: number;
  delivery_address: string;
  placed_at: string;
  eta_minutes: number;
  minutes_left: number;
  can_cancel: boolean;
  timeline: { status: OrderStatus; at_minute: number; reached: boolean }[];
}

/** A cart that was filled from a past order. */
export interface Refilled {
  cart: Cart;
  /** Which of its dishes can't be had now, and why. */
  left_out: string[];
}

export interface PlacedOrder {
  status: "placed" | "needs_second_yes";
  order_id: string | null;
  order: Order | null;
}

/** A dish on one of Genie's cards. It comes from a search, so it names its restaurant. */
export interface CardDish extends Omit<Dish, "why"> {
  restaurant_name: string;
  why?: string[];
}

export interface ToolCall {
  type: "tool";
  id: number;
  name: string;
  arguments: Record<string, unknown>;
  /** "running", "ok", or the code of a refusal. */
  status: string;
  /** What came back, in a few words. */
  result?: string;
  ms?: number;
}

export type ChatEvent =
  | { type: "text"; text: string }
  | ToolCall
  | { type: "dishes"; dishes: CardDish[]; exact: boolean }
  | { type: "meals"; meals: PlanChoice[]; people: number; eaters: Partial<Record<Diet, number>> }
  | ({ type: "cart" } & Cart)
  | ({ type: "preview" } & Preview)
  | ({ type: "order" } & Order)
  | { type: "question"; question: string; options: string[] }
  | { type: "noted"; diet: Diet; allergens: string[]; dislikes: string[] }
  | { type: "done"; ms: number; models: { name: string; tokens_in: number; tokens_out: number }[] };

export interface ChatLine {
  role: "user" | "genie";
  text: string;
  events: ChatEvent[];
}

export interface Conversation {
  lines: ChatLine[];
  answering: boolean;
}
