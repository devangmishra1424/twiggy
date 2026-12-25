/** Small movements that answer what people do. None of them for those who asked for less motion. */

export const isCalm = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

/** While a dish grows into its window, or back, the page behind it holds still. */
export function holdPage() {
  const root = document.documentElement;
  root.dataset.morphing = "";
  setTimeout(() => delete root.dataset.morphing, 700);
}

/** The dish's photo leaps from where it was added into the cart. */
export function flyToCart(from: Element) {
  if (isCalm() || from.closest("dialog, [data-cart]")) return;
  const cart = [...document.querySelectorAll("[data-cart]")].find(
    (el) => el.getClientRects().length,
  );
  if (!cart) return;
  const photo = from.closest("[data-dish]")?.querySelector("img");
  const start = (photo ?? from).getBoundingClientRect();
  const end = cart.getBoundingClientRect();
  const size = photo ? 64 : 24;
  const flyer = photo ? (photo.cloneNode() as HTMLImageElement) : document.createElement("span");
  flyer.removeAttribute("loading");
  flyer.setAttribute("aria-hidden", "true");
  flyer.className = `flyer ${photo ? "object-cover" : "bg-turmeric-400"}`;
  Object.assign(flyer.style, {
    left: `${start.left + start.width / 2 - size / 2}px`,
    top: `${start.top + start.height / 2 - size / 2}px`,
    width: `${size}px`,
    height: `${size}px`,
  });
  document.body.append(flyer);
  const x = end.left + end.width / 2 - (start.left + start.width / 2);
  const y = end.top + Math.min(end.height / 2, 32) - (start.top + start.height / 2);
  flyer
    .animate(
      [
        { transform: "translate(0, 0) scale(1.2)", offset: 0 },
        { transform: `translate(${x * 0.45}px, ${y * 0.5 - 120}px) scale(1)`, offset: 0.45 },
        { transform: `translate(${x}px, ${y}px) scale(0.3)`, offset: 1 },
      ],
      { duration: 700, easing: "cubic-bezier(0.45, 0, 0.4, 1)" },
    )
    .finished.then(() => bump(cart))
    .finally(() => flyer.remove());
}

/** A little hop, for the cart that has just received something. */
export function bump(element: Element) {
  if (isCalm()) return;
  element.animate(
    [
      { scale: "1" },
      { scale: "1.08", offset: 0.35 },
      { scale: "0.97", offset: 0.7 },
      { scale: "1" },
    ],
    { duration: 420, easing: "ease-out" },
  );
}

const celebrated = new Set<string>();

/** Marigold petals fall once over a new order, as they do at a happy moment in India. */
export function shower(orderId: string) {
  if (isCalm() || celebrated.has(orderId)) return;
  celebrated.add(orderId);
  const rain = document.createElement("div");
  rain.setAttribute("aria-hidden", "true");
  rain.dataset.petals = "";
  rain.className = "pointer-events-none fixed inset-0 z-50 overflow-hidden";
  for (let i = 0; i < 44; i++) {
    const petal = document.createElement("i");
    petal.className = `petal ${["bg-turmeric-400", "bg-turmeric-500", "bg-[#ff8a1f]"][i % 3]}`;
    Object.assign(petal.style, {
      left: `${Math.random() * 100}%`,
      animationDuration: `${2.4 + Math.random() * 1.6}s`,
      animationDelay: `${Math.random() * 0.7}s`,
      scale: `${0.6 + Math.random() * 0.7}`,
    });
    petal.style.setProperty("--drift", `${(Math.random() - 0.5) * 12}rem`);
    petal.style.setProperty("--turn", `${(Math.random() - 0.5) * 900}deg`);
    rain.append(petal);
  }
  document.body.append(rain);
  setTimeout(() => rain.remove(), 4800);
}
