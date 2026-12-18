"""Loopback-only local uploader. No cloud credentials or database writes."""
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from pathlib import Path
import os,threading,hashlib,json,re,subprocess,sys,queue,shutil
ROOT=Path(__file__).resolve().parent
CAT=json.loads((ROOT/'books.json').read_text(encoding='utf-8-sig'))
PORT=18742
HOST='127.0.0.1:'+str(PORT)
TASKS=queue.Queue();state={};lock=threading.Lock()
def process():
 while True:
    k=TASKS.get()
    try:
        state[k]='İşleniyor'
        subprocess.run([sys.executable,'-X','utf8',str(ROOT/'pipeline12.py'),k],check=True)
        from engine13 import finish
        finish([key for key in CAT if Path('result12',key,'review.json').exists()])
        state[k]='Tamamlandı'
    except Exception:state[k]='İşlem durdu. Yerel işlem günlüğünü kontrol edin.'
    finally:TASKS.task_done()
def names():
 return {k:{'title':'Milletlerarası Özel Hukuk' if k=='milletlerarasi' else bk['category'],'status':state.get(k,''),'summary':json.loads(f.read_text(encoding='utf8')) if f.exists() else None,'progress':json.loads(g.read_text(encoding='utf8')) if g.exists() else None} for k,bk in CAT.items() for f,g in [(Path('result13',k,'summary.json'),Path('jobs12',k+'.json'))] if k in state or f.exists()}
class Local(BaseHTTPRequestHandler):
 def check(self):
    return self.headers.get('Host')==HOST and self.headers.get('Origin','http://'+HOST)=='http://'+HOST and self.headers.get('Sec-Fetch-Site','none') in ('none','same-origin')
 def send(self,data,type='application/json',code=200):
    if isinstance(data,dict):data=json.dumps(data,ensure_ascii=False).encode()
    self.send_response(code);self.send_header('Content-Type',type+'; charset=utf-8')
    self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff')
    self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
    self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
 def do_GET(self):
    if self.headers.get('Host')!=HOST:return self.send_error(403)
    if self.path in ('/','/index.html'):return self.send((ROOT/'panel12.html').read_text(encoding='utf-8-sig').replace('PDF Engine 12','PDF Engine 13').encode(),'text/html')
    if not self.check():return self.send_error(403)
    if self.path=='/state':return self.send(names())
    m=re.fullmatch(r'/([a-z-]+)/(index\.html|records\.js|candidates\.json|sayfalar/[0-9]+\.png)',self.path)
    if not m or m[1] not in CAT:return self.send_error(404)
    f=Path('result12' if m[2].startswith('sayfalar/') else 'result13',m[1],m[2])
    if state.get(m[1])=='İşleniyor':return self.send_error(409)
    if not f.is_file():return self.send_error(404)
    self.send(f.read_bytes(),{'.js':'text/javascript','.html':'text/html','.json':'application/json','.png':'image/png'}[f.suffix])
 def do_POST(self):
    if not self.check() or self.path!='/book' or self.headers.get('X-Arena')!='12':return self.send_error(403)
    try:n=int(self.headers.get('Content-Length','0'))
    except ValueError:n=0
    if not 0<n<=450*1024*1024:return self.send_error(413)
    import tempfile
    tmp=tempfile.NamedTemporaryFile(dir='.',delete=False)
    t=Path(tmp.name)
    try:
        h=hashlib.sha256()
        with tmp:
            while n:
                b=self.rfile.read(min(n,1024*1024))
                if not b:return self.send_error(400)
                tmp.write(b);h.update(b);n-=len(b)
        k=next((k for k,v in CAT.items() if v['sha']==h.hexdigest()),None)
        if not k:return self.send({'error':'Bu PDF kayıtlı 13 baskıyla eşleşmedi. Otomatik aktarım yapılmadı.'},code=422)
        with lock:
            pdf=Path(k+'.pdf')
            if pdf.exists():
                if hashlib.sha256(pdf.read_bytes()).hexdigest()!=h.hexdigest():return self.send({'error':'Aynı adlı farklı PDF var. Üzerine yazılmadı.'},code=409)
            else:t.rename(pdf)
            if self.headers.get('X-Retry')!='1' and Path('result13',k,'summary.json').exists():return self.send({'book':k,'cached':True})
            if state.get(k) not in ('İşleniyor','Sırada'):
                state[k]='Sırada';TASKS.put(k)
        return self.send({'book':k})
    finally:t.unlink(missing_ok=True)
if __name__=='__main__':
    threading.Thread(target=process,daemon=True).start()
    with ThreadingHTTPServer(('127.0.0.1',PORT),Local) as server:
        print('http://'+HOST,flush=True);server.serve_forever()

