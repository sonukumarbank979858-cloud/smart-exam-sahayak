import academy_admin as a
def setup(m):
    m.setattr(a,"SECRET","x"); m.setattr(a,"_save",lambda:None); a.DRAFTS.update(loaded=True,items=[]); a.CONFIRM.clear()
def test_draft_only(monkeypatch):
    setup(monkeypatch); out=[]; calls=[]
    monkeypatch.setattr(a,"_db",lambda *x,**k:calls.append(x) or {})
    assert a.handle(1,"/academy note BA | इतिहास | अध्याय 1 | drive.google.com/file/d/abc123/view",lambda c,t:out.append(t))
    assert not calls and "अभी कुछ नहीं" in out[-1] and a.DRAFTS["items"][0]["data"]["url"].startswith("https://")
def test_publish_needs_exact_confirm(monkeypatch):
    setup(monkeypatch); out=[]; posts=[]
    def db(me,path,**k):
        if me=="POST": posts.append((path,k["json"])); return {"name":"K1"}
        if path=="subjects_v3": return {"s1":{"name":"इतिहास","courseId":"BA"}}
        return {}
    monkeypatch.setattr(a,"_db",db); send=lambda c,t:out.append(t)
    a.handle(1,"/academy note BA | इतिहास | अध्याय 1 | https://x.com/a.pdf",send)
    a.handle(1,"/academy publish 1",send); assert "हाँ प्रकाशित" in out[-1]
    a.handle(1,"हाँ",send); assert not posts      # सिर्फ़ 'हाँ' से कुछ नहीं
    a.handle(1,"हाँ छिपा के",send)
    assert posts[0][0]=="materials_v3" and posts[0][1]["published"] is False and posts[0][1]["subjectId"]=="s1"
    assert a.DRAFTS["items"]==[]
def test_notice_and_no(monkeypatch):
    setup(monkeypatch); out=[]; posts=[]
    monkeypatch.setattr(a,"_db",lambda me,p,**k:posts.append(p) or {"name":"N"})
    send=lambda c,t:out.append(t)
    a.handle(1,"/academy notice सभी | तिथि बदली | 15-12-2026 से",send)
    assert a.DRAFTS["items"][0]["data"]["target"]=="all"
    a.handle(1,"/academy publish 1",send); a.handle(1,"नहीं",send)
    assert not posts and len(a.DRAFTS["items"])==1
def test_unknown_subject_and_bad(monkeypatch):
    setup(monkeypatch); out=[]
    monkeypatch.setattr(a,"_db",lambda me,p,**k:{} )
    send=lambda c,t:out.append(t)
    a.handle(1,"/academy note XX | a | b | https://x.com/a",send); assert "नहीं समझा" in out[-1]
    a.handle(1,"/academy note BA | नया | b | https://x.com/a",send)
    a.handle(1,"/academy publish 1",send); a.handle(1,"हाँ प्रकाशित",send); assert "नहीं मिला" in out[-1]
def test_no_secret_and_other(monkeypatch):
    setup(monkeypatch); monkeypatch.setattr(a,"SECRET",""); monkeypatch.setattr(a,"SA_JSON",""); out=[]
    send=lambda c,t:out.append(t)
    a.handle(1,"/academy note BA | इ | b | https://x.com/a",send); a.handle(1,"/academy publish 1",send)
    assert "FIREBASE_DB_SECRET" in out[-1] and 1 not in a.CONFIRM
    assert not a.handle(1,"कल 8 बजे याद दिलाना",send)
