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
