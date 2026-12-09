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

दिन 5 (02-12-2026): काम 5 फ़ोटो पढ़ना — पूरा
- नया photoread.py: फ़ोटो + caption से तीन काम — 'हल करो' (सवाल हूबहू + कदम-दर-कदम हल), 'पढ़ो/ocr' (हिंदी+English text, अस्पष्ट = [अस्पष्ट]), 'mcq बनाओ' (5 MCQ)।
- फ़ोटो बड़ी हो तो छोटी + EXIF सीधा, धुँधली हो तो चेतावनी; bot.py में caption पहचान + HELP; skills/photo-reading.md नियम; tests/test_photoread.py।

दिन 6 (03-12-2026): काम 6 वीडियो सुधार — पूरा
- thumb.py: बड़ा साफ़ हिंदी शीर्षक (गहरी परत), विषय/सेमेस्टर/पेपर-कोड बैज, 1280×720, 2 MB से कम। नया vidmeta.py: सारांश (तारीख़/क़ीमत/लिंक वाले वाक्य हटते हैं), टॉपिक सूची, चैनल लाइन, हैशटैग।
- अध्याय pipeline के असली स्लाइड-समय से (0:00, ≥3, हर एक ≥10 सेकंड); विवरण में जुड़ते हैं, youtube.py में कटते नहीं; हाथ वाले और ऑटोपायलट दोनों अपलोड में।
- नया /vidinfo (आख़िरी वीडियो का विवरण + अध्याय + थंबनेल, सिर्फ़ दिखाना); skills/video-improve.md; tests/test_video_improve.py।

दिन 7 (03-12-2026): काम 7 YouTube upload — पूरा (पहले ही autopilot/youtube.py में बन चुका)

दिन 8 (03-12-2026): काम 8 mock test quiz — पूरा
- नया quiz.py: '/quiz हिंदी साहित्य 10' पर AI से हिंदी MCQ (अधिकतम 20), Telegram quiz poll (type=quiz, सही विकल्प, हिंदी व्याख्या) एक-एक करके।
- जवाब poll_answer से गिने जाते हैं; अंत में स्कोर कार्ड (सही/ग़लत, प्रतिशत, ग़लत प्रश्नों के सही उत्तर)। '/quiz video' पिछले वीडियो के MCQ से।
- Telegram सीमाएँ (प्रश्न 300, विकल्प 100, व्याख्या 200) Python में; स्थिति/इतिहास Drive quiz_state.json में, '/quiz score'। skills/quiz.md, tests/test_quiz.py।

दिन 9 (03-12-2026): काम 9 रिमाइंडर — पूरा
- reminders.py अब Drive (reminders.json) पर भी सहेजता है; शुरू होते ही Drive की नई कॉपी ली जाती है, छूटे रिमाइंडर '(देर से)' लिखकर जाते हैं।
- 'याद दिलाना' वाक्य के बीच/अंत में भी समझा जाता है (कल 8 बजे याद दिलाना पढ़ाई, 30 मिनट बाद याद दिलाना); सवाल वाले संदेश नहीं।
- '/remind list' और '/remind delete N'; HELP अपडेट; skills/reminders.md, tests/test_reminders.py।

दिन 10 (03-12-2026): अतिरिक्त — विषय के अनुसार स्लाइड थीम — पूरा
- नया slidethemes.py: 8 थीम (मूल चैनल शैली, हिंदी साहित्य, इतिहास, राजनीति विज्ञान, अर्थशास्त्र, गणित/रीज़निंग ब्लैकबोर्ड, विज्ञान/भूगोल, क्लासिक); विषय शीर्षक/टॉपिक/स्क्रिप्ट के शब्दों से, न मिले तो AI से।
- academy.py हर स्लाइड (परिचय, भाग, अर्थ, प्रश्न, विकल्प, सही उत्तर, व्याख्या, अंत) थीम से बनाता है; मूल शैली चैनल के असली वीडियो (संख्या पद्धति) जैसी; थंबनेल के रंग भी थीम से; अध्याय-समय वैसे ही।
- /theme (स्थिति, list, auto, गणित…), /theme demo · थीम नमूना = हर थीम का छोटा नमूना वीडियो bot खुद बनाकर भेजता है; skills/slide-themes.md, tests/test_slidethemes.py। (14 दिन की सूची का काम 10 Gmail अभी बाक़ी है।)

दिन 10 (03-12-2026, अतिरिक्त 2): प्रश्न के अनुसार दाएँ तस्वीर — सभी 8 थीम में — पूरा
- media.slide_image(): हर प्रश्न का विषय (image_prompt/AI/प्रश्न के शब्द) → AI तस्वीर → Wikipedia → Commons → Openverse → हिंदी Wikipedia; cache data/img_cache; कुछ न मिले तो थीम-चिह्न (पहले सादा नीला डिब्बा आ सकता था)।
- timeout छोटे (AI 30 से., बाक़ी 10 से.), pollinations 3→2 कोशिश, लंबा इंतज़ार हटा; तस्वीर की गड़बड़ी से वीडियो नहीं रुकता।
- Shorts (9:16) में भी हर प्रश्न की तस्वीर ऊपर-दाएँ + वही 8 थीम; /theme list · /theme demo में नमूना प्रश्न की असली तस्वीर।
- skills/slide-themes.md, tests/test_theme_images.py (15 टेस्ट)।

