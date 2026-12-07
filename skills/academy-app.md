keywords: academy, एकेडमी, अकादमी, app में नोट्स, app में टेस्ट, सूचना डालो, notification, firebase, ड्राफ़्ट, publish
# Smart Exam Academy app — Sahayak के नियम (काम 12)

## Command
- /academy note BA | इतिहास | अध्याय 1 नोट्स | https://drive.google.com/file/d/.../view | [chapter नाम]
- /academy test 12th | गणित | मॉक टेस्ट 1 | link
- /academy notice BA | शीर्षक | संदेश | [link] (course की जगह 'सभी')
- /academy drafts · /academy discard N · /academy subjects BA · /academy publish N

## नियम (कड़े)
- कुछ भी अपने-आप publish नहीं। पहले ड्राफ़्ट (Drive academy_drafts.json), फिर /academy publish N, फिर यूज़र को "हाँ प्रकाशित" (Live) या "हाँ छिपा के" (Hidden) लिखना पड़ता है। सिर्फ़ 'हाँ' काफ़ी नहीं।
- सिर्फ़ OWNER। सिर्फ़ नई प्रविष्टि (materials_v3, announcements_v3); कुछ मिटाना/बदलना/ student, payment, enrollment, app_config को छूना नहीं।
- subject app में पहले से होना चाहिए (नया नहीं बनता); न मिले तो /academy subjects दिखाओ। वही link उसी subject में दोबारा नहीं।
- link http(s) ही; Drive file link /view रूप में साफ़ होता है।
- पैसे/भुगतान/पासवर्ड की कोई सूचना या सामग्री मत डालो; Premium (paid) section में bot नहीं लिखता।
- push notification (FCM) bot नहीं भेजता — सूचना app के Notice/Home banner में दिखती है।

## Secrets
FIREBASE_DB_SECRET या FIREBASE_SA_JSON (service account JSON); bot.yml env में जुड़े हैं। न हों तो ड्राफ़्ट बनते हैं, publish पर सेटअप-संदेश।
