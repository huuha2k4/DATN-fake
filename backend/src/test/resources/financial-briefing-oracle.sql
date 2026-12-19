-- Run only in a disposable PostgreSQL database. The integration harness injects the
-- production migration and the SQL statements extracted from the Spring services.
CREATE SCHEMA core;
CREATE TABLE core.users (id uuid PRIMARY KEY, timezone text, deleted_at timestamptz, user_status text);
CREATE TABLE core.child_wallets (user_id uuid, deleted_at timestamptz);
CREATE TABLE core.transactions (id uuid PRIMARY KEY, user_id uuid, amount numeric, currency_code text,
    description_raw text);
CREATE TABLE core.goal_contributions (transaction_id uuid);
CREATE TABLE core.debt_payments (transaction_id uuid);
CREATE TABLE core.group_expense_splits (id uuid PRIMARY KEY, user_id uuid, expense_id uuid, amount numeric);
CREATE TABLE core.group_expenses (id uuid PRIMARY KEY, currency text);
CREATE TABLE core.personal_report_entries (
    id uuid PRIMARY KEY, user_id uuid, occurred_date date, type text, amount numeric, category_id uuid
);
CREATE TABLE core.notifications (
    user_id uuid, type text, priority text, title text, body text, action_url text,
    action_text text, data jsonb, dedup_key text, outbox_event_id uuid
);
CREATE UNIQUE INDEX ON core.notifications(user_id,dedup_key) WHERE dedup_key IS NOT NULL;

INSERT INTO core.users VALUES
 ('00000000-0000-0000-0000-000000000001','Asia/Ho_Chi_Minh',NULL,'ACTIVE'),
 ('00000000-0000-0000-0000-000000000002','Asia/Ho_Chi_Minh',NULL,'ACTIVE'),
 ('00000000-0000-0000-0000-000000000003','Asia/Ho_Chi_Minh',NULL,'ACTIVE');
INSERT INTO core.child_wallets VALUES ('00000000-0000-0000-0000-000000000003',NULL);
INSERT INTO core.personal_report_entries(id,user_id,occurred_date,type,amount) VALUES
 ('00000000-0000-0000-0000-000000000011','00000000-0000-0000-0000-000000000001','2026-12-16','INCOME',500000),
 ('00000000-0000-0000-0000-000000000012','00000000-0000-0000-0000-000000000001','2026-12-16','EXPENSE',80000),
 ('00000000-0000-0000-0000-000000000013','00000000-0000-0000-0000-000000000001','2026-12-16','EXPENSE',20000),
 ('00000000-0000-0000-0000-000000000021','00000000-0000-0000-0000-000000000002','2026-12-16','EXPENSE',900000),
 ('00000000-0000-0000-0000-000000000014','00000000-0000-0000-0000-000000000001','2026-12-17','EXPENSE',6000),
 ('00000000-0000-0000-0000-000000000015','00000000-0000-0000-0000-000000000001','2026-12-16','EXPENSE',80),
 ('00000000-0000-0000-0000-000000000016','00000000-0000-0000-0000-000000000001','2026-12-16','EXPENSE',30000),
 ('00000000-0000-0000-0000-000000000017','00000000-0000-0000-0000-000000000001','2026-12-16','EXPENSE',40000),
 ('00000000-0000-0000-0000-000000000018','00000000-0000-0000-0000-000000000001','2026-12-16','INCOME',100000);
INSERT INTO core.transactions(id,user_id,amount,currency_code) SELECT id,user_id,amount,
    CASE WHEN id='00000000-0000-0000-0000-000000000015' THEN 'USD' ELSE 'VND' END FROM core.personal_report_entries
 WHERE id <> '00000000-0000-0000-0000-000000000013';
INSERT INTO core.goal_contributions VALUES ('00000000-0000-0000-0000-000000000016');
INSERT INTO core.debt_payments VALUES ('00000000-0000-0000-0000-000000000017');
UPDATE core.transactions SET description_raw='Điều chỉnh số dư'
WHERE id='00000000-0000-0000-0000-000000000018';
INSERT INTO core.group_expenses VALUES ('00000000-0000-0000-0000-000000000031','VND');
INSERT INTO core.group_expense_splits
 SELECT id,user_id,'00000000-0000-0000-0000-000000000031',amount FROM core.personal_report_entries
 WHERE id='00000000-0000-0000-0000-000000000013';
