-- Inputs in paise. Contribution in units of INR 0.0001 to retain percentage precision.
CREATE TABLE ledger AS
SELECT DISTINCT id,customer,store,city,dt,h,status,gmv,discount,fee,ontime
FROM raw JOIN stores USING(store) WHERE test=0;
CREATE UNIQUE INDEX sale_key ON ledger(id);
CREATE TABLE refunds AS SELECT substr(id,1,length(id)-2) sale,-gmv refunded
FROM ledger WHERE status='REFUNDED' AND id LIKE '%-R';
CREATE UNIQUE INDEX refund_key ON refunds(sale);
CREATE TABLE sales AS
SELECT l.*,coalesce(refunded,0) refunded,CASE WHEN h<4 THEN 'Night' ELSE 'Day' END band,
rate*(gmv-discount)+100*(fee-cost-pack) variable_cm
FROM ledger l LEFT JOIN refunds ON id=sale JOIN riders USING(h) CROSS JOIN costs
WHERE status='DELIVERED';
CREATE TABLE post AS SELECT * FROM sales WHERE dt>='2026-09-28';
CREATE TABLE economics AS
SELECT city,band,count(*) volume,sum(variable_cm) cm FROM post GROUP BY city,band
UNION ALL
SELECT city,'Night',0,-100*sum(fixed) FROM nights JOIN stores USING(store) GROUP BY city;
CREATE TABLE users AS SELECT a.customer,arm,count(id) n
FROM assignment a LEFT JOIN post p ON a.customer=p.customer AND band='Night'
GROUP BY a.customer,arm;
