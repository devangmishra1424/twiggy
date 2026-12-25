import { DishArt } from "./DishArt";
import { photoOf } from "./photos";

/** A dish's photo, filling the box that the class names give it: a thumbnail, the top of a card.
 * Without one, its drawing stands in the middle. */
export function Photo({ name, className = "" }: { name: string; className?: string }) {
  const photo = photoOf(name);
  return (
    <div className={`overflow-hidden bg-leaf-100 ${className}`}>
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
