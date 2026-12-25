# Pictures

The dataset has no pictures, so these are ours to choose and to answer for.

## Dish photos

- One photo for each kind of dish, 43 of the 46 kinds, in `web/src/assets/photos`. A large, a combo
  and a regular masala dosa share one. Chilli paneer, vada pav and paneer biryani have none yet:
  the source holds no openly licensed photo that truly shows them, and a photo of something else
  would mislead.
- They come from Flickr through Google's Open Images list, and their makers share them under the
  [Creative Commons Attribution 2.0 licence](https://creativecommons.org/licenses/by/2.0/). Each was
  cropped to 4:3, made 720 by 540, and saved as WebP.
- Who took each one is in `web/src/art/credits.json`, and the app shows it at `/photos`, linked from
  the start page and the food page.
- Each was looked at against its dish before it went in: nothing that looks like meat or egg in a
  photo of a vegetarian dish, and no visible ingredient that stands for an allergen the dish does not
  list. Titles were read as well, because a few photos with a fitting look showed something else.
- They show the kind of dish, not the food of these restaurants. The window of a dish says "Photo for
  illustration".
- A dish without a photo shows a drawing from `web/src/art`.

## The lamp and the scooter

Rendered in 3D for this app with Blender's Python module: `web/renders/lamp.py` and
`web/renders/scooter.py` make them again from nothing.
