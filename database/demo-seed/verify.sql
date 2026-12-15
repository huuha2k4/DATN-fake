WITH tx AS (
    SELECT * FROM core.transactions WHERE deleted_at IS NULL
), legs AS (
    SELECT id, account_id, occurred_at,
           CASE WHEN type = 'INCOME' THEN amount ELSE -amount - coalesce(fee_amount,0) END AS delta,
           balance_before, balance_after, true AS source
    FROM tx
    UNION ALL
    SELECT id, to_account_id, occurred_at, to_amount, NULL, NULL, false
    FROM tx WHERE type = 'TRANSFER'
), ledger AS (
    SELECT l.*, a.initial_balance::numeric + sum(delta) OVER (
        PARTITION BY l.account_id ORDER BY l.occurred_at, l.id ROWS UNBOUNDED PRECEDING
    ) AS expected_after
    FROM legs l JOIN core.accounts a ON a.id = l.account_id
), checks AS (
    SELECT 'account closing balance' AS invariant, count(*) AS errors
    FROM core.accounts a
    LEFT JOIN (SELECT account_id, sum(delta) AS net FROM legs GROUP BY account_id) l ON l.account_id = a.id
    WHERE a.balance IS DISTINCT FROM a.initial_balance::numeric + coalesce(l.net,0)
       OR a.current_balance::numeric IS DISTINCT FROM a.balance
    UNION ALL
    SELECT 'wallet type and free-tier limit', count(*)
    FROM (
        SELECT user_id FROM core.accounts
        WHERE (type::text='BANK' AND account_type IS DISTINCT FROM 'BANK_ACCOUNT')
           OR (type::text IN ('CASH','E_WALLET') AND account_type IS DISTINCT FROM type::text)
        UNION ALL
        SELECT u.id FROM core.users u JOIN core.accounts a ON a.user_id=u.id
        WHERE u.subscription_tier='FREE' AND a.deleted_at IS NULL
        GROUP BY u.id HAVING count(*)>3
    ) incompatible
    UNION ALL
    SELECT 'no future executed transactions', count(*) FROM (
        SELECT occurred_at FROM tx WHERE occurred_at > CURRENT_TIMESTAMP
        UNION ALL
        SELECT executed_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        FROM core.schedule_occurrences
        WHERE status = 'EXECUTED' AND executed_at > (CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Ho_Chi_Minh')
    ) future_activity
    UNION ALL
    SELECT 'transaction balance snapshots', count(*) FROM ledger
    WHERE source AND (balance_after IS DISTINCT FROM expected_after
       OR balance_before IS DISTINCT FROM expected_after - delta OR balance_after < 0)
    UNION ALL
    SELECT 'transaction account ownership and category', count(*)
    FROM tx t
    LEFT JOIN core.accounts a ON a.id = t.account_id
    LEFT JOIN core.accounts destination ON destination.id = t.to_account_id
    LEFT JOIN core.categories category ON category.id = t.category_id
    WHERE a.user_id IS DISTINCT FROM t.user_id
       OR (t.type = 'TRANSFER' AND (destination.user_id IS DISTINCT FROM t.user_id
           OR t.to_amount IS DISTINCT FROM t.amount OR NOT t.is_excluded_from_report))
       OR (t.type <> 'TRANSFER' AND (category.kind::text IS DISTINCT FROM t.type
           OR (category.user_id IS NOT NULL AND category.user_id <> t.user_id)))
    UNION ALL
    SELECT 'budget item spending', count(*)
    FROM core.budget_items i JOIN core.budgets b ON b.id = i.budget_id
    CROSS JOIN LATERAL (
        SELECT coalesce(sum(t.amount),0) AS spent, count(*) AS items
        FROM core.personal_report_entries t WHERE t.user_id=b.user_id AND t.category_id=i.category_id
          AND t.type='EXPENSE'
          AND t.occurred_date BETWEEN b.start_date AND b.end_date
    ) x
    WHERE i.spent_amount IS DISTINCT FROM x.spent OR i.transaction_count IS DISTINCT FROM x.items
       OR i.remaining IS DISTINCT FROM i.amount-x.spent
    UNION ALL
    SELECT 'budget totals', count(*) FROM core.budgets b
    LEFT JOIN (SELECT budget_id, sum(spent_amount) AS spent, sum(amount) AS allocated
               FROM core.budget_items GROUP BY budget_id) i ON i.budget_id = b.id
    WHERE b.spent_amount IS DISTINCT FROM i.spent OR b.total_amount IS DISTINCT FROM i.allocated
       OR b.remaining_amount IS DISTINCT FROM i.allocated-i.spent
    UNION ALL
    SELECT 'goal progress', count(*) FROM core.goals g
    LEFT JOIN (SELECT goal_id, sum(amount) AS saved FROM core.goal_contributions GROUP BY goal_id) c
      ON g.id=c.goal_id
    WHERE g.current_amount IS DISTINCT FROM coalesce(c.saved,0)
       OR (g.status='ACHIEVED' AND (g.completed_at IS NULL OR g.current_amount<g.target_amount))
    UNION ALL
    SELECT 'goal transaction linkage', count(*) FROM core.goal_contributions c
    JOIN core.goals g ON g.id=c.goal_id LEFT JOIN tx t ON t.id=c.transaction_id
    WHERE t.amount IS DISTINCT FROM c.amount OR t.account_id IS DISTINCT FROM c.source_account_id
       OR t.user_id IS DISTINCT FROM g.user_id OR t.type IS DISTINCT FROM 'EXPENSE'
    UNION ALL
    SELECT 'debt balances', count(*) FROM core.debts d
    LEFT JOIN (SELECT debt_id, sum(principal_paid) AS paid FROM core.debt_payments GROUP BY debt_id) p
      ON d.id=p.debt_id
    WHERE d.paid_amount IS DISTINCT FROM coalesce(p.paid,0)
       OR d.remaining_amount IS DISTINCT FROM d.principal_amount-coalesce(p.paid,0)
       OR (d.status='PAID_OFF') IS DISTINCT FROM (d.remaining_amount=0)
    UNION ALL
    SELECT 'debt payment linkage', count(*) FROM core.debt_payments p
    JOIN core.debts d ON d.id=p.debt_id LEFT JOIN tx t ON t.id=p.transaction_id
    WHERE t.amount IS DISTINCT FROM p.amount OR p.amount IS DISTINCT FROM p.principal_paid+p.interest_paid
       OR t.account_id IS DISTINCT FROM p.account_id OR t.user_id IS DISTINCT FROM d.user_id
       OR t.type IS DISTINCT FROM CASE WHEN d.debt_type='BORROWING' THEN 'EXPENSE' ELSE 'INCOME' END
    UNION ALL
    SELECT 'group fund balance', count(*) FROM core.group_funds f
    LEFT JOIN (SELECT fund_id,sum(amount) AS deposits FROM core.group_fund_contributions
               WHERE status='CONFIRMED' GROUP BY fund_id) c ON c.fund_id=f.id
    LEFT JOIN (SELECT group_id,sum(amount) AS expenses FROM core.group_expenses
               WHERE payment_source='GROUP_FUND' AND deleted_at IS NULL GROUP BY group_id) e ON e.group_id=f.group_id
    WHERE f.balance IS DISTINCT FROM coalesce(c.deposits,0)-coalesce(e.expenses,0)
    UNION ALL
    SELECT 'group fund transaction linkage', count(*) FROM core.group_fund_contributions c
    JOIN core.group_funds f ON f.id=c.fund_id LEFT JOIN tx t ON t.id=c.personal_transaction_id
    LEFT JOIN core.group_members m ON m.group_id=f.group_id AND m.user_id=c.contributor_user_id
    WHERE c.source_type='MANAGED_ACCOUNT' AND (m.user_id IS NULL OR t.amount IS DISTINCT FROM c.amount
       OR t.account_id IS DISTINCT FROM c.source_account_id OR t.user_id IS DISTINCT FROM c.contributor_user_id
       OR t.type IS DISTINCT FROM 'EXPENSE' OR t.is_excluded_from_report IS DISTINCT FROM true)
    UNION ALL
    SELECT 'group ownership and membership', count(*) FROM core.groups g
    LEFT JOIN core.group_members m ON m.group_id=g.id AND m.user_id=g.owner_id AND m.role='OWNER'
    WHERE m.user_id IS NULL
    UNION ALL
    SELECT 'group message and reader membership', count(*) FROM (
        SELECT msg.group_id, msg.sender_id AS user_id FROM core.group_messages msg
        UNION ALL SELECT msg.group_id, r.user_id
                  FROM core.group_message_reads r JOIN core.group_messages msg ON msg.id=r.message_id
    ) a LEFT JOIN core.group_members m ON m.group_id=a.group_id AND m.user_id=a.user_id
    WHERE m.user_id IS NULL
    UNION ALL
    SELECT 'child wallet ownership', count(*) FROM core.child_wallets w
    JOIN core.groups g ON g.id=w.group_id
    LEFT JOIN core.group_members m ON m.group_id=g.id AND m.user_id=w.user_id
    LEFT JOIN core.accounts a ON a.id=w.allowance_account_id
    LEFT JOIN core.group_members p ON p.group_id=g.id AND p.user_id=a.user_id
    WHERE g.group_type<>'FAMILY' OR m.is_child_profile IS DISTINCT FROM true
       OR p.role IS NULL OR p.role NOT IN ('OWNER','ADMIN') OR p.is_child_profile
    UNION ALL
    SELECT 'group expense split projection', count(*) FROM core.group_expenses e
    LEFT JOIN tx t ON t.id=e.personal_transaction_id
    CROSS JOIN LATERAL (SELECT sum(s.amount) AS shared, count(*) FILTER (WHERE m.user_id IS NULL) AS bad_members
        FROM core.group_expense_splits s
        LEFT JOIN core.group_members m ON m.group_id=e.group_id AND m.user_id=s.user_id
        WHERE s.expense_id=e.id) x
    WHERE e.financial_purpose='MEMBER_SPLIT' AND (x.shared IS DISTINCT FROM e.amount
       OR x.bad_members<>0 OR t.amount IS DISTINCT FROM e.amount
       OR t.user_id IS DISTINCT FROM e.paid_by_user_id OR t.account_id IS DISTINCT FROM e.source_account_id
       OR EXISTS (SELECT 1 FROM core.personal_report_entries r WHERE r.id=t.id))
    UNION ALL
    SELECT 'group settlement linkage', count(*) FROM core.group_settlements s
    LEFT JOIN tx o ON o.id=s.outgoing_transaction_id LEFT JOIN tx i ON i.id=s.incoming_transaction_id
    LEFT JOIN core.accounts a ON a.id=s.from_account_id
    WHERE a.user_id IS DISTINCT FROM s.from_user_id
       OR (s.status='PENDING' AND (o.id IS NOT NULL OR i.id IS NOT NULL))
       OR (s.status='CONFIRMED' AND (o.amount IS DISTINCT FROM s.amount OR i.amount IS DISTINCT FROM s.amount
           OR o.user_id IS DISTINCT FROM s.from_user_id OR i.user_id IS DISTINCT FROM s.to_user_id
           OR o.type IS DISTINCT FROM 'EXPENSE' OR i.type IS DISTINCT FROM 'INCOME'
           OR o.is_excluded_from_report IS DISTINCT FROM true OR i.is_excluded_from_report IS DISTINCT FROM true))
    UNION ALL
    SELECT 'child wallet balance and deposits', count(*) FROM core.child_wallets w
    CROSS JOIN LATERAL (
        SELECT coalesce(sum(CASE WHEN r.description LIKE '[INCOME_DEPOSIT] %' THEN r.amount ELSE -r.amount END),0) AS balance,
               count(*) FILTER (WHERE r.description LIKE '[INCOME_DEPOSIT] %'
                   AND (t.account_id IS DISTINCT FROM w.allowance_account_id
                        OR t.amount IS DISTINCT FROM r.amount OR t.user_id IS DISTINCT FROM r.responded_by_user_id
                        OR t.type IS DISTINCT FROM 'EXPENSE')) AS bad_deposits
        FROM core.child_spend_requests r LEFT JOIN tx t ON t.id=r.transaction_id
        WHERE r.wallet_id=w.id AND r.status='APPROVED'
    ) x WHERE w.balance IS DISTINCT FROM x.balance OR x.bad_deposits<>0
    UNION ALL
    SELECT 'notification references and read status', count(*)
    FROM core.notifications n
    LEFT JOIN core.budgets b ON b.id::text=n.data::jsonb->>'budgetId'
    LEFT JOIN core.schedules s ON s.id::text=n.data::jsonb->>'scheduleId'
    WHERE (n.data::jsonb->>'fixture'='budget'
           AND (b.user_id IS DISTINCT FROM n.user_id
                OR n.type IS DISTINCT FROM CASE b.status WHEN 'WARNING' THEN 'BUDGET_ALERT'
                       WHEN 'EXCEEDED' THEN 'BUDGET_EXCEEDED' END
                OR n.is_read IS DISTINCT FROM (n.read_at IS NOT NULL)))
       OR (n.data::jsonb->>'fixture'='schedule'
           AND (s.user_id IS DISTINCT FROM n.user_id OR n.type <> 'RECURRING_DUE'
                OR n.is_read IS DISTINCT FROM (n.read_at IS NOT NULL)))
    UNION ALL
    SELECT 'duplicate schedule occurrences', count(*) FROM (
        SELECT schedule_id,scheduled_date FROM core.schedule_occurrences
        GROUP BY 1,2 HAVING count(*)>1
    ) duplicates
    UNION ALL
    SELECT 'schedule transaction linkage', count(*) FROM core.schedule_occurrences o
    JOIN core.schedules s ON s.id = o.schedule_id LEFT JOIN tx t ON t.id=o.transaction_id
    WHERE o.status='EXECUTED' AND (t.amount IS DISTINCT FROM s.template_amount
       OR t.user_id IS DISTINCT FROM s.user_id OR t.account_id IS DISTINCT FROM s.template_account_id
       OR t.occurred_date IS DISTINCT FROM o.actual_execution_date OR t.source IS DISTINCT FROM 'RECURRING')
    UNION ALL
    SELECT 'schedule cursor and counts', count(*) FROM core.schedules s CROSS JOIN LATERAL (
        SELECT count(*) FILTER (WHERE status='EXECUTED') AS executed,
               min(scheduled_date) FILTER (WHERE status='PENDING') AS next_date
        FROM core.schedule_occurrences o WHERE o.schedule_id=s.id
    ) o WHERE s.executed_count IS DISTINCT FROM o.executed OR s.next_occurrence_date IS DISTINCT FROM o.next_date
)
SELECT invariant, errors FROM checks ORDER BY invariant;
