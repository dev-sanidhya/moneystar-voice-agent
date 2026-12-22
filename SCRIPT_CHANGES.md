# Where Neha's lines differ from the client's document

Everything else follows "Bajaj Calling Pitch.docx". Lines are in `agent/script.py`. Get MoneyStar's approval on this list.

| Script said | Agent says | Why |
|---|---|---|
| "I am Sumit behalf of Bajaj Finserv Multiple Bank Department" | "Main Neha, MoneyStar se, Bajaj Finserv ke Multiple Bank Department ke behalf par" | The caller is MoneyStar. MoneyStar must confirm in writing that it may use Bajaj's name on calls. |
| "Bajaj Finance se baat karne ke liye thank you" | "MoneyStar se baat karne ke liye thank you" | The customer spoke to MoneyStar. |
| BT, top-up and lower outflow "kar denge / ho jayegi" | "kar sakte hain / ho sakti hai" | Not certain before eligibility is checked. |
| "Fresh loan de sakta hoon... you will get the instant disbursement" | "Fresh loan ka option hai... approval milne par instant disbursal" | Approval isn't guaranteed. |
| "Aapka track record achha hai" (Q2) | Removed | The agent has no record to base this on. |
| CIBIL: "Bilkul nahi, soft inquiry" (Q4) | Same, plus "Final apply karne par bank apna normal credit check karta hai" | A full application normally causes a real credit check. |
| Money in 15 to 30 minutes (Q6) | "Aam taur par 15 se 30 minute" | Not a promise. |
| "EMI automatically kam ho jayegi" (Q7) | "EMI kam ho sakti hai" | Depends on the offer. |
| Exactly Rs 75,000 not covered | Treated as qualified | Client to confirm. |
| Salaried, no running loan: not covered | Offers a fresh overdraft or personal loan, then the same WhatsApp step | Client to confirm. |

| Customer bargains on the rate, or asks about tenure: not covered | Best rate comes from the senior loan advisor; tenure is the 9-year plan with 3 interest-only years | Both use only facts already in the script. |
| Caller is Sumit, a man | Neha, a woman, with a woman's grammar in every line | Asked for by Sanidhya. The client's script names Sumit, so tell them. |
| Fees not covered | "Processing fee 3.93% tak ho sakti hai" | From Bajaj's public pages through web search. MoneyStar must confirm. |
| Customer asks for Hindi | The same lines in plainer Hindi | Same rates and claims. |
| Customer is in a hurry | Shorter versions of the pitch and offers, spoken faster | Same claims, fewer words. Rates are left out unless asked. |
| English | A full English version of every line, used only if the customer asks for English | Same rates and claims. Needs a read-through by MoneyStar. |

Added lines for cases the script doesn't cover: AI disclosure if asked, "where did you get my number", fraud worry, fees, approval guarantee,
wrong number, do not call, a request for a human, other WhatsApp number, unclear audio, silence, reading out an OTP or card number, money trouble, someone else answering the phone, a family member who has died.

## Product answers MoneyStar must confirm before any real call

The script doesn't cover these. "public" comes from Bajaj Finserv's own pages as shown in web search results (the pages disagree in places, and nobody has checked them against this exact plan). "demo" is a placeholder.
To change one, edit `agent/knowledge.py` and restart. `python -m agent.knowledge` prints the full list.

| Topic | Source | What she says |
|---|---|---|
| excludes | demo | Let me be straight. Home loans and car loans cannot be moved into this, and neither can overdue EMIs. There is a separate processing fee. And in the overdraft format the principal gets added after three years, so the EMI goes up then. |
| elig | public | mainly three things are checked. You should be salaried with a monthly salary above seventy five thousand, be over twenty one years old, and have a CIBIL score of about six hundred and fifty or more. The final decision is with the lender. |
| score | public | a score above six hundred and fifty is usually fine, and a better score gets a better rate. If your score is low or you were rejected before, you can still check options from other banks on the form. |
| limit | public | the limit in this plan can go up to fifty five lakh. How much you get depends on your salary, your current EMIs and your CIBIL. |
| topup | demo | top-up is the extra money you get after your old loans are paid off. Say your limit is ten lakh and your old loans are seven lakh, then you can take up to three lakh as top-up. It is optional. |
| prepay | public | in the overdraft format you can deposit extra money any time, with no part payment charge. In the Personal Loan format, closing the loan early can cost up to four point seven two percent. The exact terms will be in the final offer. |
| bounce | public | if an EMI bounces there is a charge of about fifteen hundred rupees, and it affects your CIBIL too. So it is good to keep the EMI date just after your salary date. If you ever expect a problem, tell the lender early. |
| fixed | demo | in the Personal Loan format the rate is fixed, so your EMI does not change. For the overdraft format, the terms are written clearly in the final offer, please check them before you accept. |
| btprocess | demo | there are three steps. First you share the statement of your old loan. Then the new lender pays it off directly. And then the old bank gives you a closure letter, the NOC. It usually takes five to seven working days. |
| btwhich | demo | personal loans from other banks and credit card dues can be moved. Home loans, car loans and gold loans cannot, because they are taken against a property or an asset. |
| docs | public | you need four things. PAN, Aadhaar, your latest salary slip, and the last three months of bank statement. For a balance transfer, the old loan statement too. It is all done online. |
| security | public | No you don't have to pledge any property and you don't need a guarantor. This loan is based on your salary and CIBIL. |
| insurance | demo | insurance is optional. If you see it in the final offer and you don't want it, ask for it to be removed before you accept. |
| company | demo | MoneyStar is a loan service company. We help you find the right loan offer, and the loan itself comes from Bajaj Finserv or a partner bank. MoneyStar is not a bank. Our details are on moneystar dot in. |
| next | demo | there are just three steps. You send the slip on WhatsApp, our advisor checks your eligibility in one working day and tells you the exact rate and EMI, and then you decide. There is no commitment before that. |
| privacy | demo | That's a fair question. Your slip is seen only by our loan advisor and the lender, to check your eligibility. We never ask for an OTP, PIN or password. And you can ask us to delete your details any time. |
| use | demo | you can use the money for any personal need, like a wedding, medical bills, education, home repairs, or closing an old costly loan. Only not for anything illegal or for the share market. |
| tax | demo | a personal loan usually has no direct tax benefit. It depends on how the money is used, so please check with your CA. |
| cancel | demo | Of course you can say no any time before you accept the final offer, and there is no charge. Seeing the offer and taking the loan are two separate things. |
| free | demo | MoneyStar does not charge you anything, and please never pay anyone in advance. There is a processing fee, but it belongs to the lender and is cut from the loan amount. |
