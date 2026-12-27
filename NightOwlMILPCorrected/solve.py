import pandas as pd,numpy as np,zipfile,sys
if not __debug__: raise RuntimeError("Run without -O to preserve checks")
z=zipfile.ZipFile(sys.argv[1])
o=pd.read_csv(z.open('orders.csv'));s=pd.read_csv(z.open('stores.csv'));a=pd.read_csv(z.open('experiment_assignment.csv'))
o=o[(~o.is_test)&(o.status=='DELIVERED')].drop_duplicates('order_id').drop(columns='city').merge(s).merge(a)
t=pd.to_datetime(o.created_at.str.rstrip('Z'),format='mixed')+pd.to_timedelta(o.created_at.str.endswith('Z')*330,unit='m')
o['date']=t.dt.date;o['h']=t.dt.hour
o=o[(t>='2026-09-28')&(t.dt.hour<4)].copy()
assert len(o)==29343
control=a.experiment_group.eq('control')
waiver=1-(o.experiment_group.eq('control').sum()/control.sum())/(len(o)/len(a))
assert abs(waiver-.069439889644843)<1e-12
o['v']=.22*(o.gmv-o.discount)-65
F=np.array([4877,2456,2340,4437])
from scipy.optimize import milp,Bounds,LinearConstraint
from itertools import product
import json
assert json.loads(z.read('cost_sheet.json'))['night_store_cost_per_store_per_night_inr']==2300
cities=['Bengaluru','Gurugram','Hyderabad','Mumbai']
v=o.groupby('city').v.mean().reindex(cities).values
# Include every enabled store, date and hour, including zero order cells.
stores=s.loc[s.night_enabled,'store_id']
idx=pd.MultiIndex.from_product([stores,sorted(o.date.unique()),range(4)],names=['store_id','date','h'])
hour=o.groupby(['store_id','date','h']).size().reindex(idx,fill_value=0).rename('orders').reset_index().merge(s)
assert len(hour)==3584
p95=hour.groupby('city').orders.quantile(.95).reindex(cities).values
daily=hour.groupby(['city','store_id','date']).orders.sum().groupby(level=0).quantile(.95).reindex(cities).values
# Include zeros. Compare the busiest mean store-hour by day type
# to the overall mean store-night, retaining weekend demand differences.
hour['weekend']=pd.to_datetime(hour.date).dt.dayofweek>=5
peak=hour.groupby(['city','weekend','h']).orders.mean().groupby(level=0).max()
mean=hour.groupby('city').orders.mean()*4
share=(peak/mean).reindex(cities).values
pd.DataFrame(dict(city=cities,forecast=F,pre_fee_CM=v,peak_factor=share,hourly_p95=p95,nightly_p95_info_only=daily)).to_csv('inputs.csv',index=False)
# Starting network volume, waiver effect persistence, consolidation retention,
# cost avoidability, service loss, extra unit cost, reference price retention.
cases=['Expected','Moderate','Cautious','Severe']
pars=[(14110,.5,.95,.75,0,0,.95),(13659,.625,.90,.75,.025,2.5,.925),
      (13208,.75,.85,.75,.05,5,.9),(13208,1,.7,.5,.1,10,.8)]
city=np.repeat(np.arange(4),4)
k=np.tile(np.arange(1,5),4)
plans=np.array(list(product(range(1,5),repeat=4)))
ix=np.arange(4)*4+plans-1
def matrix(fee,ret,rider):
    orders=[]; profits=[]; utilization=[]
    for volume,persist,keep,avoid,loss,extra,ref in pars:
        q=volume*F[city]/F.sum()*(1-waiver*persist)*(ref if ret is None else ret)*np.where(k<4,keep,1)*(1-loss)
        cm=q*(v[city]+fee-extra-rider)-64400*(4-avoid*(4-k))
        orders.append(q);profits.append(cm)
        utilization.append(q*share[city]/(28*k*p95[city]))
    return np.array(orders),np.array(profits),np.array(utilization)
# Binary x[city,store count]. Continuous t is the guaranteed contribution in rupees.
# Choose the plan with the largest floor over the requested stress cases.
def optimize(profits,util,depth):
    allowed=(util[:depth].max(axis=0)<=1)
    choose=np.column_stack([(city==i).astype(float) for i in range(4)]).T
    constraints=[LinearConstraint(np.c_[choose,np.zeros(4)],1,1),
        LinearConstraint(np.c_[profits[:depth]/1e5,-np.ones(depth)],0,np.inf)]
    r=milp(np.r_[np.zeros(16),-1],integrality=np.r_[np.ones(16),0],
           bounds=Bounds(np.r_[np.zeros(16),-np.inf],np.r_[allowed.astype(float),np.inf]),
           constraints=constraints,options={'mip_rel_gap':0.0})
    valid=allowed[ix].all(axis=1)
    if not valid.any():
        assert r.status==2
        return None
    assert r.success
    chosen=np.flatnonzero(r.x[:16]>.5)
    # Independent exhaustive evaluation of all 256 store allocations.
    scores=profits[:depth,ix].sum(axis=2).min(axis=0)
    assert len(chosen)==4 and allowed[chosen].all()
    assert abs(scores[valid].max()-r.x[-1]*1e5)<.01
    assert abs(profits[:depth,chosen].sum(axis=1).min()-scores[valid].max())<.01
    return chosen
