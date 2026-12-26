/** Where the words in the one bar go. A search names food; a request says what someone wants, asks
 * something, or answers Genie, in English or in Hinglish. */

const REQUEST = [
  "^(add|order|get|bring|send|give|remove|delete|cancel|change|make|swap|show|tell|find me|track|plan|repeat|reorder|surprise)\\b",
  "^(what|where|when|how|why|which|who|can|could|would|will|do|does|is|are|any|something else)\\b",
  "^(i|i'm|im|i'd|id|i'll|we|we're|my|our|me|mujhe|hume)\\b",
  "^(yes|yeah|yep|no|nope|ok|okay|sure|not|haan|han|nahi|nahin|thanks|thank|please|hi|hello|hey|namaste|help)\\b",
  "^(option|number|the (first|second|third|fourth|fifth|last)|first|second|third|last)\\b",
  "^(\\d+|one|two|three|four|five|six|seven|eight|nine|ten)(\\s|x\\b|$)",
  "\\b(please|cart|for me|for us|chahiye|kar do|karo)\\b",
  "\\b(dinner|lunch|meal|food|snacks?) for (two|three|four|five|six|\\d+)\\b",
  "\\?\\s*$",
];

const request = new RegExp(REQUEST.join("|"), "i");

export const asksGenie = (words: string) => request.test(words.trim());
