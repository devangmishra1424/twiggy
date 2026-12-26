/** Where the words in the one bar go. A search names food; a request says what someone wants, asks
 * something, or answers Genie, in English, Hinglish or Hindi. */

const REQUEST = [
  "^(add|order|get|bring|send|give|remove|delete|cancel|change|make|swap|show|tell|find me|track|plan|repeat|reorder|surprise)\\b",
  "^(what|where|when|how|why|which|who|can|could|would|will|do|does|is|are|any|something else)\\b",
  "^(i|i'm|im|i'd|id|i'll|we|we're|my|our|me|mujhe|hume|hamein|mera|meri|koi|kuch)\\b",
  // Hinglish asks with these, wherever they stand: "paneer bhejo", "kuch meetha dikhao".
  "\\b(bhej|bhejo|bhejna|mangao|mangwao|mangwana|manga do|mangwa do|lao|le aao|dikhao|dikha do|batao|bata do|khilao|de do|dedo)\\b",
  // Hindi in its own script, where \b finds no word ends.
  "(भेज|मंगा|मंगवा|लाओ|लाइए|दिखाओ|दिखाइए|बताओ|बताइए|चाहिए|चाहिये|खिलाओ|दे दो|कर दो|करो|कुछ|मुझे|हमें)",
  "^(yes|yeah|yep|no|nope|ok|okay|sure|not|haan|han|nahi|nahin|thanks|thank|please|hi|hello|hey|namaste|help)\\b",
  "^(option|number|the (first|second|third|fourth|fifth|last)|first|second|third|last)\\b",
  "^(\\d+|one|two|three|four|five|six|seven|eight|nine|ten)(\\s|x\\b|$)",
  "\\b(please|cart|for me|for us|chahiye|kar do|karo)\\b",
  "\\b(dinner|lunch|meal|food|snacks?) for (two|three|four|five|six|\\d+)\\b",
  "\\?\\s*$",
];

const request = new RegExp(REQUEST.join("|"), "i");

export const asksGenie = (words: string) => request.test(words.trim());
