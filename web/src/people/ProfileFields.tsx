import { useMeta } from "../api/queries";
import type { Diet, Profile } from "../api/types";
import { DishArt } from "../art/DishArt";
import { Field, INPUT, SELECT } from "../ui/Field";
import { DIETS, plain } from "../ui/format";
import { Toggle } from "../ui/Toggle";

/** The profile while it is being filled in. */
export interface ProfileForm {
  name: string;
  city: string;
  area: string;
  address: string;
  diet: Diet;
  allergens: string[];
  budget: string;
}

export const formOf = (me: Profile): ProfileForm => ({
  ...me,
  area: me.area ?? "",
  budget: me.budget?.toString() ?? "",
});

/** As the server wants it. */
export const sent = (form: ProfileForm) => ({
  name: form.name,
  city: form.city,
  area: form.area || null,
  address: form.address,
  diet: form.diet,
  allergens: form.allergens,
  budget: form.budget ? Number(form.budget) : null,
});

interface Props {
  form: ProfileForm;
  onChange: (changed: Partial<ProfileForm>) => void;
}

export type Food = Pick<ProfileForm, "diet" | "allergens">;

interface FoodProps {
  form: Food;
  onChange: (changed: Partial<Food>) => void;
  /** What an allergy does. */
  hint?: string;
}

export const HEADING = "mb-3 font-display text-xl font-bold";

const PICTURES: Record<Diet, string> = {
  veg: "Paneer Butter Masala",
  jain: "Jeera Rice",
  eggetarian: "Egg Biryani",
  nonveg: "Fish Fry",
};

export function FoodFields({
  form,
  onChange,
  hint = "A dish with one of these can't be ordered, neither by you nor by Genie.",
}: FoodProps) {
  const { data: meta } = useMeta();
  return (
    <>
      <fieldset>
        <legend className={HEADING}>What do you eat?</legend>
        <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
          {(Object.keys(DIETS) as Diet[]).map((diet) => (
            <label
              key={diet}
              className="relative flex flex-col items-center rounded-2xl border-2 border-line bg-white p-3 text-center transition hover:border-leaf-300 has-checked:border-leaf-600 has-checked:bg-leaf-100 has-focus-visible:outline-3 has-focus-visible:outline-turmeric-500"
            >
              <input
                type="radio"
                name="diet"
                value={diet}
                checked={form.diet === diet}
                onChange={() => onChange({ diet })}
                className="absolute opacity-0"
              />
              <DishArt name={PICTURES[diet]} className="mb-2 w-20" />
              <span className="font-semibold">{DIETS[diet].name}</span>
              <span className="text-sm leading-snug text-muted">{DIETS[diet].meaning}</span>
            </label>
          ))}
        </div>
      </fieldset>
      <fieldset>
        <legend className={HEADING}>Any allergies?</legend>
        <p className="-mt-2 mb-3 text-muted">{hint}</p>
        <div className="flex flex-wrap gap-2">
          {meta?.allergens.map((allergen) => (
            <Toggle
              key={allergen}
              on={form.allergens.includes(allergen)}
              onChange={(isOn) =>
                onChange({
                  allergens: isOn
                    ? [...form.allergens, allergen]
                    : form.allergens.filter((other) => other !== allergen),
                })
              }
            >
              <span className="first-letter:uppercase">{plain(allergen)}</span>
            </Toggle>
          ))}
        </div>
      </fieldset>
    </>
  );
}

export function PlaceFields({ form, onChange }: Props) {
  const { data: meta } = useMeta();
  const areas = meta?.cities[form.city] ?? [];
  return (
    <>
      <h2 className={HEADING}>Where should it go?</h2>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="City">
          <select
            required
            value={form.city}
            // The old address is in the old city.
            onChange={(event) => onChange({ city: event.target.value, area: "", address: "" })}
            className={SELECT}
          >
            <option value="" disabled>
              Choose
            </option>
            {Object.keys(meta?.cities ?? {}).map((city) => (
              <option key={city}>{city}</option>
            ))}
          </select>
        </Field>
        <Field label="Area">
          <select
            value={form.area}
            onChange={(event) => onChange({ area: event.target.value })}
            className={SELECT}
          >
            <option value="">City centre</option>
            {areas.map((area) => (
              <option key={area}>{area}</option>
            ))}
          </select>
        </Field>
      </div>
      <Field label="Address" hint="Delivery times are worked out from the area.">
        <input
          required
          maxLength={300}
          autoComplete="street-address"
          placeholder="House, street, landmark"
          value={form.address}
          onChange={(event) => onChange({ address: event.target.value })}
          className={INPUT}
        />
      </Field>
      <Field
        label="Usual budget for an order (optional)"
        hint="You hear about it when an order costs more."
      >
        <span className="relative block">
          <span className="absolute top-1/2 left-4 -translate-y-1/2 text-muted" aria-hidden>
            ₹
          </span>
          <input
            type="number"
            inputMode="numeric"
            min={1}
            max={100000}
            step={1}
            placeholder="400"
            value={form.budget}
            onChange={(event) => onChange({ budget: event.target.value })}
            className={`${INPUT} pl-8`}
          />
        </span>
      </Field>
    </>
  );
}
