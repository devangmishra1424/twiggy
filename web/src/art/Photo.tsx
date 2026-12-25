import { DishArt } from "./DishArt";
import { photoOf } from "./photos";

interface Props {
  name: string;
  className?: string;
  /** In the window of a dish, where the photo of its card grows to. */
  morph?: "window";
}

/** A dish's photo, filling the box that the class names give it: a thumbnail, the top of a card.
 * Without one, its drawing stands in the middle. */
export function Photo({ name, className = "", morph }: Props) {
  const photo = photoOf(name);
  return (
    <div data-photo data-morph={morph} className={`overflow-hidden bg-tint ${className}`}>
      {photo ? (
        <img
          src={photo}
          alt=""
          loading="lazy"
          decoding="async"
          className="size-full object-cover"
        />
      ) : (
        <DishArt name={name} className="mx-auto h-full" />
      )}
    </div>
  );
}
