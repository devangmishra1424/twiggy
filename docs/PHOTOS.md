# Pictures

The dataset has no pictures, so these are ours to choose and to answer for.

## Dish photos

- One photo for each of the 46 kinds of dish, in `web/src/assets/photos`. A large, a combo and a
  regular masala dosa share one.
- 43 come from Flickr through Google's Open Images list, under the
  [Creative Commons Attribution 2.0 licence](https://creativecommons.org/licenses/by/2.0/). Chilli
  paneer, vada pav and paneer biryani come from Wikimedia Commons, under the
  [Creative Commons Attribution-ShareAlike 4.0 licence](https://creativecommons.org/licenses/by-sa/4.0/):
  the cropped copies here may be shared on under that same licence.
- Each was cropped to 4:3, made 720 by 540, and saved as WebP.
- Who took each one is in `web/src/art/credits.json`, and the app shows it at `/photos`, linked from
  the start page and the food page.
- Each was looked at against its dish before it went in: nothing that looks like meat or egg in a
  photo of a vegetarian dish, and no visible ingredient that stands for an allergen the dish does not
  list. Titles were read as well, because a few photos with a fitting look showed something else.
- They show the kind of dish, not the food of these restaurants. The window of a dish says "Photo for
  illustration".
- A dish without a photo, which a new kind of dish would be, shows a drawing from `web/src/art`.

## The lamp, the scooter and the sky

Rendered in 3D for this app with Blender's Python module: `web/renders/lamp.py`,
`web/renders/scooter.py` and `web/renders/sky.py` (sun, moon and two clouds) make them again from
nothing.
