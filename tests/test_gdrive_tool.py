import gdrive_tool as g
def setup(m):
    for k in ("RTOK","CID","CSEC"): m.setattr(g,k,"x")
def test_search_q(monkeypatch):
    setup(monkeypatch); seen={}
    monkeypatch.setattr(g,"_req",lambda me,u,**k:seen.update(k) or {"files":[]})
    g.search("o'neil"); assert "o\\'neil" in seen["params"]["q"]
def test_write_flow(monkeypatch):
    setup(monkeypatch); out=[];wrote=[]
    monkeypatch.setattr(g,"sheet_id",lambda r:"S"*30)
    monkeypatch.setattr(g,"read_sheet",lambda s,r="":("हिसाब",[]))
    monkeypatch.setattr(g,"append_row",lambda s,row:wrote.append(row))
    send=lambda c,t:out.append(t)
    assert g.handle(1,"/sheet लिखो हिसाब | पंक्ति: 06-12-2026, चाय, 20",send)
    assert not wrote and "अभी लिखा नहीं" in out[-1]
    assert g.handle(1,"हाँ",send) and wrote==[["06-12-2026","चाय","20"]]
def test_cancel(monkeypatch):
    setup(monkeypatch); g.PENDING[2]={"id":"a","title":"t","row":["x"]}
    monkeypatch.setattr(g,"append_row",lambda *a:1/0)
    assert g.handle(2,"नहीं",lambda c,t:None) and 2 not in g.PENDING
def test_sid():
    assert g.sheet_id("https://docs.google.com/spreadsheets/d/1AbCdEfGhIjKlMnOpQrStUvWxYz123/edit")=="1AbCdEfGhIjKlMnOpQrStUvWxYz123"
def test_no_secret(monkeypatch):
    monkeypatch.setattr(g,"RTOK","");out=[]
    assert g.handle(1,"/drive खोजो a",lambda c,t:out.append(t)) and "GWS_REFRESH_TOKEN" in out[0]
def test_other(): assert not g.handle(1,"कल 8 बजे याद दिलाना",None)
