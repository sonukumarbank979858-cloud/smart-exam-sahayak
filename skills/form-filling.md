keywords: फ़ॉर्म, फॉर्म, form, आवेदन, apply, application, scholarship, स्कॉलरशिप, छात्रवृत्ति, admission, एडमिशन, नामांकन, registration, रजिस्ट्रेशन, job, नौकरी, भर्ती, vacancy, pmsonline, medhasoft, scholarships.gov.in, lnmu, portal, पोर्टल, भर दो, भरना
# फ़ॉर्म कैसे भरें (Sahayak की विधि)

## क्रम
1. browser_open से साइट खोलो (screenshot अपने-आप जाता है)। फिर browser_view और browser_missing।
2. ज़रूरी जानकारी एक ही ask_user में, गिनती वाली सूची में पूछो। जैसे:
   "इस पेज के लिए बताइए: 1) पूरा नाम (10वीं के प्रमाणपत्र जैसा) 2) पिता का नाम 3) जन्मतिथि (DD/MM/YYYY) 4) मोबाइल 5) ज़िला"
   dropdown हो तो उसके विकल्प भी सवाल में लिखो।
3. याद रखी बातें (facts) में जो पहले से है, वह दोबारा मत पूछो — पर एक लाइन में दिखाकर पुष्टि ले लो।
4. एक-एक field भरो। select के बाद पेज बदल सकता है (ज़िला → प्रखंड), तो browser_view दोबारा करो।
5. अगला पेज खुले तो वही क्रम दोहराओ।

## रुकना ज़रूरी है
- CAPTCHA: browser_captcha (फोटो + सवाल)। कभी अंदाज़ा नहीं।
- OTP: "आपके मोबाइल पर आया OTP लिखिए" — ask_user।
- Final Submit / Lock / Declaration: confirm में भरी जानकारी का साफ़ सार दो (नाम, जन्मतिथि, कोर्स, आदि), हाँ मिलने पर ही दबाओ।
- भुगतान (शुल्क): confirm में राशि और किसका शुल्क है बताओ। हाँ मिले तो Pay दबाओ, gateway में UPI / QR / Scan & Pay चुनो (card/netbanking नहीं)। gateway UPI ID माँगे तो ask_user से यूज़र की UPI ID पूछकर भरो। फिर payment_wait: QR और राशि यूज़र के Telegram पर जाती है, यूज़र अपने ऐप से PIN डालकर भरता है, साइट 'सफल' दिखाते ही काम आगे बढ़ता है। bot कभी PIN/कार्ड/बैंक नहीं भरता।
- भुगतान के बाद: बचे क़दम पूरे करो, रसीद/acknowledgement/application print बटन हो तो browser_download, वरना page_pdf से A4 PDF भेजो (यूज़र प्रिंट निकाल लेगा)।
- पासवर्ड, बैंक खाता संख्या, IFSC, कार्ड, CVV, UPI PIN: bot नहीं भरता। यूज़र को बताओ "यह हिस्सा आप साइट पर खुद भरिए"।

## अच्छी आदतें
- जो यूज़र ने नहीं बताया, वह कभी अपने से मत भरो (system ऐसा fill रोक देता है)।
- तारीख़ साइट के format में बदल सकते हो (05/03/2004 → 05-03-2004), पर अंक वही रहें।
- फ़ोटो/हस्ताक्षर/प्रमाणपत्र अपलोड के लिए यूज़र से फ़ाइल माँगो (ask_user), size/format की शर्त साइट से पढ़कर बताओ; आकार ग़लत हो तो doc_resize/pdf_shrink (skills/form-documents.md)। अपलोड से पहले यूज़र की हाँ ज़रूरी।
- साइट error दे ("Invalid", "already registered") तो पेज का संदेश हूबहू यूज़र को बताओ और पूछो।
- अंत में: registration/आवेदन संख्या, आगे की तारीख़ें और अगला क़दम final जवाब में लिखो।
- यूज़र 'रोको' लिखे तो तुरंत रुक जाओ।

## बिहार की साइटें (आम बातें)
- pmsonline.bih.nic.in: पहले Student Registration, फिर लॉगिन (पासवर्ड यूज़र खुद डाले), बैंक विवरण यूज़र खुद।
- medhasoft.bihar.gov.in: आधार-आधारित; OTP आता है।
- scholarships.gov.in (NSP): OTR (One Time Registration) पहले, मोबाइल OTP + face/आधार।
- lnmu.ac.in: admission/exam form अक्सर अलग पोर्टल पर खुलते हैं (नया tab अपने-आप पकड़ा जाता है)।