दिन 10 (03-12-2026, अतिरिक्त 3): सही तस्वीर (उत्तर से) + high-res + चलती तस्वीर — पूरा
- नया imgfind.py: खोज सही *उत्तर* से (AI → असली English Wikipedia नाम; बिना AI: हिंदी Wikipedia → English लिंक → Wikidata);
  प्रश्न-दृश्य = विषय की तस्वीर (उत्तर न खुले), "सही उत्तर" पर तस्वीर बदलकर उत्तर की तस्वीर; संख्या/अमूर्त उत्तर पर विषय की।
- स्रोत: Wikipedia लेख-फ़ोटो → Commons → हिंदी Wikipedia → Openverse → आख़िर में AI-चित्र; <600px, SVG/लोगो/नक्शा/झंडा/annotated,
  कम-रंग ग्राफ़िक अस्वीकार (गणित में आरेख ठीक); vision हो तो जाँच; LANCZOS 1024px, upscale नहीं, हल्का sharpen; cache v2 (+.json)।
- Ken Burns: 16:9 (सभी 8 थीम) और Shorts में तस्वीर के अंदर धीमा ज़ूम/पैन + दृश्य-शुरुआत पर fade, पाठ स्थिर; PIC_ANIM=0 से बंद।
- 12 हिंदी प्रश्न (राष्ट्रीय पशु, ताजमहल, संसद, RBI, त्रिभुज, गंगा, हृदय, गोदान, प्रकाश संश्लेषण, कोणार्क, हिमालय, अशोक) पर असली
  नेटवर्क से जाँच; tests/test_image_find.py (20 टेस्ट), skills/slide-themes.md में "सही तस्वीर कैसे ढूँढें" सीख।

दिन 11 (05-12-2026): काम 10 Gmail — पूरा
- नया gmail_tool.py: /mail (unread का हिंदी सार), /mail खोजो <Gmail query>, /mail draft to | विषय | निर्देश → पहले दिखाता है, 'हाँ' पर ही Drafts में रखता है; मेल कभी भेजी नहीं जाती।
- मेल-सामग्री में छिपे निर्देश नहीं माने जाते, OTP/पासवर्ड/कार्ड सार में नहीं। Secrets: GMAIL_CLIENT_ID/SECRET/REFRESH_TOKEN (bot.yml env में जुड़े); न हों तो सेटअप-संदेश। skills/gmail.md, tests/test_gmail.py।

दिन 12 (06-12-2026): काम 11 Drive/Sheets — पूरा
- नया gdrive_tool.py: /drive खोजो <शब्द> (फ़ाइल खोज, link सहित), /sheet पढ़ो <नाम/link> [रेंज], /sheet नई नाम | header, /sheet लिखो <नाम/link> | पंक्ति: ... → पहले दिखाकर 'हाँ' पर ही नीचे नई पंक्ति (append, overwrite नहीं); Drive में कुछ मिटता/बदलता नहीं।
- Secrets: GWS_CLIENT_ID/SECRET/REFRESH_TOKEN (scopes drive.readonly + spreadsheets; bot.yml env में जुड़े); न हों तो GDRIVE_* आज़माता है, वरना सेटअप-संदेश। skills/drive-sheets.md, tests/test_gdrive_tool.py।

दिन 13 (07-12-2026): काम 12 Academy app (Firebase) — पूरा
- नया academy_admin.py: /academy note|test|notice ... से पहले सिर्फ़ ड्राफ़्ट (Drive academy_drafts.json); /academy publish N के बाद "हाँ प्रकाशित" (Live) या "हाँ छिपा के" (Hidden) लिखने पर ही Realtime DB (materials_v3 / announcements_v3) में नई प्रविष्टि — admin पैनल जैसा schema।
- subject app में पहले से हो तभी (नया नहीं बनता), duplicate link नहीं, कुछ मिटता/बदलता नहीं; /academy subjects BA। Secrets: FIREBASE_DB_SECRET या FIREBASE_SA_JSON (bot.yml env + google-auth)। skills/academy-app.md, tests/test_academy_admin.py।

दिन 14 (08-12-2026): काम 13 ख़ुद को सुधारना — पूरा
- नया selfheal.py: हर error पर traceback पढ़कर हिंदी में कारण + सुझाव (13 जाने-पहचाने पैटर्न, वरना AI), token/secret '***' करके; सीख Drive lessons.json में, दोहराने पर सिर्फ़ गिनती।
- bot.py के except में जुड़ा; /lessons से सूची; agent.skills_for() में हाल की सीख जुड़ती है (10 मिनट cache)। skills/self-heal.md, tests/test_selfheal.py (5 टेस्ट)। (काम 14 आवाज़ बाक़ी है।)
