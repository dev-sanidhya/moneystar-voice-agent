"""What Neha knows about the product. ONE place to correct a fact: edit it here and restart.

basis:  script = from MoneyStar's own script
        public = taken from Bajaj Finserv's public pages via web search, NOT confirmed by MoneyStar (pages differ in places)
        demo   = a sensible placeholder for the demo
Everything marked public or demo MUST be confirmed by MoneyStar before a real customer hears it.   python -m agent.knowledge  lists them.

Each topic: (what the customer is asking, basis, spoken Hinglish, on-screen Hinglish, English, keywords)
"""
import re

K: dict[str, tuple[str, str, str, str, str, str]] = {
 "what": ("what is this plan, explain it simply or again", "script",
   "आसान भाषा में {sir}, मान लीजिए आपके दो तीन loans चल रहे हैं और हर एक की अलग EMI जाती है। हम उन सबको मिलाकर एक loan बना देते हैं, नौ साल तक के लिए। तो EMI एक ही जगह जाती है, और हर महीने का बोझ कम हो सकता है।",
   "Aasaan bhasha mein {sir}, maan lijiye aapke do teen loans chal rahe hain aur har ek ki alag EMI jaati hai. Hum un sabko milakar ek loan bana dete hain, 9 saal tak ke liye. Toh EMI ek hi jagah jaati hai, aur har mahine ka bojh kam ho sakta hai.",
   "In simple words {sir}, say you have two or three loans, each with its own EMI. We combine them into one loan, for up to nine years. So you pay one EMI, and the monthly amount can come down.",
   r"(plan|offer|scheme|स्कीम|loan) (आखिर |aakhir )?(है )?(क्या|kya) (है|hai|चीज)|(क्या|kya|कौन सा|kaun sa) (plan|offer|scheme|स्कीम)|(समझ|samajh) (नहीं |nahi )(आया|aaya|आई)|(फिर से|phir se|ठीक से|theek se|आसान).{0,12}(समझा|samjha)|(समझा|samjha) ?(ओ|इए|इये|दो|दीजिए|o\b|iye|do\b)|explain|what (exactly )?is (this|the) (plan|offer)"),
 "includes": ("what is included, features, what do I get", "script",
   "{sir}, इसमें चार चीज़ें मिलती हैं। पुराने loans का balance transfer, ज़रूरत हो तो extra top-up, flexible EMI, और OD format में पहले तीन साल सिर्फ interest। और interest सिर्फ उतने पैसे पर, जितना आप use करें।",
   "{sir}, ismein chaar cheezein milti hain. Purane loans ka balance transfer, zaroorat ho toh extra top-up, flexible EMI, aur OD format mein pehle 3 saal sirf interest. Aur interest sirf utne paise par, jitna aap use karein.",
   "{sir}, you get four things. Balance transfer of your old loans, an extra top-up if you need it, a flexible EMI, and in the overdraft format only interest for the first three years. And you pay interest only on what you use.",
   r"(क्या क्या|kya kya) .{0,14}(मिल|mil|include|शामिल|shamil|cover)|(include|शामिल|shamil)|features?\b|फीचर"),
 "excludes": ("what is NOT included, the catch, hidden conditions, downsides", "demo",
   "सीधी बात बताती हूँ {sir}. Home loan और car loan इसमें transfer नहीं होते, और जो EMI पहले से overdue है वो भी नहीं। Processing fee अलग लगती है। और OD format में तीन साल बाद principal जुड़ता है, तो तब EMI बढ़ेगी।",
   "Seedhi baat batati hoon {sir}. Home loan aur car loan ismein transfer nahi hote, aur jo EMI pehle se overdue hai woh bhi nahi. Processing fee alag lagti hai. Aur OD format mein 3 saal baad principal judta hai, toh tab EMI badhegi.",
   "Let me be straight {sir}. Home loans and car loans cannot be moved into this, and neither can overdue EMIs. There is a separate processing fee. And in the overdraft format the principal gets added after three years, so the EMI goes up then.",
   r"\bcatch\b|कैच|hidden|हिडन|छुपा|chhup|chupa|(नुकसान|nuksan|nuksaan|downside|disadvantage|कमी क्या)|(क्या|kya) (नहीं|nahi) (मिल|शामिल|include|cover)|not included|terms and condition|शर्त|shart"),
 "elig": ("who is eligible, criteria, age limit", "public",
   "{sir}, मोटा मोटा तीन चीज़ें देखी जाती हैं। आप salaried हों और monthly salary पचहत्तर हज़ार से ऊपर हो, उम्र इक्कीस साल से ज़्यादा हो, और CIBIL score लगभग छह सौ पचास या उससे ऊपर हो। Final decision lender का होता है।",
   "{sir}, mota mota teen cheezein dekhi jaati hain. Aap salaried hon aur monthly salary ₹75,000 se upar ho, umar 21 saal se zyada ho, aur CIBIL score lagbhag 650 ya usse upar ho. Final decision lender ka hota hai.",
   "{sir}, mainly three things are checked. You should be salaried with a monthly salary above seventy five thousand, be over twenty one years old, and have a CIBIL score of about six hundred and fifty or more. The final decision is with the lender.",
   r"eligib|एलिजिब|criteria|(age|उम्र|umar|umr) .{0,10}(limit|कितनी|kitni|क्या|kya|चाहिए)|(किसको|kisko|कौन ले|kaun le).{0,10}(मिल|mil|सकता|sakta)"),
 "score": ("which CIBIL score is needed, low CIBIL, rejected before", "public",
   "{sir}, आम तौर पर छह सौ पचास से ऊपर का score ठीक माना जाता है, और score जितना अच्छा, rate उतना बेहतर। अगर score कम है या पहले कहीं reject हुआ है, तब भी form में बाकी banks के options check हो सकते हैं।",
   "{sir}, aam taur par 650 se upar ka score theek maana jaata hai, aur score jitna achha, rate utna behtar. Agar score kam hai ya pehle kahin reject hua hai, tab bhi form mein baaki banks ke options check ho sakte hain.",
   "{sir}, a score above six hundred and fifty is usually fine, and a better score gets a better rate. If your score is low or you were rejected before, you can still check options from other banks on the form.",
   r"(cibil|सिबिल|score|स्कोर) (score |है |hai |तो |only |is )?\d{3}|(cibil|सिबिल|score|स्कोर) .{0,16}(कितना|kitna|minimum|कम है|kam hai|खराब है|kharab hai|low|चाहिए|chahiye)|(reject|रिजेक्ट)|(low|bad|poor) (cibil|score)"),
 "limit": ("maximum loan amount or limit in this plan", "public",
   "{sir}, इस plan में limit पचपन लाख तक जा सकती है। आपको कितना मिलेगा, वो आपकी salary, चल रही EMI और CIBIL देखकर तय होता है।",
   "{sir}, is plan mein limit ₹55 lakh tak ja sakti hai. Aapko kitna milega, woh aapki salary, chal rahi EMI aur CIBIL dekhkar tay hota hai.",
   "{sir}, the limit in this plan can go up to fifty five lakh. How much you get depends on your salary, your current EMIs and your CIBIL.",
   r"(maximum|max|ज़्यादा से|ज्यादा से|zyada se|kahan tak|कहाँ तक|कितने तक|kitne tak).{0,25}(loan|limit|मिल|mil|amount|लाख|lakh)|(limit) .{0,8}(कितनी|kitni|क्या|kya)"),
 "topup": ("what is the top-up, how much extra cash", "demo",
   "{sir}, top-up मतलब पुराने loans चुकाने के बाद जो extra पैसा आपको हाथ में मिलता है। मान लीजिए आपकी limit दस लाख की बनी और पुराने loans सात लाख के हैं, तो तीन लाख तक आप top-up ले सकते हैं। लेना ज़रूरी नहीं है।",
   "{sir}, top-up matlab purane loans chukane ke baad jo extra paisa aapko haath mein milta hai. Maan lijiye aapki limit ₹10 lakh ki bani aur purane loans ₹7 lakh ke hain, toh ₹3 lakh tak aap top-up le sakte hain. Lena zaroori nahi hai.",
   "{sir}, top-up is the extra money you get after your old loans are paid off. Say your limit is ten lakh and your old loans are seven lakh, then you can take up to three lakh as top-up. It is optional.",
   r"top.?up|टॉप.?अप|(extra|एक्स्ट्रा) (पैसा|paisa|fund|cash)"),
 "prepay": ("prepayment, part payment, closing the loan early, foreclosure", "public",
   "{sir}, OD format में आप extra पैसा कभी भी जमा कर सकते हैं, उस पर part payment charge नहीं है। Personal Loan format में loan पहले बंद करने पर चार point सात दो percent तक charge लग सकता है। Exact terms final offer में लिखी होंगी।",
   "{sir}, OD format mein aap extra paisa kabhi bhi jama kar sakte hain, us par part payment charge nahi hai. Personal Loan format mein loan pehle band karne par 4.72% tak charge lag sakta hai. Exact terms final offer mein likhi hongi.",
   "{sir}, in the overdraft format you can deposit extra money any time, with no part payment charge. In the Personal Loan format, closing the loan early can cost up to four point seven two percent. The exact terms will be in the final offer.",
   r"pre.?pay|part.?pay|fore ?clos|प्रीपे|(पहले|pehle|जल्दी|jaldi|बीच में) .{0,12}(बंद|band|close|चुका|chuka)"),
 "bounce": ("what if I miss an EMI, late payment, bounce, penalty, EMI date", "public",
   "{sir}, EMI bounce हो तो लगभग पंद्रह सौ रुपये का charge लगता है, और CIBIL पर भी असर पड़ता है। इसलिए EMI date salary के बाद की रखना अच्छा रहता है। कभी दिक्कत लगे, तो पहले ही lender को बता दीजिए।",
   "{sir}, EMI bounce ho toh lagbhag ₹1,500 ka charge lagta hai, aur CIBIL par bhi asar padta hai. Isliye EMI date salary ke baad ki rakhna achha rehta hai. Kabhi dikkat lage, toh pehle hi lender ko bata dijiye.",
   "{sir}, if an EMI bounces there is a charge of about fifteen hundred rupees, and it affects your CIBIL too. So it is good to keep the EMI date just after your salary date. If you ever expect a problem, tell the lender early.",
   r"bounce|बाउंस|(emi|किस्त|kist) .{0,14}(miss|मिस|late|लेट|नहीं (दी|दे|भरी|भर)|nahi (di|bhari|bhar)|छूट)|penalty|पेनल्टी|पेनाल्टी|emi (date|की date|ki date)"),
 "after3": ("what happens after the 3 interest-only years", "script",
   "{sir}, पहले तीन साल सिर्फ interest जाता है, तो EMI हल्की रहती है। उसके बाद principal भी जुड़ता है, तो EMI बढ़ेगी। चाहें तो बीच में extra पैसा जमा करके, आगे का बोझ कम कर सकते हैं।",
   "{sir}, pehle 3 saal sirf interest jaata hai, toh EMI halki rehti hai. Uske baad principal bhi judta hai, toh EMI badhegi. Chahein toh beech mein extra paisa jama karke, aage ka bojh kam kar sakte hain.",
   "{sir}, for the first three years you pay only interest, so the EMI is light. After that the principal is added, so the EMI goes up. You can deposit extra money in between to reduce that.",
   r"(तीन|teen|3|three) (साल|saal|years?) .{0,10}(के बाद|ke baad|बाद|baad|after)|emi .{0,16}(बढ़|badh|increase|go up)|after (the )?(three|3) years|principal|प्रिंसिपल|मूलधन"),
 "fixed": ("is the rate fixed or floating, can it increase later", "demo",
   "{sir}, Personal Loan format में rate fixed रहता है, तो EMI बीच में नहीं बदलती। OD format की terms final offer में साफ़ लिखी होती हैं, accept करने से पहले एक बार ज़रूर देख लीजिएगा।",
   "{sir}, Personal Loan format mein rate fixed rehta hai, toh EMI beech mein nahi badalti. OD format ki terms final offer mein saaf likhi hoti hain, accept karne se pehle ek baar zaroor dekh leejiyega.",
   "{sir}, in the Personal Loan format the rate is fixed, so your EMI does not change. For the overdraft format, the terms are written clearly in the final offer, please check them before you accept.",
   r"floating|फ्लोटिंग|fixed (rate|है|hai|या|ya)|(rate|ब्याज|byaj|interest) .{0,14}(बढ़|badh|बदल|badal|change|increase)"),
 "unused": ("interest on unused money, withdraw and redeposit", "script",
   "{sir}, limit में से जितना पैसा आप निकालेंगे, interest सिर्फ उसी पर लगेगा। मान लीजिए limit पाँच लाख की है और आपने दो लाख use किए, तो interest सिर्फ दो लाख पर।",
   "{sir}, limit mein se jitna paisa aap nikaalenge, interest sirf usi par lagega. Maan lijiye limit ₹5 lakh ki hai aur aapne ₹2 lakh use kiye, toh interest sirf ₹2 lakh par.",
   "{sir}, you pay interest only on the money you take out. Say your limit is five lakh and you use two lakh, then you pay interest on two lakh only.",
   r"(use|यूज़|इस्तेमाल) (नहीं|nahi|न) .{0,20}(interest|ब्याज|charge|लगेगा)|unused|(निकाल|nikal|withdraw).{0,16}(कब|kab|कैसे|kaise|सकता|सकते|sakte|sakta)"),
 "btprocess": ("how the balance transfer works, steps, time, NOC", "demo",
   "{sir}, तीन steps हैं। पहले आप अपने पुराने loan का statement देते हैं। फिर नया lender वो loan सीधे चुका देता है। और फिर पुराना bank आपको closure letter, यानी NOC दे देता है। आम तौर पर पाँच से सात working days लगते हैं।",
   "{sir}, teen steps hain. Pehle aap apne purane loan ka statement dete hain. Phir naya lender woh loan seedhe chuka deta hai. Aur phir purana bank aapko closure letter, yani NOC de deta hai. Aam taur par 5 se 7 working days lagte hain.",
   "{sir}, there are three steps. First you share the statement of your old loan. Then the new lender pays it off directly. And then the old bank gives you a closure letter, the NOC. It usually takes five to seven working days.",
   r"(transfer|ट्रांसफर|\bbt\b) .{0,12}(कैसे|kaise|process|कितने दिन|kitne din|how)|(how|कैसे|kaise) .{0,20}(transfer|ट्रांसफर)|\bnoc\b|closure letter"),
 "btwhich": ("which loans can be moved: credit card, home, car, gold, other banks", "demo",
   "{sir}, दूसरे banks के personal loans और credit card का बकाया इसमें आ सकता है। Home loan, car loan और gold loan नहीं आते, क्योंकि वो किसी property या चीज़ पर होते हैं।",
   "{sir}, doosre banks ke personal loans aur credit card ka bakaya ismein aa sakta hai. Home loan, car loan aur gold loan nahi aate, kyunki woh kisi property ya cheez par hote hain.",
   "{sir}, personal loans from other banks and credit card dues can be moved. Home loans, car loans and gold loans cannot, because they are taken against a property or an asset.",
   r"(credit card|क्रेडिट कार्ड|home loan|car loan|gold loan|होम लोन|कार लोन|गोल्ड लोन|bike loan|education loan).{0,30}(भी|bhi|transfer|include|हो जाएगा|ho jayega|हो सकता|ho sakta|आएगा|आ सकता|can|too|also)|can .{0,20}(credit card|home loan|car loan|gold loan)|(कौन से|kaun se|which) (loan|bank)"),
 "nobajaj": ("I have no Bajaj loan, is one required", "script",
   "{sir}, Bajaj का loan पहले से होना ज़रूरी नहीं है। हो तो उसके साथ बाकी loans जुड़ जाते हैं, और न हो तो आप ये limit या Personal Loan fresh भी ले सकते हैं।",
   "{sir}, Bajaj ka loan pehle se hona zaroori nahi hai. Ho toh uske saath baaki loans jud jaate hain, aur na ho toh aap ye limit ya Personal Loan fresh bhi le sakte hain.",
   "{sir}, you don't need to have a Bajaj loan already. If you do, your other loans can be added to it. If not, you can take this limit or a Personal Loan fresh.",
   r"(bajaj|बजाज) .{0,14}(loan|लोन)? ?.{0,8}(नहीं है|nahi hai|नहीं चल|नहीं लिया|nahi liya).{0,25}(मिल|mil|फिर|phir|तो|toh)|(bajaj|बजाज) .{0,20}(ज़रूरी|जरूरी|zaroori|required|होना)"),
 "docs": ("which documents are needed for this plan", "public",
   "{sir}, चार चीज़ें लगती हैं। PAN, Aadhaar, latest salary slip, और पिछले तीन महीने का bank statement। Balance transfer करवाना हो तो पुराने loan का statement भी। सब कुछ online हो जाता है।",
   "{sir}, chaar cheezein lagti hain. PAN, Aadhaar, latest salary slip, aur pichhle 3 mahine ka bank statement. Balance transfer karwana ho toh purane loan ka statement bhi. Sab kuch online ho jaata hai.",
   "{sir}, you need four things. PAN, Aadhaar, your latest salary slip, and the last three months of bank statement. For a balance transfer, the old loan statement too. It is all done online.",
   r"(कौन|kaun|क्या|kya|what|which) .{0,14}(document|डॉक्यूमेंट|paper|कागज|kagaz)|(document|डॉक्यूमेंट|कागज|kagaz).{0,14}(चाहिए|chahiye|लगेंगे|lagenge|लगते|need|required)"),
 "security": ("collateral, guarantor, mortgage needed", "public",
   "नहीं {sir}, ना कोई property गिरवी रखनी है, ना कोई guarantor चाहिए। ये loan आपकी salary और CIBIL के basis पर मिलता है।",
   "Nahi {sir}, na koi property girvi rakhni hai, na koi guarantor chahiye. Ye loan aapki salary aur CIBIL ke basis par milta hai.",
   "No {sir}, you don't have to pledge any property and you don't need a guarantor. This loan is based on your salary and CIBIL.",
   r"collateral|guarantor|गारंटर|गिरवी|girvi|mortgage|(property|प्रॉपर्टी|security|सिक्योरिटी).{0,14}(रखनी|rakhni|देनी|deni|चाहिए|chahiye|need)"),
 "insurance": ("is insurance compulsory or added", "demo",
   "{sir}, insurance लेना ज़रूरी नहीं है, वो आपकी मर्ज़ी है। Final offer में अगर insurance जुड़ा दिखे और आपको नहीं चाहिए, तो accept करने से पहले हटाने को बोल दीजिए।",
   "{sir}, insurance lena zaroori nahi hai, woh aapki marzi hai. Final offer mein agar insurance juda dikhe aur aapko nahi chahiye, toh accept karne se pehle hataane ko bol dijiye.",
   "{sir}, insurance is optional. If you see it in the final offer and you don't want it, ask for it to be removed before you accept.",
   r"insurance|इंश्योरेंस|बीमा|bima\b"),
 "company": ("who is MoneyStar, link with Bajaj, are you a bank", "demo",
   "{sir}, MoneyStar एक loan service company है। हम आपको सही loan offer तक पहुँचाते हैं, और loan Bajaj Finserv या partner bank ही देता है। MoneyStar खुद bank नहीं है। हमारी details moneystar dot in पर हैं।",
   "{sir}, MoneyStar ek loan service company hai. Hum aapko sahi loan offer tak pahunchate hain, aur loan Bajaj Finserv ya partner bank hi deta hai. MoneyStar khud bank nahi hai. Hamari details moneystar.in par hain.",
   "{sir}, MoneyStar is a loan service company. We help you find the right loan offer, and the loan itself comes from Bajaj Finserv or a partner bank. MoneyStar is not a bank. Our details are on moneystar dot in.",
   r"(moneystar|money star|मनीस्टार|मनी स्टार) .{0,14}(क्या|kya|कौन|kaun|what|bank)|(bajaj|बजाज) .{0,8}(से|se) (हो|ho|हैं|hain|बोल)|(bank|बैंक) (हो|ho) (क्या|kya)|are you (a )?(bank|from bajaj)|(office|ऑफिस|branch|ब्रांच|address) .{0,12}(कहां|कहाँ|kahan|where|है|hai)|where is your (office|branch)"),
 "next": ("what happens next, the process after sending the slip", "demo",
   "{sir}, आगे बस तीन steps हैं। आप WhatsApp पर slip भेजते हैं, हमारे advisor एक working day में आपकी eligibility देखकर exact rate और EMI बताते हैं, और फिर आप decide करते हैं। उससे पहले कोई commitment नहीं है।",
   "{sir}, aage bas teen steps hain. Aap WhatsApp par slip bhejte hain, hamare advisor ek working day mein aapki eligibility dekhkar exact rate aur EMI batate hain, aur phir aap decide karte hain. Usse pehle koi commitment nahi hai.",
   "{sir}, there are just three steps. You send the slip on WhatsApp, our advisor checks your eligibility in one working day and tells you the exact rate and EMI, and then you decide. There is no commitment before that.",
   r"(आगे|aage|फिर|phir|उसके बाद|uske baad) (क्या|kya) (होगा|hoga|करना|karna)|(process|प्रोसेस|procedure) (क्या|kya|है|hai|बता|bata)|what (happens )?next|(कैसे|kaise) (apply|अप्लाई)|how (do i|to) apply"),
 "privacy": ("is my data safe, who sees my salary slip or details", "demo",
   "सही सवाल है {sir}. आपकी slip सिर्फ eligibility check करने के लिए हमारे loan advisor और lender देखते हैं। OTP, PIN या password हम कभी नहीं माँगते। और आप कभी भी अपनी details हटवा सकते हैं।",
   "Sahi sawal hai {sir}. Aapki slip sirf eligibility check karne ke liye hamare loan advisor aur lender dekhte hain. OTP, PIN ya password hum kabhi nahi maangte. Aur aap kabhi bhi apni details hatwa sakte hain.",
   "That's a fair question {sir}. Your slip is seen only by our loan advisor and the lender, to check your eligibility. We never ask for an OTP, PIN or password. And you can ask us to delete your details any time.",
   r"(data|डेटा|details|डिटेल्स|slip|स्लिप|जानकारी|jaankari) .{0,16}(safe|सेफ|सुरक्षित|surakshit|misuse|मिसयूज|leak|लीक|गलत)|(data|डेटा|details|number) .{0,16}(बेच|bech|sell|sold)|privacy|misuse|मिसयूज|(कौन|kaun|who) .{0,10}(देखेगा|dekhega|sees)"),
 "use": ("what can I use the money for", "demo",
   "{sir}, पैसा आप अपनी किसी भी ज़रूरत के लिए use कर सकते हैं। जैसे शादी, इलाज, पढ़ाई, घर की मरम्मत, या पुराना महंगा loan बंद करना। बस किसी गैर कानूनी काम या share market में नहीं लगा सकते।",
   "{sir}, paisa aap apni kisi bhi zaroorat ke liye use kar sakte hain. Jaise shaadi, ilaaj, padhai, ghar ki marammat, ya purana mehnga loan band karna. Bas kisi gair kanooni kaam ya share market mein nahi laga sakte.",
   "{sir}, you can use the money for any personal need, like a wedding, medical bills, education, home repairs, or closing an old costly loan. Only not for anything illegal or for the share market.",
   r"(किस काम|kis kaam|किसलिए use|कहाँ use|kahan use|किस चीज).{0,14}(लिए|liye|use|सकते)?|(शादी|shaadi|wedding|इलाज|medical|पढ़ाई|education) (के लिए|ke liye|for).{0,14}(मिल|mil|ले|le\b|use)|what can i use"),
 "biz": ("can a self-employed or business person get this same plan", "script",
   "{sir}, ये वाला plan salaried लोगों के लिए है। लेकिन business वालों के लिए हमारे पास एक application form है, जिसमें multiple banks आपके CIBIL और bank transactions के basis पर offer दे सकते हैं।",
   "{sir}, ye wala plan salaried logon ke liye hai. Lekin business walon ke liye hamare paas ek application form hai, jismein multiple banks aapke CIBIL aur bank transactions ke basis par offer de sakte hain.",
   "{sir}, this plan is for salaried people. But for business owners we have an application form, where multiple banks can make an offer based on your CIBIL and bank transactions.",
   r"(business|बिज़नेस|बिजनेस|self.?employ\w*|दुकान) .{0,14}(वाले|वालों|wale|walon|को भी|ko bhi|के लिए|ke liye).{0,14}(है|hai|मिल|mil)?"),
 "tax": ("tax benefit", "demo",
   "{sir}, personal loan पर आम तौर पर सीधा tax benefit नहीं मिलता। पैसा किस काम में लगा, उस पर depend करता है, तो अपने CA से एक बार पूछ लीजिएगा।",
   "{sir}, personal loan par aam taur par seedha tax benefit nahi milta. Paisa kis kaam mein laga, us par depend karta hai, toh apne CA se ek baar pooch leejiyega.",
   "{sir}, a personal loan usually has no direct tax benefit. It depends on how the money is used, so please check with your CA.",
   r"\btax\b|टैक्स"),
 "cancel": ("can I cancel or say no later, any commitment", "demo",
   "बिल्कुल {sir}, final offer accept करने से पहले आप कभी भी मना कर सकते हैं, कोई charge नहीं है। Offer देखना और loan लेना, दोनों अलग चीज़ें हैं।",
   "Bilkul {sir}, final offer accept karne se pehle aap kabhi bhi mana kar sakte hain, koi charge nahi hai. Offer dekhna aur loan lena, dono alag cheezein hain.",
   "Of course {sir}, you can say no any time before you accept the final offer, and there is no charge. Seeing the offer and taking the loan are two separate things.",
   r"cancel|कैंसल|कैंसिल|(बाद में|baad mein|later) .{0,8}(मना|mana)|commitment|(ज़बरदस्ती|जबरदस्ती|zabardasti)"),
 "free": ("does MoneyStar charge me, advance payment", "demo",
   "{sir}, MoneyStar आपसे कोई fee नहीं लेता, और advance payment तो किसी को भी मत दीजिए। Processing fee होती है, पर वो lender की होती है और loan amount में से ही कटती है।",
   "{sir}, MoneyStar aapse koi fee nahi leta, aur advance payment toh kisi ko bhi mat dijiye. Processing fee hoti hai, par woh lender ki hoti hai aur loan amount mein se hi katti hai.",
   "{sir}, MoneyStar does not charge you anything, and please never pay anyone in advance. There is a processing fee, but it belongs to the lender and is cut from the loan amount.",
   r"(आपको|aapko|आपका|aapka|your) .{0,14}(commission|कमीशन|fees?\b|फीस|पैसा देना|paisa dena)|advance|एडवांस|(पहले|pehle) .{0,10}(पैसे|paise|payment) (देने|dene|देना|dena)|commission|कमीशन"),
 "emi": ("how much will the EMI be, calculate EMI, how much will I save", "script",
   "{sir}, मोटा हिसाब बताती हूँ। {amt} पर, starting rate से, Personal Loan में नौ साल की EMI लगभग {emi} बनती है। और OD format में पहले तीन साल सिर्फ interest, यानी लगभग {io} महीना। Exact आपकी profile पर depend करेगा।",
   "{sir}, mota hisaab batati hoon. {amt_s} par, starting rate se, Personal Loan mein 9 saal ki EMI lagbhag {emi_s} banti hai. Aur OD format mein pehle 3 saal sirf interest, yani lagbhag {io_s} mahina. Exact aapki profile par depend karega.",
   "{sir}, here is a rough figure. For {amt}, at the starting rate, the Personal Loan EMI over nine years is about {emi}. In the overdraft format you pay only interest for the first three years, about {io} a month. The exact amount depends on your profile.",
   r"(कितनी|कितना|kitni|kitna|how much) .{0,16}(emi|किस्त|kist|बचेगा|bachega|बचत|bachat|save)|emi .{0,20}(कितनी|kitni|कितना|kitna|calculate|बनेगी|banegi|आएगी|aayegi|होगी|hogi)|(what|calculate).{0,20}\bemi\b"),
}
QUESTIONS = {k: v[0] for k, v in K.items()}
PATTERNS = [(k, v[5]) for k, v in K.items()]

