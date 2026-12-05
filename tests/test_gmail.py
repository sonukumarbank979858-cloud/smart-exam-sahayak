import base64, gmail_tool as g
def b(s): return base64.urlsafe_b64encode(s.encode()).decode()
def test_body():
    p={"mimeType":"multipart/alternative","parts":[{"mimeType":"text/html","body":{"data":b("<p>Hi <b>x</b></p><script>1</script>")}}]}
    assert g._body_text(p).split()==["Hi","x"]
def test_draft_flow(monkeypatch):
    monkeypatch.setattr(g,"RTOK","x");monkeypatch.setattr(g,"CID","x");monkeypatch.setattr(g,"CSEC","x")
    out=[];saved=[]
    monkeypatch.setattr(g,"create_draft",lambda t,s,bd:saved.append((t,s,bd)) or "d1")
    send=lambda c,t:out.append(t)
    assert g.handle(1,"/mail draft a@b.com | छुट्टी | दो दिन की छुट्टी चाहिए",send,lambda p:"नमस्कार\nबॉडी")
    assert not saved and "भेजा नहीं" in out[-1]
    assert g.handle(1,"हाँ",send,None) and saved[0][0]=="a@b.com"
def test_no_secret(monkeypatch):
    monkeypatch.setattr(g,"RTOK","");out=[]
    assert g.handle(1,"/mail unread",lambda c,t:out.append(t),None) and "GMAIL_REFRESH_TOKEN" in out[0]
def test_other(): assert not g.handle(1,"कल 8 बजे याद दिलाना",None,None)
def test_summ(): assert "📭" in g.summarize([],None)
