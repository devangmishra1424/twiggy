/** The dishes set aside to compare. They stay while the person looks around. */

import { store } from "../store";
import { say } from "../ui/notice";

export const MOST_COMPARED = 3;

export const compared = store<readonly string[]>([]);

export function toggleCompared(id: string) {
  const now = compared.get();
  if (now.includes(id)) compared.set(now.filter((one) => one !== id));
  else if (now.length < MOST_COMPARED) compared.set([...now, id]);
  else say(`You can compare ${MOST_COMPARED} dishes at a time.`);
}
