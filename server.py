from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
import threading
import economy as e
import sqlite3, json, time, secrets, hashlib, hmac, re, os, math
from pathlib import Path
os.chdir(Path(__file__).parent)
attempts = {}
lock = threading.Lock()
def db():
 c=sqlite3.connect('players.sqlite3'); c.row_factory=sqlite3.Row; return c
with db() as c:
 c.executescript('CREATE TABLE IF NOT EXISTS players(name TEXT PRIMARY KEY COLLATE NOCASE, salt TEXT, password TEXT, worth REAL DEFAULT 10000, positions TEXT DEFAULT "[]", seen REAL DEFAULT 0); CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, name TEXT, expires REAL);')
with db() as c:
 c.execute("CREATE TABLE IF NOT EXISTS portfolios(name TEXT PRIMARY KEY COLLATE NOCASE, state TEXT NOT NULL)")
def load(c,name):
 r=c.execute("SELECT state FROM portfolios WHERE name=?",(name,)).fetchone();return json.loads(r[0]) if r else e.fresh()
def store(c,name,s):
 c.execute("INSERT OR REPLACE INTO portfolios VALUES(?,?)",(name,json.dumps(s,allow_nan=False)))
def digest(p,s): return hashlib.scrypt(p.encode(),salt=bytes.fromhex(s),n=16384,r=8,p=1).hex()
class Handler(SimpleHTTPRequestHandler):
 def reply(self,j,status=200):
  b=json.dumps(j,allow_nan=False).encode(); self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
 def do_GET(self):
  if self.path=='/api/players':
   with db() as c: rows=c.execute('SELECT name,worth,positions,seen FROM players ORDER BY worth DESC LIMIT 200').fetchall()
   return self.reply([dict(name=r['name'],worth=r['worth'],positions=json.loads(r['positions']),online=time.time()-r['seen']<45) for r in rows])
  if self.path.split('?')[0] not in ('/','/index.html','/game.js','/online.js'): return self.send_error(404)
  super().do_GET()
 def do_POST(self):
  try:
   n=int(self.headers.get('Content-Length','0')); assert 0<n<100000
   d=json.loads(self.rfile.read(n)); now=time.time()
   with db() as c:
    if self.path in ('/api/account','/api/register','/api/login'):
     with lock:
      key=self.client_address[0]; recent=[t for t in attempts.get(key,[]) if now-t<60]
      if len(recent)>=12:return self.reply({'error':'Too many attempts; retry in a minute'},429)
      attempts[key]=recent+[now]
     name=d['name'].strip();p=d['password'];assert re.fullmatch('[A-Za-z0-9_]{3,24}',name) and 8<=len(p)<=128
     r=c.execute('SELECT * FROM players WHERE name=?',(name,)).fetchone()
     if r:
      if self.path=='/api/register':return self.reply({'error':'Username already taken'},409)
      if not hmac.compare_digest(digest(p,r['salt']),r['password']): return self.reply({'error':'Incorrect password'},401)
      name=r['name']
     else:
      if self.path=='/api/login':return self.reply({'error':'Account not found'},401)
      salt=secrets.token_hex(16);c.execute('INSERT INTO players(name,salt,password) VALUES(?,?,?)',(name,salt,digest(p,salt)))
     token=secrets.token_urlsafe(32);c.execute('INSERT INTO sessions VALUES(?,?,?)',(token,name,now+86400*30));c.commit();return self.reply({'token':token,'name':name})
    token=self.headers.get('Authorization','').removeprefix('Bearer ');r=c.execute('SELECT name FROM sessions WHERE token=? AND expires>?',(token,now)).fetchone()
    if not r:return self.reply({'error':'Sign in again'},401)
    if self.path=='/api/session':return self.reply({'name':r['name']})
    if self.path=='/api/logout':
     c.execute('DELETE FROM sessions WHERE token=?',(token,));c.execute('UPDATE players SET seen=0 WHERE name=?',(r['name'],));return self.reply({'ok':True})
    if self.path not in ('/api/state','/api/action','/api/presence'):return self.reply({'error':'Not found'},404)
    c.execute('BEGIN IMMEDIATE');name=r['name'];state=load(c,name);prices=e.prices(now);e.advance(state,prices)
    if self.path=='/api/action':e.act(state,d,prices,now)
    store(c,name,state);w,pos=e.profile(state,prices);c.execute('UPDATE players SET worth=?,positions=?,seen=? WHERE name=?',(w,json.dumps(pos),now,name));c.commit();public=json.loads(json.dumps(state));h=public.get('hand');
    if h and not h['done']:h['d']=h['d'][:1]
    return self.reply({'state':public,'prices':prices,'time':int(now)})
  except ValueError as ex:return self.reply({'error':str(ex)},400)
  except Exception:return self.reply({'error':'Invalid request'},400)
if __name__=='__main__': ThreadingHTTPServer(('0.0.0.0',int(os.environ.get('PORT',8000))),Handler).serve_forever()
