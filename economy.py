import json, math, time, random, secrets
from pathlib import Path
ASSETS=json.loads(Path(__file__).with_name('assets.json').read_text())
def fresh():
 return dict(cash=10000,bank=0,month=0,job=0,hold={},basis={},realized={},shorts={},shortReal={},orders=[],fills=[],log=[],hand=None,casino=0,bankInterest=0,bills=0,nextWork=0)
def prices(now):
 t=int(now); return [max(.000001,a[2]*math.exp(a[3]*(8*math.sin(t/97+i*2)+3*math.sin(t/13+i)+math.sin(t/3+i)))) for i,a in enumerate(ASSETS)]
def rnd(n): return round(n,2)
def fee(n): return max(.01,rnd(n*.001))
def reserve(s): return sum(h['collateral'] for h in s['shorts'].values())+sum(o['reserve'] for o in s['orders'])
def available(s): return s['cash']-reserve(s)
def check(v,msg='Invalid or unaffordable transaction'):
 if not v: raise ValueError(msg)
def number(v):
 v=float(v);check(math.isfinite(v) and 0<v<=1e10);return v
def tx(s,n,label):
 s['cash']=rnd(s['cash']+n);s['log'].insert(0,[label,n,s['cash']]);s['log']=s['log'][:100]
def trade(s,i,side,q,p):
 k=str(i);g=rnd(q*p);f=fee(g);old=s['hold'].get(k,0);b=s['basis'].get(k,0);check(g>0 and side in (-1,1));delta=-g-f if side==1 else g-f
 check((side==1 and -delta<=available(s)+1e-8) or (side==-1 and delta>=0 and q<=old-sum(o['q'] for o in s['orders'] if o['i']==i and o['side']==-1)+1e-10));removed=b*min(1,q/old) if side==-1 else 0;tx(s,delta,('Buy ' if side==1 else 'Sell ')+ASSETS[i][0]);s['hold'][k]=max(0,old+side*q);s['basis'][k]=b+g+f if side==1 else max(0,b-removed)
 if side==-1:s['realized'][k]=s['realized'].get(k,0)+delta-removed
 s['fills'].insert(0,dict(i=i,side=side,q=q,p=p,time=int(time.time()),fee=f,pnl=delta-removed if side==-1 else None));s['fills']=s['fills'][:100]
def advance(s,p):
 for k,h in list(s['shorts'].items()):
  loss=rnd(h['q']*p[int(k)]-h['proceeds']+fee(h['q']*p[int(k)]))
  if loss>=h['collateral']*.9:
   del s['shorts'][k]; debit=min(loss,max(0,available(s)));tx(s,-debit,'Short liquidation');s['shortReal'][k]=s['shortReal'].get(k,0)-debit-h['fees']
 for o in list(s['orders']):
  v=p[o['i']]; ready=v<=o['limit'] if o['kind']=='stop' or o['side']==1 else v>=o['limit']
  if ready:
   s['orders'].remove(o)
   try:trade(s,o['i'],o['side'],o['q'],v)
   except ValueError:pass
 def dummy():pass
