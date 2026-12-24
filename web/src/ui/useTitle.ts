import { useEffect } from "react";

/** The name of a page in the browser's tab and in its history. */
export function useTitle(name: string) {
  useEffect(() => {
    document.title = name ? `${name} | Twiggy` : "Twiggy";
  }, [name]);
}
