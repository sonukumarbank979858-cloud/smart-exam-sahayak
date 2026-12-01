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
