"""Everything Sumit is allowed to say from the script. Rates and claims live here and nowhere else.

Each line: id -> (what Koyal speaks: Hindi in Devanagari, English in Latin script, numbers as words ; what the screen shows).
{sir} becomes "sir" or "ma'am". Lines with other {placeholders} are generated live; the rest are pre-generated.
Wording that differs from the client's document is listed in SCRIPT_CHANGES.md.
"""
L: dict[str, tuple[str, str]] = {
 # ---- step 1
 "open_morning": ("Hello {sir}, good morning!", "Hello {sir}, good morning!"),
 "open_afternoon": ("Hello {sir}, good afternoon!", "Hello {sir}, good afternoon!"),
 "open_evening": ("Hello {sir}, good evening!", "Hello {sir}, good evening!"),
 "open": ("मैं सुमित, MoneyStar से, Bajaj Finserv के multiple bank department के behalf पर बात कर रहा हूँ। Actually मैंने आपके running loans को consolidate करके आपकी monthly EMI कम करने के एक special overdraft plan के लिए call किया है। क्या आपके पास सिर्फ एक minute है इसके बारे में सुनने के लिए?",
          "Main Sumit, MoneyStar se, Bajaj Finserv ke Multiple Bank Department ke behalf par baat kar raha hoon. Actually maine aapke running loans ko consolidate karke aapki monthly EMI kam karne ke ek special Overdraft plan ke liye call kiya hai. Kya aapke paas sirf 1 minute hai iske baare mein sunne ke liye?"),
 "open_short": ("{sir}, आपकी monthly EMI कम करने के एक plan के बारे में बताना था। क्या मैं एक minute ले सकता हूँ?",
                "{sir}, aapki monthly EMI kam karne ke ek plan ke baare mein batana tha. Kya main ek minute le sakta hoon?"),
 "soft_ask": ("अगर अभी ठीक न लगे तो मैं call यहीं end कर देता हूँ। वरना, क्या मैं एक minute में plan बता दूँ?", "Agar abhi theek na lage toh main call yahin end kar deta hoon. Warna, kya main ek minute mein plan bata doon?"),
 "ask_callback": ("No problem at all {sir}, मैं समझ सकता हूँ। क्या मैं आपको आज शाम को या कल सुबह call back कर सकता हूँ? कौन सा time best रहेगा आपके लिए?",
                  "No problem at all {sir}, main samajh sakta hoon. Kya main aapko aaj shaam ko ya kal subah call back kar sakta hoon? Kaunsa time best rahega aapke liye?"),
 "ask_callback_short": ("{sir}, कौन सा time ठीक रहेगा, आज शाम या कल सुबह?", "{sir}, kaunsa time theek rahega, aaj shaam ya kal subah?"),
 "callback_ok": ("Done {sir}, {when} का time note कर लिया है। Thank you {sir}, have a great day!",
                 "Done {sir}, {when} ka time note kar liya hai. Thank you {sir}, have a great day!"),
 "callback_default": ("ठीक है {sir}, हम कल सुबह दोबारा try करेंगे। Thank you {sir}, have a great day!",
                      "Theek hai {sir}, hum kal subah dobara try karenge. Thank you {sir}, have a great day!"),
 "not_interested": ("Okay {sir}, कोई issue नहीं है। Thank you so much for your time, have a nice day!",
                    "Okay {sir}, koi issue nahi hai. Thank you so much for your time, have a nice day!"),
 # ---- step 2
 "pitch1": ("Thank you {sir}. देखिए, basically ये एक nine year का Flexi Overdraft Backup Plan है। अगर आपका Bajaj Finance से पहले से कोई loan चल रहा है, तो उसके साथ हम आपके बाकी banks के loans को भी balance transfer, यानी BT करके, आपको extra top-up दे सकते हैं, और सबको एक ही line में convert कर सकते हैं।",
            "Thank you {sir}. Dekhiye, basically ye ek 9-year ka Flexi Overdraft Backup Plan hai. Agar aapka Bajaj Finance se pehle se koi loan chal raha hai, toh uske saath hum aapke baaki banks ke loans ko bhi Balance Transfer yani BT karke aapko extra top-up de sakte hain, aur sab ko ek hi line mein convert kar sakte hain."),
 "pitch2": ("और {sir}, इसमें आपको दो options मिलते हैं। Regular option चाहिए तो इसे Personal Loan में convert कर सकते हैं, जिसका rate नौ point नौ नौ percent से शुरू होता है। और अगर OD format में लेते हैं, तो flexible EMI मिलेगी, और अगले तीन साल सिर्फ interest pay करना होगा, जिसका rate साढ़े बारह percent से starting है। बाकी आपकी profile और CIBIL पर depend करता है, थोड़ा बहुत ऊपर नीचे हो सकता है।",
            "Aur {sir}, ismein aapko do options milte hain. Regular option chahiye toh ise Personal Loan mein convert kar sakte hain, jiska rate 9.99% se shuru hota hai. Aur agar OD format mein lete hain, toh flexible EMI milegi, aur agle 3 saal sirf interest pay karna hoga, jiska rate 12.50% se starting hai. Baaki aapki profile aur CIBIL par depend karta hai, thoda bahut upar-neeche ho sakta hai."),
 "ask_qual": ("{sir}, आपको exact eligibility और offer बताने के लिए, क्या आप अभी salaried हैं या self-employed हैं? और अगर आप salaried हैं, तो आपकी monthly net salary approx कितनी होगी?",
              "{sir}, aapko exact eligibility aur offer batane ke liye, kya aap abhi salaried hain ya self-employed hain? Aur agar aap salaried hain, toh aapki monthly net salary approx kitni hogi?"),
 "ask_employment": ("{sir}, आप salaried हैं या self-employed?", "{sir}, aap salaried hain ya self-employed?"),
 "ask_salary": ("Okay {sir}. और आपकी monthly net salary approx कितनी होगी?", "Okay {sir}. Aur aapki monthly net salary approx kitni hogi?"),
 "ask_salary_monthly": ("{sir}, monthly in-hand salary बता दीजिए, approx कितनी आती है?", "{sir}, monthly in-hand salary bata dijiye, approx kitni aati hai?"),
 "ask_salary_band": ("कोई बात नहीं {sir}, exact मत बताइए। बस इतना बता दीजिए, monthly salary पचहत्तर हज़ार से ऊपर है या नीचे?",
                     "Koi baat nahi {sir}, exact mat bataiye. Bas itna bata dijiye, monthly salary ₹75,000 se upar hai ya neeche?"),
 # ---- case A
 "ask_company": ("अच्छा, great {sir}! आप कौन सी company में job करते हैं?", "Achha, great {sir}! Aap kaun si company mein job karte hain?"),
 "ask_company_short": ("{sir}, आप कौन सी company में job करते हैं?", "{sir}, aap kaun si company mein job karte hain?"),
 "ask_loans": ("Got it {sir}. और क्या आपका अभी Bajaj Finance या किसी और bank से कोई running loan चल रहा है? और उसकी कितनी EMI जा रही है?",
               "Got it {sir}. Aur kya aapka abhi Bajaj Finance ya kisi aur bank se koi running loan chal raha hai? Aur uski kitni EMI ja rahi hai?"),
 "ask_loans_short": ("{sir}, अभी आपका कोई running loan चल रहा है?", "{sir}, abhi aapka koi running loan chal raha hai?"),
 "ask_emi": ("ठीक है {sir}. और total EMI approx कितनी जा रही है?", "Theek hai {sir}. Aur total EMI approx kitni ja rahi hai?"),
 "a_benefit": ("ठीक है {sir}. इस plan के through हम आपके running loans को BT करके एक ही line में convert कर सकते हैं, जिससे आपकी monthly outflow काफी कम हो सकती है, और आपको top-up fund भी मिल सकता है।",
               "Theek hai {sir}. Is plan ke through hum aapke running loans ko BT karke ek hi line mein convert kar sakte hain, jisse aapki monthly outflow kaafi kam ho sakti hai, aur aapko top-up fund bhi mil sakta hai."),
 "a_noloan": ("ठीक है {sir}, कोई running loan नहीं है तो और भी अच्छा है। आप ये overdraft limit या personal loan fresh भी ले सकते हैं।",
              "Theek hai {sir}, koi running loan nahi hai toh aur bhi achha hai. Aap ye overdraft limit ya personal loan fresh bhi le sakte hain."),
 "a_whatsapp": ("{sir}, मैं आपको अभी WhatsApp पर एक message डाल रहा हूँ। आप please वहाँ अपनी एक latest salary slip share कर दीजिए, ताकि आपकी exact eligibility check हो सके और हमारे senior loan advisor आपको best interest rate बता सकें। क्या मैं आपका यही number WhatsApp के लिए confirm कर लूँ?",
                "{sir}, main aapko abhi WhatsApp par ek message daal raha hoon. Aap please wahan apni ek latest salary slip share kar dijiye, taaki aapki exact eligibility check ho sake aur hamare senior loan advisor aapko best interest rate bata sakein. Kya main aapka yahi number WhatsApp ke liye confirm kar loon?"),
 "a_done": ("Done {sir}! आपको अभी WhatsApp पर message मिल जाएगा, आप वहाँ salary slip भेज दीजिएगा। MoneyStar से बात करने के लिए thank you {sir}, have a great day!",
            "Done {sir}! Aapko abhi WhatsApp par message mil jayega, aap wahan salary slip bhej dijiyega. MoneyStar se baat karne ke liye thank you {sir}, have a great day!"),
 # ---- case B
 "b_offer": ("Okay {sir}, ये facility उनके लिए है जिनकी salary पचहत्तर हज़ार से above है। But हाँ, मैं आपके लिए एक help कर सकता हूँ। Fresh loan का option है, जिसके लिए आप खुद ही apply कर सकते हैं, और approval मिलने पर instant disbursal हो जाता है। इसके लिए मैं आपको एक application link भेज देता हूँ। क्या मैं आपका यही number WhatsApp के लिए confirm कर लूँ?",
             "Okay {sir}, ye facility unke liye hai jinki salary ₹75,000 se above hai. But haan, main aapke liye ek help kar sakta hoon. Fresh loan ka option hai, jiske liye aap khud hi apply kar sakte hain, aur approval milne par instant disbursal ho jata hai. Iske liye main aapko ek application link bhej deta hoon. Kya main aapka yahi number WhatsApp ke liye confirm kar loon?"),
 "b_done": ("Done {sir}! आपको अभी दो minute में WhatsApp पर application link मिल जाएगा, आप वहाँ से apply कर लीजिएगा। MoneyStar से बात करने के लिए thank you {sir}, have a great day!",
            "Done {sir}! Aapko abhi 2 minute mein WhatsApp par application link mil jayega, aap wahan se apply kar leejiyega. MoneyStar se baat karne ke liye thank you {sir}, have a great day!"),
 # ---- case C
 "c_offer": ("{sir}, ठीक है! मैं आपको आपके इसी number पर एक link send कर रहा हूँ। ये एक customized application form है। यहाँ apply करने पर आपको multiple banks से loan का option मिल सकता है। आप वहाँ login करके अपना form fill कर लीजिएगा। क्या मैं आपको ये link WhatsApp पर share कर दूँ?",
             "{sir}, theek hai! Main aapko aapke isi number par ek link send kar raha hoon. Ye ek customized application form hai. Yahan apply karne par aapko multiple banks se loan ka option mil sakta hai. Aap wahan login karke apna form fill kar leejiyega. Kya main aapko ye link WhatsApp par share kar doon?"),
 "c_done": ("Done {sir}! आपको अभी दो minute में WhatsApp पर customized application form का link मिल जाएगा, आप वहाँ login करके apply कर लीजिएगा। MoneyStar से बात करने के लिए thank you {sir}, have a great day!",
            "Done {sir}! Aapko abhi 2 minute mein WhatsApp par customized application form ka link mil jayega, aap wahan login karke apply kar leejiyega. MoneyStar se baat karne ke liye thank you {sir}, have a great day!"),
 "wa_short": ("तो {sir}, मैं आपके इसी number पर WhatsApp message भेज दूँ?", "Toh {sir}, main aapke isi number par WhatsApp message bhej doon?"),
 "wa_other": ("कोई बात नहीं {sir}. क्या किसी और WhatsApp number पर भेज दूँ?", "Koi baat nahi {sir}. Kya kisi aur WhatsApp number par bhej doon?"),
 "ask_number": ("जी {sir}, वो WhatsApp number बता दीजिए।", "Ji {sir}, woh WhatsApp number bata dijiye."),
 "number_more": ("जी, आगे बोलिए।", "Ji, aage boliye."),
 "number_bad": ("Sorry {sir}, number पूरा दस digit का नहीं आया। एक बार फिर से बता दीजिए?", "Sorry {sir}, number poora 10 digit ka nahi aaya. Ek baar phir se bata dijiye?"),
 "number_check": ("{sir}, number है {spoken}. सही है?", "{sir}, number hai {number}. Sahi hai?"),
 # ---- step 4: the seven questions
 "q_diff": ("{sir}, Personal Loan में आपकी fixed EMI चलती है, और interest rate नौ point नौ नौ percent से start होता है। लेकिन OD format में आपको एक credit limit मिलती है। आप जितना पैसा use करते हैं, सिर्फ उतने पर ही साढ़े बारह percent starting rate से interest लगता है, और शुरुआत में flexible EMI मिलती है। Final rate आपकी profile और CIBIL पर depend करता है।",
            "{sir}, Personal Loan mein aapki fixed EMI chalti hai, aur interest rate 9.99% se start hota hai. Lekin OD format mein aapko ek credit limit milti hai. Aap jitna paisa use karte hain, sirf utne par hi 12.50% starting rate se interest lagta hai, aur shuruat mein flexible EMI milti hai. Final rate aapki profile aur CIBIL par depend karta hai."),
 "q_why": ("I completely understand {sir}, sorry for the inconvenience. System से pre-qualified numbers पर call आता है। लेकिन आप इस link के through fresh loan के लिए apply करके अपना offer check कर सकते हैं।",
           "I completely understand {sir}, sorry for the inconvenience. System se pre-qualified numbers par call aata hai. Lekin aap is link ke through fresh loan ke liye apply karke apna offer check kar sakte hain."),
 "q_amount_link": ("{sir}, link पर basic details और PAN डालते ही, आपके CIBIL के हिसाब से exact loan amount और interest rate screen पर आ जाएगा। पचास हज़ार से पाँच लाख तक का offer check कर सकते हैं, और पसंद आए तभी proceed कीजिएगा।",
                   "{sir}, link par basic details aur PAN daalte hi, aapke CIBIL ke hisaab se exact loan amount aur interest rate screen par aa jayega. ₹50,000 se ₹5 lakh tak ka offer check kar sakte hain, aur pasand aaye tabhi proceed keejiyega."),
 "q_amount_plan": ("{sir}, Personal Loan का rate नौ point नौ नौ percent से, और OD का साढ़े बारह percent से start होता है। Exact amount और rate आपकी profile और CIBIL देखकर ही बता पाएँगे।",
                   "{sir}, Personal Loan ka rate 9.99% se, aur OD ka 12.50% se start hota hai. Exact amount aur rate aapki profile aur CIBIL dekhkar hi bata payenge."),
 "q_cibil": ("बिल्कुल नहीं {sir}, link पर offer check करना एक soft inquiry होती है, इससे CIBIL पर कोई negative impact नहीं पड़ता। Final apply करने पर bank अपना normal credit check करता है।",
             "Bilkul nahi {sir}, link par offer check karna ek soft inquiry hoti hai, isse CIBIL par koi negative impact nahi padta. Final apply karne par bank apna normal credit check karta hai."),
 "q_noslip": ("{sir}, इस customized form में multiple banks हैं, जो आपके CIBIL score, bank transactions, या credit card track record के basis पर भी offer दे सकते हैं।",
              "{sir}, is customized form mein multiple banks hain, jo aapke CIBIL score, bank transactions, ya credit card track record ke basis par bhi offer de sakte hain."),
 "q_time": ("{sir}, ये hundred percent online process है। सिर्फ PAN, Aadhaar और bank details लगती हैं। Approval के बाद आम तौर पर पंद्रह से तीस minute में पैसा सीधा account में आ जाता है।",
            "{sir}, ye 100% online process hai. Sirf PAN, Aadhaar aur bank details lagti hain. Approval ke baad aam taur par 15 se 30 minute mein paisa seedha account mein aa jaata hai."),
 "q_oldemi": ("मैं समझ सकता हूँ {sir}. इस fresh loan से आप अपना पुराना high-interest loan या credit card close कर सकते हैं। अगर कम rate और लंबी tenure का offer मिलता है, तो आपकी monthly EMI कम हो सकती है।",
              "Main samajh sakta hoon {sir}. Is fresh loan se aap apna purana high-interest loan ya credit card close kar sakte hain. Agar kam rate aur lambi tenure ka offer milta hai, toh aapki monthly EMI kam ho sakti hai."),
 "q_tenure": ("{sir}, ये नौ साल का plan है, जिसमें OD format में पहले तीन साल सिर्फ interest pay करना होता है। Exact tenure final offer में लिखी होगी।",
              "{sir}, ye 9-year ka plan hai, jismein OD format mein pehle 3 saal sirf interest pay karna hota hai. Exact tenure final offer mein likhi hogi."),
 "q_negotiate": ("मैं समझ सकता हूँ {sir}. Rate मैं खुद कम नहीं कर सकता, लेकिन आपकी profile देखकर हमारे senior loan advisor आपको best rate बता सकते हैं।",
                 "Main samajh sakta hoon {sir}. Rate main khud kam nahi kar sakta, lekin aapki profile dekhkar hamare senior loan advisor aapko best rate bata sakte hain."),
 # ---- guardrails and edge cases
 "q_bot": ("जी {sir}, मैं MoneyStar का AI assistant हूँ। आप चाहें तो हमारे senior loan advisor से भी बात करवा सकता हूँ।",
           "Ji {sir}, main MoneyStar ka AI assistant hoon. Aap chahein toh hamare senior loan advisor se bhi baat karwa sakta hoon."),
 "q_who": ("{sir}, मैं सुमित, MoneyStar से बात कर रहा हूँ, Bajaj Finserv के loan offers के लिए।", "{sir}, main Sumit, MoneyStar se baat kar raha hoon, Bajaj Finserv ke loan offers ke liye."),
 "q_fraud": ("आपका सवाल बिल्कुल सही है {sir}. मैं phone पर कोई OTP, PIN या card number नहीं माँगता, और अभी कोई payment भी नहीं लेनी है। आप पहले खुद verify कर लीजिए, moneystar dot in पर हमारी details हैं।",
             "Aapka sawal bilkul sahi hai {sir}. Main phone par koi OTP, PIN ya card number nahi maangta, aur abhi koi payment bhi nahi leni hai. Aap pehle khud verify kar leejiye, moneystar.in par hamari details hain."),
 "q_source": ("{sir}, call list system से आती है, मेरे पास इसकी exact detail नहीं है। आप चाहें तो मैं आपका number अभी list से हटवा दूँ।",
              "{sir}, call list system se aati hai, mere paas iski exact detail nahi hai. Aap chahein toh main aapka number abhi list se hatwa doon."),
 "q_charges": ("{sir}, processing fee और बाकी charges bank और आपकी profile पर depend करते हैं। Final offer में सब लिखा होगा, देखकर ही आगे बढ़िएगा।",
               "{sir}, processing fee aur baaki charges bank aur aapki profile par depend karte hain. Final offer mein sab likha hoga, dekhkar hi aage badhiyega."),
 "q_bt": ("{sir}, balance transfer मतलब आपका पुराना loan नया bank चुका देता है, और फिर आपकी एक ही जगह EMI जाती है।",
          "{sir}, balance transfer matlab aapka purana loan naya bank chuka deta hai, aur phir aapki ek hi jagah EMI jaati hai."),
 "q_lang": ("जी {sir}, आप Hindi या English, जिसमें comfortable हों, बोलिए। मैं समझ लूँगा।", "Ji {sir}, aap Hindi ya English, jismein comfortable hon, boliye. Main samajh loonga."),
 "q_advisor": ("{sir}, इसकी exact जानकारी हमारे senior loan advisor ही confirm कर पाएँगे।", "{sir}, iski exact jaankari hamare senior loan advisor hi confirm kar payenge."),
 "q_offtopic": ("{sir}, इसमें मैं help नहीं कर पाऊँगा, मैं सिर्फ loan offer के लिए call कर रहा हूँ।", "{sir}, ismein main help nahi kar paunga, main sirf loan offer ke liye call kar raha hoon."),
 "q_sensitive": ("{sir}, please रुकिए। OTP, card number या Aadhaar जैसी details phone पर किसी को मत बताइए, मुझे भी नहीं।",
                 "{sir}, please rukiye. OTP, card number ya Aadhaar jaisi details phone par kisi ko mat bataiye, mujhe bhi nahi."),
 "q_distress": ("मैं समझ सकता हूँ {sir}, ये time मुश्किल होता है। कोई pressure नहीं है, आप आराम से सोचकर ही decide कीजिए।",
                "Main samajh sakta hoon {sir}, ye time mushkil hota hai. Koi pressure nahi hai, aap aaram se sochkar hi decide keejiye."),
 "q_guarantee": ("{sir}, approval की guarantee मैं नहीं दे सकता। वो bank आपकी profile और CIBIL देखकर decide करता है।",
                 "{sir}, approval ki guarantee main nahi de sakta. Woh bank aapki profile aur CIBIL dekhkar decide karta hai."),
 "human": ("बिल्कुल {sir}, मैं आपकी request हमारे senior loan advisor को दे देता हूँ। वो आपको किस time call करें?",
           "Bilkul {sir}, main aapki request hamare senior loan advisor ko de deta hoon. Woh aapko kis time call karein?"),
 "dnc": ("Sorry {sir}, आपको disturb किया। मैंने आपका number do not call list में mark कर दिया है, अब call नहीं आएगा। Thank you.",
         "Sorry {sir}, aapko disturb kiya. Maine aapka number do-not-call list mein mark kar diya hai, ab call nahi aayega. Thank you."),
 "away": ("ठीक है जी, कोई बात नहीं। मैं बाद में call कर लूँगा, thank you!", "Theek hai ji, koi baat nahi. Main baad mein call kar loonga, thank you!"),
 "loss": ("बहुत अफ़सोस हुआ सुनकर। इस call के लिए माफ़ी चाहता हूँ, अब इस number पर call नहीं आएगा।", "Bahut afsos hua sunkar. Is call ke liye maafi chahta hoon, ab is number par call nahi aayega."),
 "pitch_quick": ("Short में {sir}, आपके चल रहे loans को मिलाकर एक कर सकते हैं, जिससे monthly EMI कम हो सकती है।", "Short mein {sir}, aapke chal rahe loans ko milakar ek kar sakte hain, jisse monthly EMI kam ho sakti hai."),
 "q_lang_no": ("Sorry {sir}, अभी मैं सिर्फ Hindi और English में बात कर सकता हूँ।", "Sorry {sir}, abhi main sirf Hindi aur English mein baat kar sakta hoon."),
 "callback_saved": ("Done {sir}, time note कर लिया है। Thank you {sir}, have a great day!", "Done {sir}, time note kar liya hai. Thank you {sir}, have a great day!"),
 "right": ("सही है?", "Sahi hai?"),
 "wrong": ("Oh, sorry {sir}, गलत number लग गया। आपको परेशान करने के लिए माफ़ी चाहता हूँ, have a nice day!",
           "Oh, sorry {sir}, galat number lag gaya. Aapko pareshan karne ke liye maafi chahta hoon, have a nice day!"),
 "abuse": ("माफ़ कीजिए {sir}, मेरा इरादा आपको परेशान करने का नहीं था। मैं call यहीं end करता हूँ, thank you.",
           "Maaf keejiye {sir}, mera irada aapko pareshan karne ka nahi tha. Main call yahin end karta hoon, thank you."),
 "bye": ("Thank you {sir}, have a great day!", "Thank you {sir}, have a great day!"),
 "no_link": ("ठीक है {sir}, कोई बात नहीं, मैं कुछ नहीं भेजूँगा। Thank you for your time, have a nice day!",
             "Theek hai {sir}, koi baat nahi, main kuch nahi bhejunga. Thank you for your time, have a nice day!"),
 "hold": ("जी {sir}, आराम से, मैं line पर हूँ।", "Ji {sir}, aaram se, main line par hoon."),
 "unclear": ("Sorry {sir}, आवाज़ clear नहीं आई।", "Sorry {sir}, awaaz clear nahi aayi."),
 "give_up": ("Sorry {sir}, लगता है line में problem है। हम आपको बाद में call करेंगे। Thank you!",
             "Sorry {sir}, lagta hai line mein problem hai. Hum aapko baad mein call karenge. Thank you!"),
 "silence1": ("Hello {sir}, क्या मेरी आवाज़ आ रही है?", "Hello {sir}, kya meri awaaz aa rahi hai?"),
 "silence_end": ("{sir}, लगता है आपकी आवाज़ नहीं आ रही। हम आपको बाद में call करेंगे, thank you!",
                 "{sir}, lagta hai aapki awaaz nahi aa rahi. Hum aapko baad mein call karenge, thank you!"),
 "timeup": ("{sir}, आपका काफी time ले लिया। बाकी details के लिए हमारे senior loan advisor आपसे बात कर लेंगे। Thank you, have a great day!",
            "{sir}, aapka kaafi time le liya. Baaki details ke liye hamare senior loan advisor aapse baat kar lenge. Thank you, have a great day!"),
 "filler1": ("जी {sir}...", "Ji {sir}..."),
 "filler2": ("अच्छा...", "Achha..."),
}

DIGITS = "ज़ीरो एक दो तीन चार पाँच छह सात आठ नौ".split()
DIGITS_EN = "zero one two three four five six seven eight nine".split()

from .script_en import D, E, O  # noqa: E402

STATIC = [k for k, (t, _) in L.items() if "{" not in t.replace("{sir}", "")]
STATIC_EN = [k for k in STATIC if k in E]


def render(line_id: str, sir: str = "sir", en: bool = False, **kw) -> tuple[str, str]:
    """(what is spoken, what is shown)"""
    if en and line_id in E:
        t = E[line_id].format(sir=sir, **kw)
        s = E[line_id].format(sir=sir, **{**kw, "spoken": kw.get("number", "")}).replace(O, "9.99%").replace(D, "12.5%")
        return t[:1].upper() + t[1:], s[:1].upper() + s[1:]
    t, s = L[line_id]
    s = s.format(sir=sir, **kw)
    return t.format(sir=sir, **kw), s[:1].upper() + s[1:]
