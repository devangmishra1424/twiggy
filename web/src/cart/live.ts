/** The cart as it is at this moment, whoever changes it: a friend, Genie, or an MCP client. */

import { useEffect } from "react";

import { follow } from "../api/live";
import { queries, showCart, showTogether } from "../api/queries";
import type { CartNow, Together } from "../api/types";
import { areAllDone, whatIsNew } from "../together/news";
import { mention } from "../ui/notice";

export function useLiveCart() {
  useEffect(() => follow<CartNow>("/api/cart/live", { take }), []);
}

function take({ cart, together }: CartNow) {
  const before = queries.getQueryData<Together | null>(["together"]);
  showCart(cart);
  showTogether(together);
  if (!before || !together) return;
  const news = [whatIsNew(before.people, together.people)];
  if (areAllDone(together.people) && !areAllDone(before.people))
    news.push("Everyone is done. You can order now.");
  mention(news.join(" ").trim());
}
