"""Independent SQLite check of the official 12 questions. Python 3.11, standard library."""
import csv, io, json, re, sqlite3, sys, zipfile
from pathlib import Path
from decimal import Decimal
from datetime import datetime, timedelta
from itertools import product

def cents(value):
    amount = Decimal(str(value))*100
    assert amount == int(amount)
    return int(amount)

def read(name):
    with archive.open(name+'.csv') as f:
        yield from csv.DictReader(io.TextIOWrapper(f,encoding='utf-8-sig'))

def transactions():
    for r in read('orders'):
        utc = r['created_at'].endswith('Z')
        local = datetime.fromisoformat(r['created_at']) + timedelta(minutes=330 if utc else 0)
        yield (r['order_id'],r['customer_id'],r['store_id'],r['city'],local.date().isoformat(),
               local.hour,utc,r['is_test']=='True',r['status'],cents(r['gmv']),cents(r['discount']),
               cents(r['delivery_fee']),float(r['delivered_minutes'] or 0)<=float(r['promised_minutes'] or 0))

root=Path(__file__).resolve().parent
db=sqlite3.connect(':memory:')
db.executescript("""
CREATE TABLE raw(id,customer,store,raw_city,dt,h,utc,test,status,gmv,discount,fee,ontime);
CREATE TABLE stores(store PRIMARY KEY,city);
CREATE TABLE assignment(customer PRIMARY KEY,arm);
CREATE TABLE riders(h PRIMARY KEY,cost);
CREATE TABLE nights(store,dt,fixed,PRIMARY KEY(store,dt));
CREATE TABLE costs(rate,pack);
""")
with zipfile.ZipFile(sys.argv[1]) as archive:
    questions=re.findall(r'^\d+\. (.*)',archive.read('questions.md').decode(),re.M)
    cfg=json.loads(archive.read('cost_sheet.json'))
    db.execute('INSERT INTO costs VALUES (?,?)',(cents(cfg['gross_margin_on_goods']),cents(cfg['packaging_cost_per_order'])))
    stores=list(read('stores'))
    db.executemany('INSERT INTO stores VALUES (?,?)',((r['store_id'],r['city']) for r in stores))
    db.executemany('INSERT INTO assignment VALUES (?,?)',((r['customer_id'],r['experiment_group']) for r in read('experiment_assignment')))
    db.executemany('INSERT INTO riders VALUES (?,?)',((int(r['hour']),cents(r['rider_cost_per_order'])) for r in read('cost_rider_by_hour')))
    db.executemany('INSERT INTO raw VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)',transactions())
    db.executemany('INSERT INTO nights VALUES (?,?,?)',((s['store_id'],(datetime(2026,9,28)+timedelta(days=i)).date().isoformat(),
        cents(cfg['night_store_cost_per_store_per_night_inr'])) for s,i in product(stores,range(56)) if s['night_enabled']=='True'))
db.executescript((root/'model.sql').read_text())
def scalar(sql):
    return db.execute(sql).fetchone()[0]
assert scalar('SELECT count(*) FROM raw')==340249
assert scalar('SELECT sum(test) FROM raw')==917
assert scalar('SELECT count(*) FROM ledger')==335647
assert scalar('SELECT count(*) FROM users')==42000
assert scalar('SELECT count(*) FROM nights')==896
assert scalar('SELECT count(*) FROM refunds')==10005
assert scalar('SELECT count(*) FROM sales WHERE refunded>0')==10005
assert scalar('SELECT count(*) FROM post')==173726
assert round(scalar("SELECT sum(cm) FROM economics WHERE band='Night'")/10000,2)==-631513.43
sqls=[q.strip()+';' for q in (root/'answers.sql').read_text().split(';') if q.strip()]
assert len(sqls)==len(questions)==12
rows=[]
for n,(question,sql) in enumerate(zip(questions,sqls),1):
    result=db.execute(sql)
    names=[col[0] for col in result.description]
    answer=' | '.join(', '.join(f'{k}={v}' for k,v in zip(names,record)) for record in result)
    print(n,answer)
    rows.append([n,question.replace('**',''),answer,sql])
with open('answer_table.csv','w',newline='',encoding='utf-8-sig') as f:
    out=csv.writer(f)
    out.writerow(['ID','Question','Answer','SQLite query after model.sql'])
    out.writerows(rows)
