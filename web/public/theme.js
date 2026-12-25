/* Before the app has loaded, the page takes the colours that it had last time, so that a dark page
 * doesn't flash white. A file of its own, because the site runs no script written into a page. */
try {
  const [theme, phase, looks] = (localStorage.getItem("twiggy-look") || "light day clear").split(
    " ",
  );
  Object.assign(document.documentElement.dataset, { theme, phase, looks });
} catch {
  // A browser that keeps nothing starts light.
}
