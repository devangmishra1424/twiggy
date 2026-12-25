import credits from "../art/credits.json";
import { photoOf } from "../art/photos";
import { DoorPage } from "./DoorPage";

const LICENCE = "https://creativecommons.org/licenses/by/2.0/";
const link = "font-semibold text-leaf-700 underline underline-offset-2";

/** Who took each photo. The licence asks for their names, and for what was changed. */
export function PhotoCredits() {
  return (
    <DoorPage name="Photo credits" title="Photo credits" isWide>
      <p className="mb-6 text-muted">
        The dish photos come from Flickr, where their makers share them under the{" "}
        <a href={LICENCE} target="_blank" rel="noreferrer" className={link}>
          Creative Commons Attribution 2.0 licence
        </a>
        . Each was cropped and made smaller. They are photos of the dish, not of these restaurants'
        food.
      </p>
      <ul className="grid gap-4 sm:grid-cols-2">
        {credits.map((photo) => (
          <li key={photo.file} className="flex items-center gap-3">
            <img
              src={photoOf(photo.dish)}
              alt=""
              loading="lazy"
              className="h-14 w-18 shrink-0 rounded-lg object-cover"
            />
            <p className="min-w-0 text-sm leading-snug wrap-anywhere">
              <strong className="block">{photo.dish}</strong>
              <a href={photo.source} target="_blank" rel="noreferrer" className={link}>
                {photo.title}
              </a>{" "}
              by {photo.by}
            </p>
          </li>
        ))}
      </ul>
    </DoorPage>
  );
}
