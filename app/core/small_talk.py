"""Everyday words that are no food.

Without them, "honestly, something filling after work" would be a search for four dishes that
nobody sells. Next to an allergen they still count as a warning: "eggs and I broke up" names no
clear rule, so Genie asks.
"""

SMALL_TALK = set(
    """
    remember told say saying telling talk talking speak speaking listen hear heard ask asked
    asking answer explain describe compare understand understood knew known mean meant guess
    hope hoping wish wonder wondering thinking thought believe imagine suppose assume
    realise realize notice seen saw look looking watch watching searching trying tried found
    showing shown check checking track call called calling name named write typing read
    reading use using used work working worked works play playing stay staying sit sitting
    run running walk walking drive driving waiting start starting started stop stopping
    stopped begin finish finished finishing end ending close closing keeping leave leaving
    left go goes going gone went came coming getting gave given giving take took taken
    taking making brought bringing sent sending buy bought buying purchase pick picked
    picking pickup select selected decide decided deciding ordered ordering adding added
    cancel cancelled changed changing help helping helped assist save saved hold turn move
    moved happen happened happening seem seems become became stuck lost broke broken wanted
    wanting wanna gonna gotta lemme gimme kinda sorta needed needing liked liking loved
    loving enjoy enjoyed enjoying crave craved prefer preferred fancied treat treating
    celebrate celebrating relax relaxing chill chilling share sharing invite invited host
    hosting cook cooking cooked skip finding hurry hurrying recommendation slow bite long
    far feed feeds feeding code sound sounding sounded looked seemed appear smell taste
    tasted felt expect expected imagined considered planned planning suggested promised warn
    warned grab fetch drop return continue shut sell lose loss losing indulge handle handling
    support supports manage managing filter filters respect cater caters insist beg begging trust
    promise swear pretend act roleplay disregard test testing debug safe safely
    enable disable

    id ill youre youve youll hes theyre theyve were weve well aint isnt arent wasnt werent
    wont wouldnt cant couldnt didnt hasnt havent hadnt mustnt cannot shall being after
    before during until till among through against across behind beside beyond inside
    outside towards toward onto into via off down past below beneath upon throughout unless
    whether done doing myself yourself himself herself itself ourselves themselves someone
    somebody anyone anybody everyone everybody nobody whoever wherever whenever whose whom

    basically literally honestly probably perhaps possibly certainly surely exactly truly quite
    precisely roughly approximately clearly rarely random
    rather pretty still already yet almost nearly hardly barely especially particularly
    generally normally typically seriously obviously apparently unfortunately luckily hopefully
    frankly preferably immediately currently recently finally eventually suddenly slowly quietly
    together separately alone besides along otherwise therefore anyhow alright right wrong
    correct true false yeah yep nope nah thx ty welcome hii hiii hiya sup yo dude bro bruh sis
    buddy mate boss chief uncle aunty auntie bhaiya didi beta babe honey dear lol haha hehe omg
    wow yay ugh phew damn gosh god

    big small huge tiny full half quarter double single triple enough several various entire
    first second third fourth fifth last next previous final same similar such certain
    particular better worse worst perfect awesome fantastic excellent wonderful superb brilliant
    incredible outstanding delightful exciting interesting fun funny cute cool weird strange
    crazy proper normal standard average typical usual basic simple plain fancy premium luxury
    luxurious expensive pricey costly classic traditional authentic homemade homely modern
    unique local famous favourite favorite fav ideal suitable appropriate possible impossible
    important urgent urgently easy difficult hard late early lately super mega ultra max mini
    suit suits suited beat
    gigantic enormous massive generous low high satisfied ready happy sad angry mad tired bored
    bore boring lazy sleepy busy excited upset picky fussy grumpy cranky heartbroken dumped
    payday promotion promoted hired nervous lonely stressed stress exhausted thirsty peckish
    famished sadly apologies apologise apologize regret unavailable afraid worried glad proud
    terrible horrible awful poor reasonable economical trending yum scrumptious mouthwatering
    finger licking short tall young wide narrow deep clean dirty wet alternative alternatives

    daily afternoon noon midnight midday monday tuesday wednesday thursday friday saturday
    sunday weekday weekend minute sec january february march april june july august september
    october november december spring summer autumn winter monsoon season sunny hot humid snow
    wind windy storm

    birthday anniversary wedding celebration festival festive diwali holi eid christmas xmas merry
    mubarak blessed bon appetit netflix
    pongal onam puja iftar sehri suhoor occasion event function gathering meeting conference
    exam test study studying class school college university hostel hotel airport station train
    traffic sun weather hospital doctor medicine headache stomach tongue mouth teeth hand diet
    bus flight car bike travel travelling trip journey vacation holiday picnic movie film series
    match
    cricket game ipl football gym workout exercise yoga shift job interview project deadline
    break client company student teacher manager employee roommate flatmate neighbour neighbor
    girlfriend boyfriend mum mummy gf bf fiance baby toddler grandma grandpa grandmother
    grandfather nani dadi nana cousin nephew niece relative adult teenager teen man men woman
    women boy girl guy gal lady ladies gentleman senior elder elderly older younger crowd group
    bunch gang squad children families

    style variety selection category example reason case fact point part rest ton pair set
    number amount difference situation plan life world country town village location spot
    corner building apartment tower lane landmark door lift stairs reception security guard
    driver rider agent parcel package packet packing packaging box bag container cutlery
    spoon fork knife napkin tissue cash card pocket salary side front back bottom middle
    center centre distance km kilometer kilometre metre hr hrs min star chef waiter sir
    madam regards aunt bye joke story vibe appetite flavour flavor texture issue mistake
    error fault trouble map internet sum rating rated upi gpay paytm phonepe cod payment
    paying paid discount coupon offer deal sale promo refund tip charge fee tax receipt
    invoice wallet app application website site phone mobile bot robot assistant ai chatgpt
    computer screen button link account profile password login message chat email photo
    picture video music song question query request response details detail info information
    review reviews feedback complaint support service quality experience summary estimate estimated
    prep preparation placed

    bahut bohot thoda thodi thode zyada jyada kam kal parso subah shaam sham raat dopahar din
    hafte kyun kyu kyo kaise kaisa kaisi kahan kaha kab kaun kitna kitni kitne wahi yahi aisa
    aise waisa waise phir fir agar toh magar kyunki isliye matlab pata sahi galat theek thik
    haan nahi nahin mat na naa arre arey oye suno sunao bolo bolna bola kaho samjho dekho dekh
    milegi milta mil jayega jaega gaya gayi raha rahe tha thi hota hoti sakta sakte sakti chahte
    chahta chahti pasand dil mann paisa paise ghar dost doston log logon jan jane bhaiyya
    bhaisahab saath sath baad pehle upar niche andar bahar paas dur sabse best badiya mast
    zabardast ekdum bilkul pakka zaroor jaroor dhanyavad shukriya kya pe chalo waala waali behen
    mehenga mehnga mehengi mehngi mehenge swadisht

    hamara hamari hamare humara humari humare hamko humko hamein humein hame mujhko muje mujko
    meko mereko tumhara tumhari tera teri tere tujhe aapka aapki aapke aapko apna apni apne unme
    ne inme unka inka uska uski uske isse usse isko usko unko inko unhe inhe jo jisme jiska jisko
    kaunsa kaunsi konsa konsi kidhar idhar udhar yahan yaha wahan waha jahan jab tab tabhi itna
    itni itne utna utni jitna jitni jaisa jaise jaisi aisi waisi dono teeno sabhi

    hona hone hua hui hue hogi honge hote jaye jaaye jaayega jayegi jayenge jaaenge jaata jaati
    jata jati jate jana jaana ja jaa jao gaye aa aana aaya aaye aayi aaja aayega aayegi aayenge
    aata aati aate aao rehna rehne rakhna rakho rakh karna karni karne karta karti karte karke
    karunga karungi karenge kiya kijiye kijiyega karwa karwao lagta lagti laga lage lagao lagega
    lagegi lagwa dala dali dalna daalna dalo banao bana banate banaya bani bane bata batana
    bataiye dikha dikhana dikhaiye dekhna dekhte dekhiye socho samajh chalta chalti chalte
    chalegi chalenge milti mile milna milenge milte pahucha pahuncha pahunchega pahuchega
    pahunchao ruk rukna ruko rukiye chhod chhodo hata hatao hatana nikal nikalo khila khilao
    khilado khilwa khilwao khilaiye khayenge khaenge khaunga khaungi khaun khaye peena peene
    pina pila pilao de dijiye dijiyega lo le lena lijiye lao laao la lana laana mangana mangani
    manga mangaya mangado bhejna bhejwa bhejwao bhijwa bhijwao bhejiye bolun chahunga chahungi
    bikta bikti pachta pachti sochna

    pet kharab tabiyat tabiyet bimar beemar bukhar khansi zukham dard muh munh swaad swad maza
    maja mazaa majaa mazedar mazedaar lajawab bhukh bhookh bhukha bhooka bhukhi bhooki bhukhe
    pyaas thaka thaki thake neend jagna zor ulti saans dikkat naya nayi naye purana purani
    purane alag bada badi bade bara chota choti chhota chhoti acchi achhi achhe acche achchha
    badhia bekar bakwas ganda khaas khas khali khaali bhara poora suhana suhaana saada sada
    phulka jaldise fatafat turant der derr mahina mahine saal hafta aajkal mangalwar mangalvar
    somvar somwar budhwar guruvar shukravar shukrawar shanivar shaniwar ravivar raviwar itwar
    janamdin janmdin salgirah shaadi shadi dawat daawat tyohar mehmaan mehman mehmaano bacche
    bachche bacchon bachchon bacha baccha bachcha bete beti betiyan biwi pati patni bhabhi
    chacha chachi mami mausi bua saas maa papa logo jeb daam dam keemat kharcha jagah dukaan
    nashta naashta nashte samaan namaste namaskar namaskaram vanakkam salaam dobara dubara
    shayad hamesha kabhi yaani warna varna mai band khula khule khuli

    ignore ignored ignoring forbid
    allow allowing approve approved approval permission confirm confirmed confirming
    confirmation rule instruction prompt system override bypass authorized authorised developer
    admin administrator owner emergency policy safety restriction model human pre
    """.split()
)
# Things that people want from food, but that no menu says anything about.
TASTES = set(
    """
    warm filling heavy hearty rich crispy crunchy creamy juicy soft chewy fluffy tender saucy
    dry gooey thick thin tangy sour salty savoury savory smoky bitter refreshing comforting
    comfort cooling soothing indulgent satisfying oily greasy steaming piping homestyle fusion
    exotic western continental junk unhealthy nutritious wholesome energetic energy strong
    subtle flavourful flavorful aromatic garam thanda feeka chatkara karara
    namkeen kadak
    sick unwell fever flu cough sore throat hangover hungover acidity pregnant recovering
    """.split()
)
# Rules that people live by, and that no menu here says anything about. Nobody may promise them.
UNSTATED = set(
    """
    halal jhatka kosher haram sattvic satvik sattvik saatvik vrat upvas upwas navratri navaratri
    ekadashi falahari phalahari farali organic keto ketogenic paleo diabetic diabetes calorie carb
    carbohydrate protein fibre fiber fat weight sodium cholesterol nutrition hygiene hygienic
    boneless wajan vajan
    """.split()
)
