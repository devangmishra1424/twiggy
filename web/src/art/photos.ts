/** One photo for each kind of dish. They are openly licensed photos, not of these restaurants'
 * food, and each was checked against its dish: none shows meat for a vegetarian dish, or an
 * allergen that the dish does not list. Their makers are named in credits.json. */

const files = import.meta.glob<string>("../assets/photos/*.webp", {
  eager: true,
  import: "default",
  query: "?url",
});

const photos = new Map(
  Object.entries(files).map(([path, url]) => [path.slice(path.lastIndexOf("/") + 1, -5), url]),
);

const slug = (name: string) =>
  name
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");

/** "Rasmalai (Large)" shows a rasmalai. "Veg Thali" shows the only thali there is. */
export function photoOf(dish: string): string | undefined {
  const kind = slug(dish.replace(/ \((regular|large|combo|special)\)$/i, ""));
  return photos.get(kind) ?? [...photos].find(([name]) => name.startsWith(`${kind}-`))?.[1];
}