# For the model's own short replies. Same facts as above, squeezed.
FACTS = """Flexi Overdraft Backup Plan, up to 9 years, for salaried people earning above 75,000 a month; lender is Bajaj Finserv or a partner bank, MoneyStar only arranges it. Joins personal loans and card dues from other banks into one loan, optional top-up. Not for home, car or gold loans. Two formats: Personal Loan (fixed EMI) or overdraft (interest only on money used, only interest for the first 3 years, then EMI rises). No collateral or guarantor. Unsecured, fully online: PAN, Aadhaar, salary slip, bank statement. Others get an application form with several banks, or a self-apply link. Salary slip: only to work out exact eligibility and rate, seen by the advisor and lender, sent only if the customer is comfortable; without it they can use the form. No commitment before accepting the final offer. Never ask for OTP, PIN or password. Checking the offer is a soft inquiry."""

RATE_PL, RATE_OD, YEARS = 9.99, 12.5, 9


def emi(p: float, rate: float = RATE_PL, years: int = YEARS) -> float:
    r, n = rate / 1200, years * 12
    return p * r / (1 - (1 + r) ** -n)


def emi_figures(p: int, en: bool = False) -> dict:
    from .numbers import say
    a, b = round(emi(p), -2), round(p * RATE_OD / 1200, -2)
    inr = lambda n: "₹" + _comma(int(n))
    return {"amt": say(p, en), "emi": say(a, en), "io": say(b, en), "amt_s": inr(p), "emi_s": inr(a), "io_s": inr(b)}


def _comma(n: int) -> str:
    s = str(n)
    return s if len(s) <= 3 else re.sub(r"(?<=\d)(?=(\d\d)+$)", ",", s[:-3]) + "," + s[-3:]


if __name__ == "__main__":
    for b in ("demo", "public", "script"):
        print(f"\n{b.upper()}" + ("  <- MoneyStar must confirm" if b != "script" else ""))
        for k, v in K.items():
            if v[1] == b: print(f"  {k:10} {v[4].replace('{sir}, ', '')}")
