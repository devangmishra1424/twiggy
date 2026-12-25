import { store } from "../store";

/** Whether the bar on the explore page is on the screen. Past it, the header has the bar. */
export const skyBar = store<boolean | null>(null);

let isInView = true;

/** The bar moves to where it can be seen, but never while it is in use. */
function settle() {
  if (skyBar.get() !== null && !document.activeElement?.closest("[data-ask]")) skyBar.set(isInView);
}

export function seeTheSky(element: HTMLElement) {
  skyBar.set(isInView);
  const seen = new IntersectionObserver(
    ([at]) => {
      isInView = at!.isIntersecting;
      settle();
    },
    { rootMargin: "-64px 0px 0px" }, // what the header covers
  );
  seen.observe(element);
  return () => {
    seen.disconnect();
    isInView = true;
    skyBar.set(null);
  };
}

/** Once the focus has left the bar, it may move again. */
export const leftTheBar = () => setTimeout(settle);
