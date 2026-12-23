from .data import KEY

def select(df,city='All',band='Night',wk=0,arm='All'):
    mask=(df.city==city)&(df.band==band)&(df.wk==wk)&(df.arm==arm)
    return df.loc[mask]

def calculate(df):
    rows=df.copy()
    rows['revenue']=.22*(rows.gmv-rows.discounts)+rows.fees
    rows['packaging']=7*rows.orders
    rows['cm']=rows.revenue-rows.riders-rows.packaging-rows.fixed
    rows['aov']=rows.gmv/rows.orders
    rows['unit']=rows.cm/rows.orders
    rows['service']=rows.ontime/rows.orders
    if 'active' in rows:
        rows['repeat_rate']=rows.repeaters/rows.active
    return rows

def drill(df,filters,key):
    return df.loc[(df[key] != (0 if key=='wk' else 'All')) &
                  df.drop(columns=key)[[k for k in KEY if k!=key]].eq(
                  {k:v for k,v in filters.items() if k!=key}).all(axis=1)].sort_values(key)

def check(raw):
    d=calculate(raw)
    if len(d)!=405 or d.duplicated(KEY).any() or d.isna().any().any():
        raise ValueError('Expected 5 cities incl. All × 3 bands × 9 weeks × 3 arms')
    n=select(d).iloc[0]
    day=select(d,band='Day').iloc[0]
    tests=[(n.orders,29343),(day.orders,144383),(n.fixed,2060800),(day.fixed,0),
           (n.aov,475.08),(day.aov,575.30),(100*n.service,80.312),(100*day.service,66.584),
           (n.unit,-21.52),(day.unit,97.17),(100*n.repeat_rate,85.716),
           (select(d,city='Hyderabad').iloc[0].unit,-52.14),
           (100*n.orders/(n.orders+day.orders),16.8904)]
    for actual,target in tests:
        digits=len(str(target).partition('.')[2])
        if round(float(actual),digits)!=target:
            raise ValueError(f'Checkpoint mismatch {actual} vs {target}')
    for key in KEY:
        other=[k for k in KEY if k!=key]
        cols=['orders','gmv','cm','fixed','ontime']
        total=d[key]==(0 if key=='wk' else 'All')
        diff=d[total].set_index(other)[cols]-d[~total].groupby(other)[cols].sum()
        if diff.isna().any().any() or diff.abs().max().max()>.005:
            raise ValueError('Does not reconcile across '+key)
    print('Archive checkpoints and financial rollups passed')
