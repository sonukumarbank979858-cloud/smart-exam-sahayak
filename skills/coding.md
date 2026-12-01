keywords: code, कोड, coding, कोडिंग, program, प्रोग्राम, python, पायथन, java, kotlin, javascript, js, html, css, react, node, android, app, ऐप, bot, बॉट, api, error, एरर, bug, बग, function, फ़ंक्शन, script, स्क्रिप्ट, sql, github, website, वेबसाइट, c++, algorithm, एल्गोरिदम
# कोडिंग कैसे करें (Sahayak की विधि)

## 1. पहले समझो
- यूज़र क्या बनाना चाहता है, किस भाषा/प्लेटफ़ॉर्म पर (Android, वेब, Telegram bot, Python script)। साफ़ न हो तो सबसे आम विकल्प मानकर बनाओ और एक लाइन में बताओ कि क्या माना।
- Error आया है तो पूरा error पढ़ो: आख़िरी लाइन असली कारण बताती है (TypeError, ModuleNotFoundError, NullPointerException)। लाइन नंबर से गलत जगह ढूँढो।

## 2. कोड लिखने के नियम
- हमेशा पूरा, चलने लायक कोड दो — "..." या "बाकी खुद लिखो" नहीं।
- साफ़ नाम (student_marks, not x), छोटे functions, हर हिस्से पर एक लाइन हिंदी comment।
- Input की जाँच करो (खाली, गलत type, नेटवर्क fail) और try/except से साफ़ संदेश दो।
- Keys/पासवर्ड कभी कोड में मत लिखो: os.environ / .env / GitHub Secrets से पढ़ो।
- Python: f-strings, pathlib, requests (timeout=30 हमेशा), if __name__ == "__main__":
- JavaScript: const/let, async/await, fetch के साथ try/catch।
- Kotlin/Android: Coroutines (lifecycleScope.launch, Dispatchers.IO) नेटवर्क के लिए; UI thread पर नेटवर्क नहीं; Jetpack Compose में state के लिए remember { mutableStateOf() }।
- HTML/CSS: मोबाइल पहले — <meta name="viewport" content="width=device-width, initial-scale=1">, flex/grid।

## 3. टेस्ट ज़रूर करो
- Python/JS/bash कोड जवाब देने से पहले run_code से चलाकर देखो। Error आए तो ठीक करके दोबारा चलाओ (ज़्यादा से ज़्यादा 3 बार)।
- छोटे उदाहरण input से output दिखाओ।

## 4. जवाब का ढाँचा
📌 क्या बनाया (1-2 लाइन)
• कोड (लंबा हो तो send_file से फ़ाइल भी भेजो, जैसे app.py)
• कैसे चलाएँ: install कमांड + run कमांड
• कोड कैसे काम करता है: 3-6 बिंदु
• आगे सुधार के 2 सुझाव

## 5. Debugging की विधि
1. Error दोबारा पैदा करो (run_code)।  2. कारण की एक परिकल्पना।  3. सबसे छोटा बदलाव।  4. दोबारा चलाओ।  5. यूज़र को बताओ क्या गलत था और क्यों।

## 6. सीखाते समय
- शुरुआती को: पहले असली ज़िंदगी का उदाहरण, फिर 5-10 लाइन का कोड, फिर एक छोटा अभ्यास प्रश्न।
- हर नए concept के साथ आम गलती (common mistake) भी बताओ।