out=[]
for fee in [25,27,29,30,32,35]:
 for ret in ([1.] if fee==25 else [1.,.99,.98,.97,.95,.90,.85]+([None] if fee==35 else [])):
  for rider in [0,2,5]:
    q,cm,u=matrix(fee,ret,rider)
    if fee==35 and ret is None and rider==0:
        anchor=cm[:,k==3].sum(axis=1)
        assert np.max(abs(anchor-[49416.37,-98740.74,-226395.61,-516738.57]))<.005
    for depth in [1,2,4]:
        j=optimize(cm,u,depth)
        row=dict(fee=fee,price_retention=ret if ret is not None else 'pilot_by_case',extra_rider_INR=rider,through=cases[depth-1])
        if j is None:
            out.append(dict(row,status='workload infeasible'));continue
        C=cm[:,j].sum(axis=1);Q=q[:,j].sum(axis=1)
        row.update(plan=''.join(map(str,k[j])),expected_orders=Q[0],peak_ratio=u[:depth,j].max(),
            floor_INR=C[:depth].min(),status='covers costs' if min(C[:depth])>=0 else 'shortfall',
            unit_gap_for_this_plan=max(0,max(-C[:depth]/Q[:depth])))
        row.update(dict(zip(cases,C)));out.append(row)
df=pd.DataFrame(out);df.to_csv('results.csv',index=False,float_format='%.6f')
print('solves',len(df),'fallback',sum(df.status=='workload infeasible'))
print(df[(df.extra_rider_INR==0)&(df.through=='Expected')&df.price_retention.isin([1.,.98,.95,'pilot_by_case'])][['fee','price_retention','plan','expected_orders','Expected','Moderate','peak_ratio']].round(3).to_string(index=False))
print(df[(df.extra_rider_INR==0)&(df.through=='Moderate')&df.price_retention.isin([1.,'pilot_by_case'])][['fee','price_retention','plan','floor_INR']])
# Second MILP: minimum uniform fee (10-paise steps), then minimum extra fixed
# savings needed at that fee. Conditional on a specified price retention.
# At most four original sites in each city. Excludes lost coverage beyond the
# supplied retention rules. y_i is fee increment in tenths if option i is active.
def frontier(ret,cap,rider):
    q,cm,u=matrix(25,ret,rider)
    q,cm=q[0],cm[0]
    eligible=(u[0]<=1)
    # Variables x[16], integer fee increment d, y[16], continuous extra INR savings.
    A=[];lower=[];upper=[]
    def add(row,lo=-np.inf,hi=np.inf):
        A.append(row);lower.append(lo);upper.append(hi)
    I=np.eye(34)
    for a in range(4):add(I[:16][city==a].sum(0),1,1)
    for i in range(16):
        x,d,y=I[i],I[16],I[17+i]
        add(y-100*x,hi=0);add(y-d,hi=0);add(y-d-100*x,lo=-100)
    extra=64400*(4-k)*(cap-.75)
    add(np.r_[-extra,0,np.zeros(16),1],hi=0)
    add(np.r_[cm,0,.1*q,1],lo=0)
    # Extra avoided costs at most 115,920 INR, so fee ticks dominate.
    result=milp(np.r_[np.zeros(16),1,np.zeros(16),1/200000],
        integrality=np.r_[np.ones(17),np.zeros(17)],
        bounds=Bounds(np.zeros(34),np.r_[eligible.astype(float),100,np.full(16,100),200000]),
        constraints=LinearConstraint(A,lower,upper),options={'mip_rel_gap':0})
    # Closed-form minimum fee from every candidate for a cross-check.
    need=np.maximum(0,np.ceil(-10*(cm+extra)[ix].sum(axis=1)/q[ix].sum(axis=1)-1e-8))
    ok=eligible[ix].all(axis=1)&(need<=100)
    row=dict(price_retention=ret,closure_savings_cap=cap,extra_rider_INR=rider)
    if not ok.any():
        assert result.status==2
        return dict(row,status='no solution through INR 35')
    assert result.success
    tick=round(result.x[16]);idx=np.flatnonzero(result.x[:16]>.5)
    assert tick==min(need[ok])
    values=(cm+.1*tick*q)[ix].sum(1)
    cash=max(0,-max(values[ok&(need==tick)]))
    assert abs(cash-result.x[-1])<.01
    base=(cm[idx]+.1*tick*q[idx]).sum()
    assert base+cash>=-.01 and cash<=extra[idx].sum()+.01
    return dict(row,status='conditional break-even',plan=''.join(map(str,k[idx])),
                minimum_fee=25+tick/10,extra_savings_INR=cash,
                required_avoidability=.75+cash/(64400*(4-k[idx]).sum()) if sum(4-k[idx]) else np.nan)
curve=pd.DataFrame([frontier(r,c,a) for r,c,a in product([1,.99,.98,.97,.95,.9,.85],[.75,.80,.85,.90],[0,2,5])])
curve.to_csv('frontier.csv',index=False,float_format='%.6f')
print(curve[(curve.extra_rider_INR==0)&curve.price_retention.isin([1,.98,.95])].to_string(index=False))
