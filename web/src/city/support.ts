/** Whether the city can be drawn here. Kept apart from the drawing, so that pages can ask without
 * loading the 3D library. */

import { kept } from "../store";

/** "off" leaves the city out. The browser tests of other things set it, to stay quick. */
export const cityChoice = kept<"" | "off">("twiggy-city", "");

let can: boolean | undefined;

function canDraw() {
  if (can === undefined) {
    const gl = document.createElement("canvas").getContext("webgl2");
    can = Boolean(gl);
    gl?.getExtension("WEBGL_lose_context")?.loseContext(); // there are only so many
  }
  return can;
}

export const useHasCity = () => cityChoice.use() !== "off" && canDraw();
