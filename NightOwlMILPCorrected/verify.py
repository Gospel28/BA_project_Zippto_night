import sys
if not __debug__: raise RuntimeError("Use checks enabled")
import pandas as pd,numpy as np,itertools as it,glob,zipfile,math
z=zipfile.ZipFile(sys.argv[1])
def read(k):return pd.read_csv(z.open(k+'.csv'))
d=read('orders');s=read('stores');a=read('experiment_assignment')
d=d[~d.is_test].drop_duplicates('order_id');d=d[d.status=='DELIVERED'].copy()
print(len(d))
t=pd.to_datetime(d.created_at.str.replace('Z$','+00:00',regex=True).where(d.created_at.str.endswith('Z'),d.created_at+'+05:30'),utc=True,format='mixed').dt.tz_convert('Asia/Kolkata')
d['date']=t.dt.dayofyear;d['hour']=t.dt.hour;d=d[(t.dt.hour<4)&(t.dt.dayofyear>=271)].copy()
d['city']=d.store_id.map(s.set_index('store_id').city);d['u']=.22*(d.gmv-d.discount)-58-7
print(len(d),d.u.sum()+d.delivery_fee.sum()-16*56*2300)
g=d.groupby('city');V=g.u.mean().values;F=np.array([4877,2456,2340,4437]);print('base',F@(V+g.delivery_fee.mean().values)-16*64400)
control=a[a.experiment_group=='control'];w=1-d.customer_id.isin(control.customer_id).mean()*len(a)/len(control);print('exact',w)
H=[];D=[];S=[]
for city,b in g:
 x=np.zeros((4,56,4));np.add.at(x,(pd.factorize(b.store_id)[0],b.date-271,b.hour),1)
 H.append(np.percentile(x,95));D.append(np.percentile(x.sum(2),95));S.append(max(x[:,np.arange(56)%7<5].mean((0,1)).max(),x[:,np.arange(56)%7>=5].mean((0,1)).max())/(x.sum()/224))
print(H,D,S)
i=pd.read_csv('inputs.csv')
np.testing.assert_allclose(i.iloc[:,1:].to_numpy(),np.c_[F,V,S,H,D],atol=1e-12)
K=np.array(list(it.product(range(1,5),repeat=4)))
cases=['Expected','Moderate','Cautious','Severe']
def compute(f,r,c,waiver=w):
 Q=[];C=[];U=[];Honly=[]
 for j,(n,p,cl,avoid,srv,extra,ref) in enumerate([(14110,.5,.95,.75,1,0,.95),(13659,.625,.9,.75,.975,2.5,.925),(13208,.75,.85,.75,.95,5,.9),(13208,1,.7,.5,.90,10,.8)]):
  q=F*n/14110*(1-p*waiver)*(ref if r=='pilot_by_case' else float(r))*srv*np.where(K==4,1,cl)
  Q.append(q.sum(1));C.append(q@(V+f-c-extra)-1030400+64400*(16-K.sum(1))*avoid)
  peak=q*S/K/28;hour=peak/H;night=q/K/28/D
  U.append(hour.max(1));Honly.append(hour.max(1))
 return map(np.array,[Q,C,U,Honly])
def ix(plan):return int(''.join(str(int(k)-1) for k in str(int(plan))),4)
df=pd.read_csv('results.csv');diffs=0
assert len(df)==333 and not df.duplicated(list(df)[:4]).any()
for row in df.itertuples():
 q,c,u,h=compute(row.fee,row.price_retention,row.extra_rider_INR);m=cases.index(row.through)+1;v=u[:m].max(0);ok=v<=1;score=c[:m].min(0);b=ix(row.plan)
 assert ok[b] and abs(score[b]-score[ok].max())<1e-6
 assert row.status==('shortfall' if score[b]<0 else 'covers costs')
 np.testing.assert_allclose([row.expected_orders,row.peak_ratio,row.floor_INR,row.unit_gap_for_this_plan,*row[-4:]],[q[0,b],v[b],score[b],max(0,max(-c[:m,b]/q[:m,b])),*c[:,b]],rtol=0,atol=0.000001)
 diffs+=int(abs(score[h[:m].max(0)<=1].max()-score[b])>1e-5)