def act(s,d,p,now):
 a=d.get('action'); result={}
 if a in ('trade','short'):
  i=int(d['i']);check(0<=i<len(p));k=str(i);q=number(d['q']);v=p[i];g=rnd(q*v);f=fee(g);check(g>0)
  if a=='trade':
   side=int(d['side']);kind=d.get('kind','market');check(side in (-1,1) and kind in ('market','limit','stop'))
   if kind=='market':trade(s,i,side,q,v)
   else:
    limit=number(d['limit']);r=rnd(q*limit)+fee(q*limit) if side==1 else 0;check(not(kind=='stop' and side==1) and len(s['orders'])<100 and r<=available(s) and (side==1 or q<=s['hold'].get(k,0)-sum(o['q'] for o in s['orders'] if o['i']==i and o['side']==-1)));s['orders'].append(dict(id=secrets.randbelow(10**12),i=i,side=side,q=q,limit=limit,kind=kind,reserve=r));advance(s,p)
  else:
   h=s['shorts'].get(k,dict(q=0,proceeds=0,collateral=0,fees=0))
   if d['open']:
    check(g+f<=available(s));tx(s,-f,'Short entry fee');s['shorts'][k]=dict(q=h['q']+q,proceeds=h['proceeds']+g,collateral=h['collateral']+g,fees=h['fees']+f)
   else:
    check(q<=h['q'] and h['q']>0);ratio=q/h['q'];delta=rnd(h['proceeds']*ratio-g-f);check(delta>=-available(s)-h['collateral']*ratio);tx(s,delta,'Cover short');s['shortReal'][k]=s['shortReal'].get(k,0)+delta-h['fees']*ratio
    if ratio>=.999999999:del s['shorts'][k]
    else:s['shorts'][k]={x:y*(1-ratio) for x,y in h.items()}
 elif a=='cancel':s['orders']=[o for o in s['orders'] if o['id']!=d['id']]
 elif a=='bank':
  n=rnd(number(d['amount']));direction=int(d['dir']);check(n>0 and direction in (-1,1) and n<=(available(s) if direction==1 else s['bank']));tx(s,-direction*n,'Savings transfer');s['bank']=rnd(s['bank']+direction*n)
 elif a=='job':
  j=int(d['job']);check(0<=j<=3);s['job']=j
 elif a in ('month','bills'):
  if a=='month':
   check(now*1000>=s['nextWork'],'Wait for next month');s['nextWork']=int(now*1000)+120000;s['month']+=1;tx(s,[0,1750,1900,2000][s['job']],'Monthly wages');s['bills']+=1650;n=rnd(s['bank']*(1.025**(1/12)-1));s['bank']+=n;s['bankInterest']+=n
  n=min(s['bills'],max(0,available(s)));tx(s,-n,'Living expenses');s['bills']=rnd(s['bills']-n)
 elif a=='roulette':
  bets=d['bets'];check(isinstance(bets,dict) and 0<len(bets)<=40);clean={}
  for k,v in bets.items():
   check(k in ('red','black','green') or k in ['n'+str(i) for i in range(37)]);n=rnd(number(v));check(n>=.01);clean[k]=n
  stake=rnd(sum(clean.values()));check(stake<=min(10000,available(s)));r=secrets.randbelow(37);reds={1,3,5,7,9,12,14,16,18,19,21,23,25,27,30,32,34,36};color='green' if r==0 else 'red' if r in reds else 'black';pay=rnd(36*clean.get('n'+str(r),0)+(36 if r==0 else 2)*clean.get(color,0));tx(s,-stake,'Roulette wager');tx(s,pay,'Roulette payout');s['casino']=rnd(s['casino']+pay-stake);s['roll']=dict(number=r,stake=stake,payout=pay)
 elif a.startswith('bj_'): blackjack(s,a,d)
 else:check(False,'Unsupported action')
 return result
def profile(s,p):
 pos=[dict(symbol=ASSETS[int(k)][0],side='Long',quantity=q,value=q*p[int(k)]) for k,q in s['hold'].items() if q>0]+[dict(symbol=ASSETS[int(k)][0],side='Short',quantity=h['q'],value=h['q']*p[int(k)]) for k,h in s['shorts'].items()];w=s['cash']+s['bank']-s['bills']+sum(q*p[int(k)] for k,q in s['hold'].items())+sum(h['proceeds']-h['q']*p[int(k)] for k,h in s['shorts'].items());return w,pos


def card():return secrets.randbelow(13)+1
def total(cards):
 n=sum(min(c,10) for c in cards);return n+10 if 1 in cards and n<=11 else n
def blackjack(s,a,d):
 h=s['hand']
 if a=='bj_deal':
  check(not h or h['done']);n=rnd(number(d['bet']));check(1<=n<=1000 and n<=available(s));tx(s,-n,'Blackjack wager');h=dict(bet=n,d=[card(),card()],hands=[dict(p=[card(),card()],bet=n,stood=False)],active=0,done=False);s['hand']=h
  if total(h['hands'][0]['p'])==21 or total(h['d'])==21:
   p=total(h['hands'][0]['p']);v=total(h['d']);finish(s,h,[1 if p==v else 2.5 if p==21 else 0])
  return
 check(h and not h['done']);x=h['hands'][h['active']];check(not x['stood']);p=x['p']
 if a=='bj_split':
  check(len(h['hands'])==1 and len(p)==2 and p[0]==p[1] and x['bet']<=available(s));tx(s,-x['bet'],'Split wager');h['hands']=[dict(p=[c,card()],bet=x['bet'],stood=c==1) for c in p]
 elif a=='bj_double':
  check(len(p)==2 and x['bet']<=available(s));tx(s,-x['bet'],'Double wager');x['bet']*=2;p.append(card());x['stood']=True
 elif a=='bj_hit':p.append(card());x['stood']=total(p)>=21
 elif a=='bj_stand':x['stood']=True
 else:check(False)
 for i,x in enumerate(h['hands']):
  if not x['stood'] and total(x['p'])<21:h['active']=i;return
 while total(h['d'])<17:h['d'].append(card())
 v=total(h['d']);finish(s,h,[0 if total(x['p'])>21 else 2 if v>21 or total(x['p'])>v else 1 if total(x['p'])==v else 0 for x in h['hands']])
def finish(s,h,mults):
 h['done']=True
 for x,m in zip(h['hands'],mults):
  x['result']={0:'Loss',1:'Push',2:'Win',2.5:'Blackjack'}[m];n=rnd(x['bet']*m);tx(s,n,'Blackjack payout');s['casino']+=n-x['bet']
