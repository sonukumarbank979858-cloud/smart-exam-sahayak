keywords: code, कोड, coding, कोडिंग, program, python, पायथन, javascript, kotlin, android, bot, api, error, bug, script, website, html
# रोज़ के कोडिंग पाठ (हर दिन नया जुड़ता है)

## दिन 1 (01-12-2026): नेटवर्क कॉल जो टूटे नहीं
- हर requests.get/post में timeout=30 दो, वरना प्रोग्राम हमेशा के लिए अटक सकता है।
- अस्थायी गलती (429, 500, 502, 503, timeout) पर 2-3 बार retry करो, हर बार इंतज़ार दोगुना (1s, 2s, 4s)।
- r.raise_for_status() से HTTP error पकड़ो; JSON पढ़ने से पहले जाँचो कि जवाब JSON ही है।
```python
import time, requests
def get_json(url, tries=3, **kw):
    for i in range(tries):
        try:
            r = requests.get(url, timeout=30, **kw)
            if r.status_code in (429, 500, 502, 503):
                raise RuntimeError(f"HTTP {r.status_code}")
            r.raise_for_status()
            return r.json()
        except Exception as e:
            if i == tries - 1: raise
            time.sleep(2 ** i)
```
- आम गलती: except: pass — इससे असली error छिप जाता है; कम से कम print(e) करो।

## दिन 2 (02-12-2026): JavaScript/HTML — फ़ॉर्म इनपुट की जाँच और सुरक्षित दिखाना
- Submit से पहले हर field जाँचो: खाली, लंबाई, पैटर्न (regex), संख्या की सीमा। सारी गलतियाँ एक साथ दिखाओ, एक-एक करके नहीं।
- जाँच का logic अलग function में रखो (DOM से अलग), ताकि node में भी test हो सके।
- यूज़र का लिखा टेक्स्ट पेज पर दिखाना हो तो el.textContent = text लिखो, innerHTML नहीं (XSS से बचाव)।
```javascript
function checkForm(d) {
  const errors = [];
  if (!d.name || d.name.trim().length < 2) errors.push("नाम कम से कम 2 अक्षर");
  if (!/^[6-9]\d{9}$/.test(d.mobile || "")) errors.push("मोबाइल 10 अंक, 6-9 से शुरू");
  const age = Number(d.age);
  if (!Number.isInteger(age) || age < 14 || age > 40) errors.push("उम्र 14-40");
  return errors;
}
// form.onsubmit = e => { e.preventDefault(); const err = checkForm(Object.fromEntries(new FormData(form)));
//   msg.textContent = err.length ? err.join(", ") : "सब सही ✅"; };
```
- आम गलती: input का value हमेशा string होता है — "21" > "3" false देता है; पहले Number() करो। और e.preventDefault() भूलने पर पेज reload हो जाता है।

## दिन 3 (03-12-2026): Kotlin/Android — null safety (?. और ?:)
- Kotlin में सामान्य type null नहीं हो सकता; null चाहिए तो `String?` लिखो। इससे NullPointerException compile-time पर ही पकड़ में आता है।
- `?.` null हो तो आगे नहीं बढ़ता, `?:` (elvis) null पर default देता है।
```kotlin
fun main() {
    val naam: String? = null
    println(naam?.length ?: 0)          // 0
    val shahar: String? = "Patna"
    println(shahar?.uppercase() ?: "NA") // PATNA
}
```
- Android में EditText का text/intent extras अक्सर null आते हैं — `?: ""` से default दो।
- आम गलती: `!!` हर जगह लगाना — null पर app crash हो जाता है। `?.`, `?:` या `if (x != null)` इस्तेमाल करो।

## दिन 4 (04-12-2026): Telegram bot — लंबा जवाब टुकड़ों में भेजना
- Telegram एक संदेश में अधिकतम 4096 अक्षर लेता है; ज़्यादा भेजोगे तो sendMessage error देगा।
- जवाब को लाइन की सीमा पर काटो (शब्द/लाइन बीच में न टूटे) और हर टुकड़ा अलग भेजो।
```python
def split_msg(text, limit=4096):
    parts = []
    while len(text) > limit:
        cut = text.rfind("\n", 0, limit)
        if cut <= 0: cut = limit
        parts.append(text[:cut]); text = text[cut:].lstrip("\n")
    if text: parts.append(text)
    return parts
```
- आम गलती: text[:4096] से सीधे काटना — बाकी जवाब खो जाता है; और Markdown/HTML tag बीच में कटे तो parse error आता है।

## दिन 5 (05-12-2026): GitHub Actions — cron, concurrency और secrets
- `on: schedule: - cron: "30 23 * * *"` UTC में चलता है। भारत (IST) = UTC+5:30, इसलिए यह रोज़ सुबह 5:00 IST है।
- `concurrency: {group: bot, cancel-in-progress: false}` से एक ही समय में दो run नहीं चलते (bot दो बार शुरू होने से बचता है)।
- Token/key हमेशा `${{ secrets.NAME }}` से लो; repo public हो तो कोड या लॉग में कभी मत लिखो।
```yaml
on:
  schedule:
    - cron: "30 23 * * *"
  workflow_dispatch:
concurrency:
  group: bot
  cancel-in-progress: false
```
- आम गलती: cron को IST मान लेना (वह UTC है), और secret को `echo` करके लॉग में छाप देना।

## दिन 6 (06-12-2026): SQL — सुरक्षित query (?) और GROUP BY
- यूज़र का टेक्स्ट कभी f-string से query में मत जोड़ो (SQL injection); `?` placeholder और tuple दो, driver खुद सुरक्षित कर देता है।
- GROUP BY से गिनती/जोड़ निकलता है: COUNT(*), SUM(col); ORDER BY 2 DESC यानी दूसरे कॉलम से बड़ा पहले।
```python
import sqlite3
db = sqlite3.connect(":memory:")
db.execute("create table forms(id integer primary key, naam text, ras text, rakam int)")
db.executemany("insert into forms(naam,ras,rakam) values(?,?,?)", [("Ravi","RTPS",40),("Sita","RTPS",40),("Amit","PAN",107)])
x = "RTPS' OR '1'='1"
print(db.execute("select naam from forms where ras=?", (x,)).fetchall())  # [] — हमला बेकार
print(db.execute("select ras,count(*),sum(rakam) from forms group by ras order by 2 desc").fetchall())
# [('RTPS', 2, 80), ('PAN', 1, 107)]
```
- आम गलती: f"... where ras='{x}'" लिखना — पूरा डेटा लीक/डिलीट हो सकता है। और db.commit() भूलने पर बदलाव सेव नहीं होता।