print(df.groupby(['through','status']).size(),df.groupby('through').floor_INR.max())
front=pd.read_csv('frontier.csv');assert len(front)==84 and not front.duplicated(list(front)[:3]).any()
for row in front.itertuples():
 q,c,u,h=compute(25,row.price_retention,row.extra_rider_INR)
 cap=64400*(16-K.sum(1))*(row.closure_savings_cap-.75)
 for tick in range(101):
  need=np.maximum(0,-(c[0]+q[0]*tick/10));ok=(u[0]<=1)&(need<=cap+1e-8)
  if ok.any():
   b=ix(row.plan);assert ok[b] and abs(need[ok].min()-need[b])<1e-6 and row.status=='conditional break-even'
   np.testing.assert_allclose([25+tick/10,need[b],.75+need[b]/(64400*(16-K[b].sum()))],[row.minimum_fee,row.extra_savings_INR,row.required_avoidability],atol=1e-6,rtol=0);break
 else:assert row.status.startswith('no solution') and np.isnan(row.minimum_fee)
print('verified all',front.status.value_counts())
q,c,u,h=compute(35,'pilot_by_case',0,w);print('precise',q[:,170],c[:,170])
print('reconcile',df[(df.price_retention=='pilot_by_case')&(df.extra_rider_INR==0)].to_string(index=False))
old=pd.read_csv('original/results.csv')
oldf=pd.read_csv('original/frontier.csv')
assert old.iloc[:,:4].equals(df.iloc[:,:4]) and oldf.iloc[:,:3].equals(front.iloc[:,:3])
df['old_plan']=old.plan
df['changed_plan']=df.plan!=old.plan
front['old_fee']=oldf.minimum_fee
front['changed_fee']=~np.isclose(front.minimum_fee,oldf.minimum_fee,equal_nan=True)
print('changes',df.changed_plan.sum(),front.changed_fee.sum())
df.to_csv('resilience_check.csv',index=False)
front.to_csv('frontier_check.csv',index=False)
for r in [1,.98,.97,.95]:
 q,c,u,h=compute(25,r,0)
 ok=u[0]<=1
 print('retention',r,'Bengaluru',F[0]*(1-w*.5)*.95*r*S[0]/84,'valid',sum(ok))
 for f in [25,27,29,35]:
  val=c[0]+(f-25)*q[0]
  best=np.where(ok,val,-np.inf).argmax()
  print(f,K[best],val[best],.75-val[best]/(64400*(16-K[best].sum())))
print(front[(front.extra_rider_INR==0)].to_string(index=False))
print("PASS: 333 resilience and 84 fee cases, independent enumeration")
from fee_search import minimum_fee
from time import perf_counter
records=[]
for row in front.itertuples():
 q,c,u,_=compute(25,row.price_retention,row.extra_rider_INR)
 cash=c[0]+64400*(16-K.sum(1))*(row.closure_savings_cap-.75)
 def lookup(k):
  idx=sum((a-1)*b for a,b in zip(k,[64,16,4,1]))
  return q[0,idx],cash[idx],u[0,idx]<=1
 answer=minimum_fee(lookup,35)
 if pd.isna(row.minimum_fee):assert 'reason' in answer
 else:
  assert answer['fee']==row.minimum_fee
  if answer['fee']>25:assert 'reason' in minimum_fee(lookup,round(answer['fee']-.1,1))
 best=np.where(u[0]<=1,cash+4*q[0],-np.inf).argmax()
 records.append(dict(retention=row.price_retention,fixed_savings_share=row.closure_savings_cap,
   extra_rider=row.extra_rider_INR,plan=''.join(map(str,K[best])),contribution_at_29=cash[best]+4*q[0,best],
   minimum_fee=answer.get('fee'),status=answer.get('reason','reaches break-even')))
pd.DataFrame(records).to_csv('fee29.csv',index=False,float_format='%.6f')
for test in [(0,-100,True),(100,-10,False),(100,-3501,True)]:
 assert 'reason' in minimum_fee(lambda _:test,60)
assert minimum_fee(lambda k:(10,-1,True),25.1)['fee']==25.1
assert minimum_fee(lambda k:(10,0,True),25)['fee']==25
rng=np.random.default_rng(2712)
start=perf_counter()
for _ in range(500):
 r=rng.uniform(.50,1);j=rng.integers(4);cap=rng.integers(250,601);extra=rng.uniform(0,10)
 qty,amount,risk,_=compute(25,r,extra)
 q,cash,u=qty[j:j+1],amount[j],risk[j:j+1]
 ans=minimum_fee(lookup,int(cap)/10)
 vals=cash+(cap-250)*q[0]/10
 feasible=u[0]<=1
 if 'reason' in ans:assert not np.any(feasible&(vals>=0))
 else:
  d=round(ans['fee']*10)-250
  assert d==0 or np.all((cash+q[0]*(d-1)/10)[feasible]<0)
  n,v,ok=lookup(ans['stores'])
  assert ok and d+250<=cap and abs(v+n*d/10-ans['contribution'])<1e-6 and ans['contribution']>=0
print('PASS: fee_search 84 minima, edge cases and 500 random planning cases in %.3fs'%(perf_counter()-start))
