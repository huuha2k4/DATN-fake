-- Read-only financial checks for demo activity after the seed snapshot.
-- Run with psql -v ON_ERROR_STOP=1. This intentionally rejects other databases.
BEGIN READ ONLY;
DO $$
BEGIN
    IF current_database() <> 'finora_demo'
       OR current_setting('finora.demo_database', true) IS DISTINCT FROM 'isolated-v1' THEN
        RAISE EXCEPTION 'Runtime checks require the isolated finora_demo database';
    END IF;
END
$$;

WITH tx AS (
    SELECT t.*, CASE t.type
        WHEN 'INCOME' THEN t.amount
        WHEN 'TRANSFER' THEN -t.amount - coalesce(t.fee_amount, 0)
        ELSE -t.amount
    END AS source_delta
    FROM core.transactions t WHERE t.deleted_at IS NULL
), ledger AS (
    SELECT account_id, source_delta AS delta FROM tx
    UNION ALL
    SELECT to_account_id, coalesce(to_amount, amount)
    FROM tx WHERE type = 'TRANSFER'
), net AS (
    SELECT account_id, sum(delta) AS amount FROM ledger GROUP BY account_id
), checks AS (
    SELECT 'wallet balance from active ledger' AS invariant, count(*) AS errors
    FROM core.accounts a LEFT JOIN net n ON n.account_id = a.id
    WHERE a.balance IS DISTINCT FROM a.initial_balance::numeric + coalesce(n.amount, 0)

    UNION ALL
    SELECT 'transaction snapshot delta when recorded', count(*)
    FROM tx
    WHERE (balance_before IS NOT NULL OR balance_after IS NOT NULL)
      AND (balance_before IS NULL OR balance_after IS NULL
           OR balance_after - balance_before IS DISTINCT FROM source_delta)

    UNION ALL
    SELECT 'transaction ownership and transfer legs', count(*)
    FROM tx t
    LEFT JOIN core.accounts source ON source.id = t.account_id
    LEFT JOIN core.accounts destination ON destination.id = t.to_account_id
    WHERE source.user_id IS DISTINCT FROM t.user_id OR t.amount <= 0
       OR (t.type = 'TRANSFER' AND (
           destination.user_id IS DISTINCT FROM t.user_id OR t.account_id = t.to_account_id
           OR t.category_id IS NOT NULL OR coalesce(t.to_amount, t.amount) <= 0
           OR (t.to_amount IS NULL AND source.currency_code IS DISTINCT FROM destination.currency_code)
           OR coalesce(t.fee_amount, 0) < 0))

    UNION ALL
    SELECT 'transfers outside personal income and expense', count(*)
    FROM tx t JOIN core.personal_report_entries r ON r.id = t.id
    WHERE t.type = 'TRANSFER'

    UNION ALL
    SELECT 'receipt transaction ownership and wallet amount', count(*)
    FROM core.receipts r
    LEFT JOIN tx t ON t.id = r.transaction_id
    WHERE (r.is_processed AND (t.id IS NULL OR t.receipt_id IS DISTINCT FROM r.id
           OR t.user_id IS DISTINCT FROM r.user_id OR t.type IS DISTINCT FROM 'EXPENSE'))
       OR (NOT r.is_processed AND r.transaction_id IS NOT NULL)

    UNION ALL
    SELECT 'goal balance from recorded contributions', count(*)
    FROM core.goals g LEFT JOIN (
        SELECT goal_id, sum(amount) AS saved FROM core.goal_contributions GROUP BY goal_id
    ) c ON c.goal_id = g.id
    WHERE g.current_amount IS DISTINCT FROM coalesce(c.saved, 0)

    UNION ALL
    SELECT 'debt principal and recorded payments', count(*)
    FROM core.debts d LEFT JOIN (
        SELECT debt_id, sum(amount) AS total_paid, sum(interest_paid) AS interest_paid,
               sum(principal_paid) AS principal_paid
        FROM core.debt_payments GROUP BY debt_id
    ) p ON p.debt_id = d.id
    WHERE d.paid_amount IS DISTINCT FROM coalesce(p.total_paid, 0)
       OR coalesce(d.interest_paid, 0) IS DISTINCT FROM coalesce(p.interest_paid, 0)
       OR d.principal_amount - (d.paid_amount - coalesce(d.interest_paid, 0))
          IS DISTINCT FROM d.principal_amount - coalesce(p.principal_paid, 0)

    UNION ALL
    SELECT 'debt payment amounts and optional transactions', count(*)
    FROM core.debt_payments p JOIN core.debts d ON d.id = p.debt_id
    LEFT JOIN tx t ON t.id = p.transaction_id
    WHERE p.amount IS DISTINCT FROM p.principal_paid + p.interest_paid
       OR (p.transaction_id IS NOT NULL AND (t.amount IS DISTINCT FROM p.amount
           OR t.account_id IS DISTINCT FROM p.account_id OR t.user_id IS DISTINCT FROM d.user_id
           OR t.type IS DISTINCT FROM CASE d.debt_type WHEN 'BORROWING' THEN 'EXPENSE' ELSE 'INCOME' END))

    UNION ALL
    SELECT 'managed group contribution transaction', count(*)
    FROM core.group_fund_contributions c LEFT JOIN tx t ON t.id = c.personal_transaction_id
    WHERE c.source_type = 'MANAGED_ACCOUNT' AND c.status = 'CONFIRMED'
      AND (t.amount IS DISTINCT FROM c.amount OR t.account_id IS DISTINCT FROM c.source_account_id
           OR t.user_id IS DISTINCT FROM c.contributor_user_id OR t.type IS DISTINCT FROM 'EXPENSE'
           OR EXISTS (SELECT 1 FROM core.personal_report_entries r WHERE r.id = t.id))

    UNION ALL
    SELECT 'settlement transaction pair and report exclusion', count(*)
    FROM core.group_settlements s
    LEFT JOIN tx o ON o.id = s.outgoing_transaction_id
    LEFT JOIN tx i ON i.id = s.incoming_transaction_id
    WHERE (s.status = 'PENDING' AND (s.outgoing_transaction_id IS NOT NULL OR s.incoming_transaction_id IS NOT NULL))
       OR (s.status = 'CONFIRMED' AND (o.amount IS DISTINCT FROM s.amount OR i.amount IS DISTINCT FROM s.amount
           OR o.user_id IS DISTINCT FROM s.from_user_id OR i.user_id IS DISTINCT FROM s.to_user_id
           OR o.account_id IS DISTINCT FROM s.from_account_id
           OR o.type IS DISTINCT FROM 'EXPENSE' OR i.type IS DISTINCT FROM 'INCOME'
           OR EXISTS (SELECT 1 FROM core.personal_report_entries r WHERE r.id IN (o.id, i.id))))

    UNION ALL
    SELECT 'child wallet balance from approved entries', count(*)
    FROM core.child_wallets w
    LEFT JOIN (
        SELECT wallet_id, sum(CASE WHEN left(description, 8) = '[INCOME_'
                                        OR left(description, 16) = '[MONEY_REQUEST] '
                                  THEN amount ELSE -amount END) AS balance
        FROM core.child_spend_requests WHERE status = 'APPROVED' GROUP BY wallet_id
    ) entries ON entries.wallet_id = w.id
    WHERE w.balance IS DISTINCT FROM coalesce(entries.balance, 0)
)
SELECT invariant, errors FROM checks ORDER BY invariant;
COMMIT;
