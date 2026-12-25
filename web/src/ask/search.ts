import { useLocation, useNavigate } from "react-router";

import { useAddress, withFilters, withoutFilters, withWord } from "../dishes/filters";
import { store } from "../store";

/** What stands in the bar. The sky's bar and the header's take turns at it. */
export const typedToFind = store("");

let searched = ""; // the words that the bar was last given

function give(words: string) {
  searched = words;
  typedToFind.set(words);
}

/** After going back or following a link, the bar shows the words of the address. A search that was
 * started here has given them already, so what has been typed since is left alone. */
export function followAddress(words: string) {
  if (words !== searched) give(words);
}

/** Shows what words or a cuisine find, on the explore page, from wherever they come. */
export function useSearch() {
  const [, changeAddress] = useAddress();
  const { pathname } = useLocation();
  const goTo = useNavigate();
  function show(change: (now: URLSearchParams) => URLSearchParams) {
    if (pathname === "/") changeAddress(change);
    else void goTo({ pathname: "/", search: `?${change(new URLSearchParams())}` });
  }
  return {
    search: (words: string) => {
      give(words);
      show((now) => withWord(now, "q", words));
    },
    cuisine: (name: string) => {
      give("");
      show((now) => withFilters(withoutFilters(withWord(now, "q", "")), { cuisines: [name] }));
    },
  };
}
