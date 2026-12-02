# Sahayak प्रशिक्षण लॉग (14 दिन, रोज़ एक नया काम)

दिन 1 (01-12-2026): काम 1 फ़ॉर्म भरना — पूरा
- नया /form लिंक | काम command: कदम-दर-कदम फ़ॉर्म (scholarship/admission/job), 60 क़दम तक, 'रोको' से रुकता है।
- browser.py: captcha/OTP/पासवर्ड-बैंक/भुगतान/final-submit field अपने-आप पहचानना, खाली ज़रूरी fields की सूची, captcha की फोटो, JS confirm बिना हाँ के नहीं।
- agent.py: यूज़र ने जो नहीं बताया वह fill रुकता है, captcha/OTP अंदाज़े से नहीं, पासवर्ड/बैंक/भुगतान कभी नहीं, हर नए पेज पर screenshot; skills/form-filling.md नियम।

दिन 2 (02-12-2026): काम 2 फ़ॉर्म के काग़ज़ — पूरा
- नया formdocs.py: फ़ोटो/हस्ताक्षर को माँगे px + KB में (quality की binary search, ज़रूरत हो तो padding), preset (ssc, bpsc, ibps), नतीजा File की तरह।
- pdf बनाओ (फ़ोटो → A4 PDF, 'साफ़' से scan सफ़ाई) · pdf छोटा 200kb (ghostscript, फिर re-render) · pdf जोड़ो (pdfunite)।
- /form में: doc_resize और pdf_shrink tools; browser_upload अब हर फ़ाइल से पहले यूज़र की हाँ लेता है। skills/form-documents.md नियम।
- 'pdf बनाओ' अब फ़ोटो से PDF बनाता है; पिछले वीडियो के नोट्स के लिए 'नोट्स' या 'pdf नोट्स'।

दिन 3 (02-12-2026 को ही, आगे से): काम 3 रिमाइंडर/अलार्म — पूरा
- नया reminders.py: हिंदी/English समय (कल, परसों, शाम 6 बजे, हर सोमवार, 30 मिनट बाद, साढ़े/सवा/पौने), पहले regex फिर AI (strict JSON)।
- data/reminders.json (cache से बचता है), अलग thread; छूटे रिमाइंडर 'देर से' लिखकर; दोहराने वाले फिर लगते हैं।
- अलार्म = 3 संदेश 1-1 मिनट पर + voice note। फ़ोन का असली अलार्म bot नहीं लगा सकता — skills/reminders.md में notification आवाज़ की सेटिंग।
- टेस्ट: tests/test_new_skills.py, tests/test_bot_flow.py (python 3.12)।

दिन 4 (02-12-2026): काम 4 RTPS बिहार प्रमाण-पत्र (जाति/आय/निवास, अंचल स्तर) — पूरा (Proceed के बाद वाला हिस्सा असली पोर्टल पर अभी नहीं चला)
- नया rtps.py: 'मेरी जानकारी' (एक-एक सवाल, data/profile.json), दिखाओ/बदलो/मिटाओ; हिंदी-English fuzzy dropdown मिलान; प्रखंड से अनुमंडल खोजना।
- नया rtps_portal.py: serviceonline.bihar.gov.in पर label से field भरना (ID हर फ़ॉर्म में अलग), ज़िला→अनुमंडल→प्रखंड→पंचायत, थाना, Apply to Office, फ़ोटो 20–350 KB।
- असली पोर्टल पर TEST जानकारी से तीनों फ़ॉर्म Proceed से पहले तक भरकर जाँचे (बेगूसराय → बलिया → डंडारी → बांक), कुछ submit नहीं किया।
- captcha/OTP यूज़र से; अपलोड और Proceed/Submit से पहले 'हाँ'; पावती PDF + आवेदन संख्या; 'RTPS स्थिति <संख्या>'।
- privacy.py: logs में आधार/मोबाइल/profile values '***'; संदेशों में आधार के आख़िरी 4 अंक; काम के बाद काग़ज़ मिटते हैं। skills/rtps-bihar.md नियम।
- टेस्ट: tests/test_rtps.py (python 3.12)।
