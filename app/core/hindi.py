"""Reads Hindi in its own script, by writing the words of an order in Latin letters.

"मुझे पनीर चाहिए, मूंगफली से एलर्जी है" becomes "mujhe paneer chahiye, peanut se allergy hai", which
wishes.py can read. So an allergy is noticed without any model. Words that are not in this list stay
as they are, and Genie asks a model to translate them (see app/genie/words.py).
"""

import re
import unicodedata

# Our word, and how Hindi writes it. Dots below letters are left out, as many people do.
_WORDS = """
haan हां हा | ji जी | theek ठीक | bilkul बिलकुल बिल्कुल | nahi नहीं नही | mat मत | bina बिना
ruko रुको रुकिए | cancel कैंसल कैंसिल रद्द | please प्लीज कृपया | hatao हटाओ | hata हटा
mujhe मुझे मुझको | hume हमें | mera मेरा | meri मेरी | mere मेरे | main मैं | hum हम
it यह ये इसे इसको
ko को | ka का | ki की | ke के | se से | mein में | tak तक | liye लिए लिये | andar अंदर | neeche नीचे
wala वाला | wali वाली | wale वाले | aur और | ya या | bhi भी | sirf सिर्फ केवल | kuch कुछ | koi कोई
sab सब | hai है | hain हैं | hoon हूं | ho हो | do दो | de दे | dena देना | dijiye दीजिए दीजिये दीजियेगा
kar कर | karo करो | bhejo भेजो | bhej भेज | mangwao मंगवाओ मंगाओ | mangwa मंगवा मंगा
dikhao दिखाओ दिखाइए | batao बताओ बताइए | chahiye चाहिए चाहिये | khana खाना | khane खाने
khata खाता खाती खाते | bhook भूख | lagi लगी | rahi रही | order ऑर्डर आर्डर | cart कार्ट
kahan कहां | kab कब | kitna कितना | today आज | now अभी | accha अच्छा अच्छी | bahut बहुत
zyada ज्यादा | kam कम | ek एक | teen तीन | char चार | paanch पांच | six छह छः | seven सात | eight आठ
nine नौ | ten दस | sau सौ | plate प्लेट | rupaye रुपये रुपए | minute मिनट | aadhe आधे आधा
ghante घंटे घंटा

vegetarian शाकाहारी | veg वेज | nonveg नॉनवेज मांसाहारी | jain जैन | meat मांस मीट
allergy एलर्जी अलर्जी | allergic एलर्जिक | peanut मूंगफली शेंगदाणे शेंगदाणा | nuts नट्स मेवा मेवे
kaju काजू | badam बादाम | pista पिस्ता | akhrot अखरोट | dairy डेयरी | doodh दूध | dahi दही | ghee घी
makhan मक्खन | cheese चीज | cream क्रीम | malai मलाई | wheat गेहूं गेहू | maida मैदा | atta आटा
gluten ग्लूटेन ग्लूटन | soya सोया | tofu टोफू | egg अंडा अंडे अंडों अण्डा अण्डे एग | fish मछली फिश
prawn झींगा झींगे प्रॉन | crab केकडा केकडे क्रैब | onion प्याज | garlic लहसुन | aloo आलू

paneer पनीर | butter बटर | masala मसाला | chicken चिकन मुर्गा | mutton मटन | curry करी | tikka टिक्का
biryani बिरयानी बिर्यानी | rice चावल राइस | jeera जीरा | lemon नींबू लेमन | dal दाल | makhani मखनी
chole छोले | bhature भटूरे भटूरा | paratha पराठा पराठे परांठा | khichdi खिचडी | thali थाली
kadai कडाही कडाई
dosa डोसा डोसे दोसा | idli इडली | sambar सांभर सांबर | vada वडा वडे | upma उपमा | mysore मैसूर
pav पाव | bhaji भाजी | pani पानी | puri पूरी पुरी | bhel भेल | dabeli दाबेली | chaat चाट | kathi काठी
roll रोल | noodles नूडल्स नूडल | manchurian मंचूरियन | fried फ्राइड | chilli चिली | schezwan शेजवान
salad सलाद | gulab गुलाब | jamun जामुन | rasmalai रसमलाई | brownie ब्राउनी | chocolate चॉकलेट
chikki चिक्की | hyderabadi हैदराबादी | chinese चाइनीज | south साउथ | north नॉर्थ | indian इंडियन
meetha मीठा मीठी मिठाई | teekha तीखा तीखी मसालेदार | mirch मिर्च मिर्ची | sasta सस्ता सस्ती
halka हल्का हल्की
baarish बारिश बरसात | garmi गर्मी गरमी | thand ठंड ठंडी | thanda ठंडा ठंडे | sardi सर्दी
garam गरम गर्म गरमागरम | mausam मौसम | karara करारा करारी | crispy क्रिस्पी

mumbai मुंबई | delhi दिल्ली | pune पुणे | chennai चेन्नई | hyderabad हैदराबाद | bengaluru बेंगलुरु बैंगलोर
"""
_LATIN = {
    hindi: ours
    for ours, *spellings in (entry.split() for entry in re.split(r"[|\n]", _WORDS) if entry.strip())
    for hindi in spellings
}
_SIGNS = str.maketrans("०१२३४५६७८९।", "0123456789.")


def in_latin(text: str) -> str:
    return re.sub(r"[\u0900-\u0963\u0970-\u097f]+", _word, text.translate(_SIGNS))


def _word(found: re.Match) -> str:
    plain = unicodedata.normalize("NFD", found[0]).replace("\u093c", "").replace("ँ", "ं")
    return _LATIN.get(plain, found[0])


# English has none of these, so two of them make a sentence in Latin letters Hindi.
_ONLY_HINDI = frozenset(
    """
    aap aapka aapke aapki aapko aur bhai bhi chahe chahein chahiye chahte hai hain hoga hoon kar
    karein karo karu karun ke ki ko koi kuch kya lekin liye mera meri mujhe nahi nahin sakta sakte
    sakti toh wala wali woh yaar yeh
    """.split()
)


def hindi_words(text: str) -> int:
    """How many words of a text are Hindi, in either script."""
    words = re.findall(r"[\u0900-\u097f]+|[a-z]+", text.lower())
    return sum(word in _ONLY_HINDI or not word.isascii() for word in words)


def unread(text: str) -> list[str]:
    """The words that have letters of another script."""
    words = re.findall(r"[^\s.,;:!?'\"()|-]+", text)
    return [word for word in words if re.search(r"[^\W\d_a-zA-Z\u00aa-\u024f]", word)]
