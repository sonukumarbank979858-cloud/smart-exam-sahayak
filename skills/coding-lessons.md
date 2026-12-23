keywords: code, कोड, coding, कोडिंग, program, python, पायथन, javascript, kotlin, android, bot, api, error, bug, script, website, html
# रोज़ के कोडिंग पाठ (हर दिन नया जुड़ता है)

## दिन 1 (सार): नेटवर्क कॉल में timeout, retry और status जाँच हमेशा रखो।

## दिन 2 (सार): फ़ॉर्म इनपुट हमेशा जाँचो (खाली/लंबाई/पैटर्न) और दिखाते समय textContent वापरो, innerHTML नहीं।

## दिन 3 (सार): Kotlin में `?.` null पर रुकता है और `?:` default देता है; `!!` से बचो।

## दिन 4 (सार): Telegram में 4096 अक्षर की सीमा है; जवाब को लाइन की सीमा पर काटकर टुकड़ों में भेजो।

## दिन 5 (सार): Actions में cron UTC में चलता है, concurrency से दोहरे run रोको, secrets कभी कोड में नहीं।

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

## दिन 7 (07-12-2026): Debugging — पहले गलती पढ़ो, फिर print से जाँचो
- Traceback को नीचे से ऊपर पढ़ो: आखिरी लाइन = गलती का प्रकार, उसके ऊपर = कौन सी फ़ाइल/लाइन।
- शक वाली जगह f"{x=}" से नाम और मान साथ छापो; छोटा-सा इनपुट बनाकर दोहराओ।
- जो मान कभी खाली हो सकता है, उसे पहले जाँचो।
```python
def avg(xs):
    assert xs, "सूची खाली है"
    return sum(xs)/len(xs)
print(avg([2,4]))   # 3.0
n = len([1,2]); print(f"{n=}")
```
- आम गलती: except: pass लिखकर गलती छिपा देना; हमेशा गलती का प्रकार पकड़ो और संदेश दिखाओ।


## दिन 8 (08-12-2026): Algorithms — binary search (क्रमबद्ध सूची में तेज़ खोज)
- सूची sorted हो तो बीच का मान देखो: छोटा हो तो दाएँ हिस्से में, बड़ा हो तो बाएँ में खोजो। हर बार आधी सूची कटती है (1000 में ~10 कदम)।
- सूची sorted न हो तो binary search गलत जवाब देगा; पहले sort() करो।
```python
def binary_search(a, x):
    lo, hi = 0, len(a) - 1
    while lo <= hi:
        mid = (lo + hi) // 2
        if a[mid] == x: return mid
        if a[mid] < x: lo = mid + 1
        else: hi = mid - 1
    return -1
roll = [101, 105, 110, 120, 134]
print(binary_search(roll, 120), binary_search(roll, 99))  # 3 -1
```
- आम गलती: while lo < hi लिखना या mid±1 भूलना — इससे अनंत लूप या आख़िरी तत्व छूट जाता है।

## दिन 9 (09-12-2026): API — JSON लेना और गलतियाँ सँभालना
- API से डेटा लेते समय timeout दो और HTTP error (404, 500) तथा network error अलग-अलग पकड़ो।
- जवाब हमेशा JSON मानकर सीधे मत चलाओ; पहले जाँचो कि "error" तो नहीं आया।
```python
import json, urllib.request, urllib.error
def get_json(url, timeout=10):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        return {"error": e.code}
    except (urllib.error.URLError, TimeoutError):
        return {"error": "network"}
```
- आम गलती: timeout न देना (bot हमेशा के लिए अटक सकता है) या key को URL/कोड में सीधे लिखकर public repo में डाल देना।

## दिन 10 (24-12-2026): Security — पासवर्ड hash करो, secrets कोड में नहीं
- पासवर्ड कभी सादा मत रखो; salt के साथ धीमा hash (pbkdf2/bcrypt) रखो। token/पासवर्ड की तुलना `hmac.compare_digest` से करो।
- API key/token हमेशा environment variable या GitHub Secrets में रखो; public repo में कभी नहीं।
```python
import hmac, hashlib, secrets
def hash_pw(pw, salt=None):
    salt = salt or secrets.token_hex(8)
    return salt, hashlib.pbkdf2_hmac("sha256", pw.encode(), salt.encode(), 100_000).hex()
def check(a, b):
    return hmac.compare_digest(a.encode(), b.encode())
```
- आम गलती: md5/sha1 से पासवर्ड hash करना, या key गलती से commit कर देना (commit इतिहास में रह जाती है — तुरंत key बदलो)।
