"""Seed a dedicated Finora PostgreSQL database after Flyway."""
import argparse
import calendar
import json
from datetime import date, datetime, time, timedelta, timezone
import os
from pathlib import Path
import random
import uuid

import psycopg2
from psycopg2 import sql
from psycopg2.extras import execute_values

from personas import GROUPS, USERS, spending_profiles

ZONE = timezone(timedelta(hours=7))
SEED = 20261124
NAMESPACE = uuid.UUID("ffce9967-ac80-4910-a90f-a71be81f8ec1")
EXTRA = [
    ("duy_tech", "Đặng Hoàng Duy", 36000000, "software_engineer", "VCB"),
    ("hanh_office", "Ngô Thu Hạnh", 18500000, "office_worker", "ACB"),
    ("yen_student", "Lý Hải Yến", 4300000, "college_student", "TPB"),
    ("thao_design", "Võ Minh Thảo", 13400000, "designer_freelance", "VPB"),
    ("son_shop", "Lương Thanh Sơn", 25500000, "business_owner", "STB"),
    ("ngoc_teacher", "Lâm Bích Ngọc", 11500000, "school_teacher", "AGR"),
    ("an_new", "Đỗ Hoài An", 0, None, None),
    ("admin_demo", "Trịnh Minh Quân", 0, None, None),
]
BUDGET_CODES = ("FOOD_DRINK", "SHOPPING", "TRANSPORTATION")


def key(*parts):
    return str(uuid.uuid5(NAMESPACE, ":".join(map(str, parts))))


def month(day, offset=0):
    year, month_index = divmod(day.year * 12 + day.month - 1 + offset, 12)
    return date(year, month_index + 1, 1)


def add(cursor, table, **row):
    query = sql.SQL("INSERT INTO core.{} ({}) VALUES ({})").format(
        sql.Identifier(table), sql.SQL(", ").join(map(sql.Identifier, row)),
        sql.SQL(", ").join([sql.Placeholder()] * len(row)),
    )
    cursor.execute(query, list(row.values()))


class Demo:
    def __init__(self, cursor, day, password_hash, bootstrap_admin, cutoff):
        self.cursor = cursor
        self.day = day
        self.cutoff = cutoff
        self.password_hash = password_hash
        self.bootstrap_admin = bootstrap_admin
        self.months = [month(day, offset) for offset in range(-5, 1)]
        self.first = self.months[0]
        self.created = self.at(self.first - timedelta(days=1))
        self.random = random.Random(SEED)
        self.users = [dict(user) for user in USERS]
        for username, name, salary, profile, bank in EXTRA:
            self.users.append(dict(
                id=key("user", username), username=username, name=name, salary=salary,
                email=f"{username}@finora.demo", persona=profile, bank_code=bank,
                bank_name="Tài khoản thanh toán", is_kid=False,
                initial_bank=salary * 2, initial_cash=salary // 7, initial_momo=salary // 6,
            ))
        self.active = [u for u in self.users if u["persona"] and not u["is_kid"]]
        self.by_name = {u["username"]: u for u in self.users}
        cursor.execute("SELECT code,id FROM core.categories WHERE is_system AND user_id IS NULL ORDER BY id")
        self.categories = dict(cursor.fetchall())
        cursor.execute("SELECT code,id FROM core.banks WHERE is_active ORDER BY id")
        self.banks = dict(cursor.fetchall())
        self.accounts = {}
        self.opening = {}
        self.tx_rows = []
        self.links = []

    def at(self, day, hour=12):
        if day == self.cutoff.date():
            midnight = datetime.combine(day, time.min, ZONE)
            # Keep event ordering and spread today's fixtures over the elapsed part of the day.
            return midnight + (self.cutoff - midnight) * hour / 24
        return datetime.combine(day, time(hour), ZONE)

    def add(self, table, **row):
        add(self.cursor, table, **row)

    def tx(self, owner, wallet, kind, amount, day, label, category=None,
           *, hour=12, target=None, excluded=False, source="MANUAL"):
        transaction = key("transaction", len(self.tx_rows))
        self.tx_rows.append((
            self.at(day, hour), transaction, owner, self.accounts[owner][wallet],
            self.accounts[owner][target] if target else None,
            kind, amount, label, category, excluded, source,
        ))
        return transaction

    def users_and_accounts(self):
        for user in self.users:
            owner = user["id"]
            if self.bootstrap_admin and user["username"] == "admin_demo":
                continue
            premium = user in self.active and user["salary"] >= 13000000
            self.add(
                "users", id=owner, username=user["username"], email=user["email"],
                full_name=user["name"], password_hash=self.password_hash,
                user_status="ACTIVE", system_role="ADMIN" if user["username"] == "admin_demo" else "USER",
                subscription_tier="PREMIUM" if premium else "FREE",
                subscription_expires_at=self.at(self.day + timedelta(days=180)) if premium else None,
                email_verified=True, email_verified_at=self.created,
                date_of_birth=user.get("dob", "1996-08-15"), timezone="Asia/Ho_Chi_Minh",
                language="vi", created_at=self.created, updated_at=self.created,
            )
            if user not in self.active:
                continue
            wallets = [
                ("bank", "BANK", user["bank_name"], user["bank_code"], user["initial_bank"]),
                ("cash", "CASH", "Ví tiền mặt", None, user["initial_cash"]),
                ("momo", "E_WALLET", "Ví MoMo", "MOMO", user["initial_momo"]),
            ]
            if user["salary"] >= 13000000:
                wallets.append(("reserve", "BANK", "Tài khoản dự phòng", user["bank_code"], 0))
            self.accounts[owner] = {}
            for order, (wallet, kind, name, bank, opening) in enumerate(wallets):
                account = key("account", owner, wallet)
                self.accounts[owner][wallet] = account
                self.opening[account] = opening
                self.cursor.execute("""
                    INSERT INTO core.accounts
                         (id,user_id,name,type,account_type,bank_id,initial_balance,current_balance,
                          balance,is_included_in_total,is_active,display_order,created_at,updated_at)
                    VALUES (%s,%s,%s,%s,%s,%s,%s::numeric::money,%s::numeric::money,
                            %s,true,true,%s,%s,%s)
                """, (account, owner, name, kind, "BANK_ACCOUNT" if kind == "BANK" else kind,
                      self.banks[bank] if bank else None,
                      opening, opening, opening, order, self.created, self.created))

    def history(self):
        profiles = spending_profiles({code: code for code in self.categories})
        for user in self.active:
            owner, salary = user["id"], user["salary"]
            profile = profiles[user["persona"]]
            for begin in self.months:
                variable = user["persona"] in ("business_owner", "designer_freelance")
                pay = round(salary * self.random.choice((0.88, 0.97, 1.04, 1.16))) if variable else salary
                label = "Doanh thu và thanh toán dự án" if variable else "Thu nhập chính"
                self.tx(owner, "bank", "INCOME", pay, begin, label,
                        "BUSINESS_INCOME" if variable else "SALARY", hour=7)
                for wallet in ("cash", "momo"):
                    self.tx(owner, "bank", "TRANSFER", salary // 12, begin, "Bổ sung tiền chi tiêu",
                            target=wallet, hour=8, excluded=True)
                if "reserve" in self.accounts[owner]:
                    self.tx(owner, "bank", "TRANSFER", salary // 20, begin, "Chuyển tiền dự phòng",
                            target="reserve", hour=8, excluded=True)
            for index in range((self.day - self.first).days + 1):
                day = self.first + timedelta(days=index)
                if day.day == 3:
                    label, amount, code = profile["rent_or_house"]
                    self.tx(owner, "bank", "EXPENSE", min(amount, salary * 36 // 100), day, label, code)
                if day.day in (2, 9, 16, 23):
                    label, amount, code = self.random.choice(profile["living_groceries"])
                    self.tx(owner, "bank", "EXPENSE", min(amount, salary // 18), day, label, code, hour=18)
                daily = profile["daily_expenses"]
                label, amount, code = self.random.choice(daily)
                scale = 1.12 if day.weekday() >= 5 else 0.92
                price = round(min(amount, salary // 125) * scale / 1000) * 1000
                wallet = self.random.choices(("bank", "cash", "momo"), weights=(7, 2, 2))[0]
                if wallet != "bank":
                    price = min(price, salary // 350)
                self.tx(owner, wallet, "EXPENSE", price, day, label, code)
                if index % 2 == 0:
                    label, amount, code = self.random.choice(daily)
                    self.tx(owner, "bank", "EXPENSE", min(amount, salary // 220), day, label, code, hour=17)
        self.tx(self.by_name["bao_dev"]["id"], "bank", "EXPENSE", 7500000,
                self.day - timedelta(days=4), "Mua màn hình Dell UltraSharp", "SHOPPING", hour=15)
        self.tx(self.by_name["linh_mkt"]["id"], "bank", "EXPENSE", 4100000,
                self.day - timedelta(days=13), "Đặt vé máy bay cho chuyến đi", "TRAVEL")

    def write_ledger(self):
        balances = dict(self.opening)
        rows = []
        for stamp, tx, owner, account, target, kind, amount, label, code, excluded, source in sorted(self.tx_rows):
            before = balances[account]
            after = before + (amount if kind == "INCOME" else -amount)
            if after < 0:
                raise ValueError(f"Insufficient funds: {account}, {stamp.date()}")
            balances[account] = after
            if target:
                balances[target] += amount
            day = stamp.date()
            rows.append((
                tx, owner, account, target, self.categories[code] if code else None, kind, amount,
                "VND", 1, amount, amount if target else None, stamp, day, label, label, excluded,
                stamp, stamp, before, after, source,
            ))
        execute_values(self.cursor, """
            INSERT INTO core.transactions
                (id,user_id,account_id,to_account_id,category_id,type,amount,currency_code,
                 exchange_rate,base_amount,to_amount,occurred_at,occurred_date,note,description_raw,
                 is_excluded_from_report,created_at,updated_at,balance_before,balance_after,source)
            VALUES %s
        """, rows, page_size=1000)
        for account, balance in balances.items():
            self.cursor.execute("""
                UPDATE core.accounts SET balance=%s,current_balance=%s::numeric::money,updated_at=%s WHERE id=%s
            """, (balance, balance, self.at(self.day), account))


    def goals_and_debts(self):
        goal_names = {
            "software_engineer": "Đổi máy tính làm việc", "business_owner": "Mở rộng cửa hàng",
            "designer_freelance": "Mua bảng vẽ", "college_student": "Học phí tiếng Anh",
            "school_teacher": "Học bổng cho học sinh", "delivery_shipper": "Thay xe máy giao hàng",
        }
        for index, user in enumerate(self.active):
            owner, salary = user["id"], user["salary"]
            bank = self.accounts[owner]["bank"]
            for slot, label in enumerate((goal_names.get(user["persona"], "Quỹ du lịch"), "Quỹ dự phòng")):
                goal = key("goal", owner, slot)
                amount = salary // (16 + slot * 4)
                achieved = slot == 0 and index % 4 == 0
                finished = self.at(self.months[2].replace(day=12), 14)
                self.add(
                    "goals", id=goal, user_id=owner, name=label,
                    goal_type="PURCHASE" if slot == 0 else "EMERGENCY_FUND",
                    target_amount=amount * (3 if achieved else 10), current_amount=3 * amount,
                    status="ACHIEVED" if achieved else "IN_PROGRESS",
                    completed_at=finished.replace(tzinfo=None) if achieved else None,
                    target_date=self.day + timedelta(days=120), created_at=self.created, updated_at=finished,
                )
                for begin in self.months[:3]:
                    day = begin.replace(day=12)
                    tx = self.tx(owner, "bank", "EXPENSE", amount, day,
                                 f"Đóng góp vào mục tiêu: {label}", "SAVINGS_INVESTMENT", hour=14)
                    self.links.append(("goal_contributions", dict(
                        id=key(goal, day), goal_id=goal, transaction_id=tx, amount=amount,
                        source_account_id=bank, contributed_at=self.at(day, 14).replace(tzinfo=None),
                        created_at=self.at(day, 14),
                    )))
            for slot in range(2 if index < 8 else 1):
                debt = key("debt", owner, slot)
                borrowing = (index + slot) % 3 != 0
                name = "Quỹ tín dụng An Phúc" if borrowing else "Người thân trong gia đình"
                principal = salary // 4
                paid = principal if index % 4 == 0 else principal // 3
                overdue = index % 4 == 1
                due = self.day + timedelta(days=-10 if overdue else 45)
                start = self.months[1].replace(day=8)
                paid_on = self.months[2].replace(day=8)
                self.add(
                    "debts", id=debt, user_id=owner, debt_type="BORROWING" if borrowing else "LENDING",
                    counterparty_name=name, creditor_name=name if borrowing else None,
                    debtor_name=name if not borrowing else None, account_id=bank, currency_code="VND",
                    principal_amount=principal, remaining_amount=principal-paid, paid_amount=paid,
                    start_date=start, due_date=due, status=(
                        "PAID_OFF" if paid == principal else "OVERDUE" if overdue else "ACTIVE"
                    ), description="Chi phí học tập" if slot else "Khoản trả góp cá nhân",
                    created_at=self.at(start), updated_at=self.at(paid_on),
                )
                tx = self.tx(owner, "bank", "EXPENSE" if borrowing else "INCOME", paid, paid_on,
                             f"{'Trả nợ' if borrowing else 'Thu nợ'}: {name}",
                             "DEBT_PAYMENT" if borrowing else "DEBT_COLLECTION", hour=16)
                self.links.append(("debt_payments", dict(
                    id=key(debt, paid_on), debt_id=debt, transaction_id=tx, amount=paid,
                    principal_paid=paid, interest_paid=0, account_id=bank, payment_date=paid_on,
                    payment_method="BANK_TRANSFER", created_at=self.at(paid_on, 16),
                )))

    def schedules(self):
        templates = [("Cước Internet", "UTILITIES", 10), ("Gói điện thoại", "UTILITIES", 15),
                     ("Đăng ký thư viện và học liệu", "EDUCATION", 23)]
        for user in self.active:
            owner = user["id"]
            for slot, (label, category, day_number) in enumerate(templates):
                dates = [m.replace(day=day_number) for m in self.months]
                past = [d for d in dates if d <= self.day]
                next_day = next((d for d in dates if d > self.day),
                                month(self.day, 1).replace(day=day_number))
                amount = 100000 + slot * 50000
                self.cursor.execute("""
                    INSERT INTO core.schedules
                       (user_id,schedule_type,name,recurrence_rule,start_date,next_occurrence_date,
                        status,template_transaction_type,template_account_id,template_amount,
                        template_category_id,template_description,template_currency_code,auto_execute,
                        notification_enabled,executed_count,last_executed_at,created_at,updated_at)
                    VALUES (%s,'TRANSACTION',%s,%s,%s,%s,'ACTIVE','EXPENSE',%s,%s,%s,%s,'VND',
                            true,false,%s,%s,%s,%s) RETURNING id
                """, (owner, label, f"FREQ=MONTHLY;BYMONTHDAY={day_number}", dates[0], next_day,
                      self.accounts[owner]["bank"], amount, self.categories[category], label,
                      len(past), self.at(past[-1], 8).replace(tzinfo=None), self.created, self.created))
                schedule = self.cursor.fetchone()[0]
                for day in past:
                    tx = self.tx(owner, "bank", "EXPENSE", amount, day, label, category,
                                 hour=8, source="RECURRING")
                    self.links.append(("schedule_occurrences", dict(
                        schedule_id=schedule, scheduled_date=day, actual_execution_date=day,
                        status="EXECUTED", transaction_id=tx, executed_at=self.at(day, 8).replace(tzinfo=None),
                        created_at=self.at(day, 8).replace(tzinfo=None),
                    )))
                self.links.append(("schedule_occurrences", dict(
                    schedule_id=schedule, scheduled_date=next_day, status="PENDING",
                    created_at=self.at(self.day).replace(tzinfo=None),
                )))

    def budgets(self):
        self.cursor.execute("""
            SELECT user_id, date_trunc('month',occurred_date)::date, category_id, sum(amount), count(*)
            FROM core.personal_report_entries WHERE type='EXPENSE' GROUP BY 1,2,3
        """)
        actual = {(user, begin, category): (int(amount), count)
                  for user, begin, category, amount, count in self.cursor.fetchall()}
        quarter = month(self.day, -((self.day.month - 1) % 3))
        periods = [(m, m, "MONTHLY") for m in self.months]
        periods.append((quarter, month(quarter, 2), "QUARTERLY"))
        for index, user in enumerate(self.active):
            owner = user["id"]
            for begin, end, period in periods:
                budget = key("budget", owner, begin, period)
                months = [m for m in self.months if begin <= m <= end]
                end_day = end.replace(day=calendar.monthrange(end.year, end.month)[1])
                items = []
                for code in BUDGET_CODES:
                    values = [actual.get((owner, m, self.categories[code]), (0, 0)) for m in months]
                    spent = sum(amount for amount, _ in values)
                    count = sum(count for _, count in values)
                    limit = max(10000, round(spent * (1.55, 1.13, 0.83)[index % 3]))
                    items.append((code, spent, count, limit, 100 * spent / limit))
                spent = sum(item[1] for item in items)
                limit = sum(item[3] for item in items)
                percent = 100 * spent / limit
                status = ("COMPLETED" if end_day < self.day else "EXCEEDED" if percent > 100
                          else "WARNING" if percent >= 80 else "ON_TRACK")
                name = (f"Sinh hoạt tháng {begin:%m/%Y}" if period == "MONTHLY"
                        else f"Sinh hoạt quý {(begin.month - 1) // 3 + 1}/{begin.year}")
                self.add(
                    "budgets", id=budget, user_id=owner, name=name, amount=limit, total_amount=limit,
                    spent_amount=spent, remaining_amount=limit-spent, percentage_used=percent,
                    status=status, period_type=period, start_date=begin, end_date=end_day,
                    last_calculated_at=self.at(self.day).replace(tzinfo=None),
                    created_at=self.at(begin), updated_at=self.at(self.day),
                )
                for code, spent, count, limit, percent in items:
                    self.add(
                        "budget_items", id=key(budget, code), budget_id=budget, category_id=self.categories[code],
                        allocated_amount=limit, amount=limit, spent_amount=spent, remaining=limit-spent,
                        percentage_used=percent, transaction_count=count,
                        alert_level="CRITICAL" if percent > 100 else "WARNING" if percent >= 80 else "OK",
                        last_calculated_at=self.at(self.day).replace(tzinfo=None),
                        created_at=self.at(begin), updated_at=self.at(self.day),
                    )


    def groups(self):
        groups = [*GROUPS]
        for index, (name, kind, names) in enumerate((
            ("Đồng nghiệp cuối tuần", "PROJECT", ("hanh_office", "duy_tech", "thao_design", "tuan_office")),
            ("Tủ sách cho em", "OTHER", ("ngoc_teacher", "ha_teacher", "yen_student", "son_shop")),
        )):
            members = [dict(user_id=self.by_name[n]["id"], role="OWNER" if i == 0 else "MEMBER", is_kid=False)
                       for i, n in enumerate(names)]
            groups.append(dict(id=key("group", index), name=name, type=kind,
                               owner_id=members[0]["user_id"], members=members))
        topics = {
            "FAMILY": ("Tiền đi chợ tuần này mình để ở quỹ nhé.", "Để em kiểm tra hóa đơn sau bữa tối."),
            "COUPLE": ("Cuối tuần mình thử quán mới gần nhà nhé?", "Được, mình xem lại khoản dành cho cuối tuần."),
            "ROOMMATE": ("Nhà mình sắp đến hạn đóng Internet.", "Tớ kiểm tra hóa đơn rồi gửi cả phòng."),
            "TRAVEL": ("Mình chốt chỗ ở cho chuyến đi chưa?", "Tớ đang so sánh giá phòng, tối gửi lại nhé."),
            "PROJECT": ("Mọi người thống nhất mức chi cho buổi gặp nhé.", "Mình sẽ tổng hợp vào chiều thứ Sáu."),
            "OTHER": ("Tuần này mình kiểm lại các khoản đã góp nhé.", "Mình đối chiếu cùng, có gì nhắn ở đây."),
        }
        for group in groups:
            gid, owner = group["id"], group["owner_id"]
            adults = [m["user_id"] for m in group["members"] if not m["is_kid"]]
            self.add("groups", id=gid, name=group["name"], group_type=group["type"], owner_id=owner,
                     base_currency="VND", status="ACTIVE", created_at=self.created, updated_at=self.created)
            for member in group["members"]:
                self.add("group_members", group_id=gid, user_id=member["user_id"], role=member["role"],
                         is_child_profile=member["is_kid"], joined_at=self.created)
            splits_enabled = group["type"] in ("ROOMMATE", "TRAVEL")
            self.add(
                "group_finance_configs", group_id=gid, allow_member_splits=splits_enabled,
                allow_debt_simplification=splits_enabled, created_at=self.created, updated_at=self.created,
            )
            if splits_enabled:
                self.member_split(gid, adults)
            fund = key(gid, "fund")
            contribution = 240000
            expense = 180000
            # Each month has two contributions and one shared purchase from the fund.
            total_in = 0
            total_out = 0
            for begin in self.months:
                day = begin.replace(day=1)
                for member in adults[:2]:
                    tx = self.tx(member, "bank", "EXPENSE", contribution, day,
                                 f"Nộp quỹ nhóm: {group['name']}", "OTHER_EXPENSE", hour=16, excluded=True)
                    self.links.append(("group_fund_contributions", dict(
                        id=key(fund, member, day), fund_id=fund, contributor_user_id=member,
                        source_account_id=self.accounts[member]["bank"], personal_transaction_id=tx,
                        amount=contribution, contributed_at=day, source_type="MANAGED_ACCOUNT",
                        status="CONFIRMED", confirmed_by_user_id=member,
                        confirmed_at=self.at(day, 16).replace(tzinfo=None), created_at=self.at(day, 16),
                    )))
                    total_in += contribution
                day = begin.replace(day=5)
                if day > self.day:
                    continue
                shared = key(gid, "fund-expense", day)
                self.add(
                    "group_expenses", id=shared, group_id=gid, description="Chi từ quỹ sinh hoạt chung",
                    amount=expense, currency="VND", paid_by_user_id=owner, category_id=self.categories["FOOD_DRINK"],
                    split_method="EQUAL", expense_date=day, created_by_user_id=owner,
                    payment_source="GROUP_FUND", financial_purpose="FUND_EXPENSE",
                    created_at=self.at(day), updated_at=self.at(day),
                )
                total_out += expense
                self.add(
                    "transaction_comments", id=key(shared, "comment"), group_id=gid,
                    commentable_type="GROUP_EXPENSE", commentable_id=shared, user_id=adults[1],
                    content="Mình đã xem lại và đồng ý ghi vào khoản chi chung.",
                    created_at=self.at(day, 18), updated_at=self.at(day, 18),
                )
            self.add("group_funds", id=fund, group_id=gid, currency="VND", balance=total_in-total_out,
                     created_at=self.created, updated_at=self.at(self.day))
            for index in range(76):
                first, second = topics[group["type"]]
                day = self.day - timedelta(days=3 * (37-index//2))
                member = adults[index % len(adults)]
                stamp = self.at(day, 18 + index % 2)
                message = key(gid, "message", index)
                self.add("group_messages", id=message, group_id=gid, sender_id=member, message_type="TEXT",
                         content=first if index % 2 == 0 else second, created_at=stamp, updated_at=stamp)
                self.add("group_message_reads", message_id=message,
                         user_id=adults[(index+1) % len(adults)], read_at=stamp + timedelta(minutes=20))
            invited = self.by_name["an_new"]["id"]
            if group["type"] == "PROJECT":
                self.add(
                    "group_invitations", id=key(gid, invited), group_id=gid, inviter_id=owner,
                    invitee_id=invited, role="MEMBER", status="PENDING",
                    created_at=self.at(self.day), updated_at=self.at(self.day),
                )
            if group["type"] == "FAMILY":
                self.children(gid, owner)

    def member_split(self, group, members):
        payer = members[0]
        share = 120000
        amount = share * len(members)
        day = self.day - timedelta(days=7)
        expense_id = key(group, "split")
        tx = self.tx(payer, "bank", "EXPENSE", amount, day,
                     "Trả trước buổi gặp của nhóm", "FOOD_DRINK", hour=18)
        self.links.append(("group_expenses", dict(
            id=expense_id, group_id=group, description="Buổi gặp cuối tuần", amount=amount,
            currency="VND", paid_by_user_id=payer, category_id=self.categories["FOOD_DRINK"],
            split_method="EQUAL", expense_date=day, created_by_user_id=payer,
            payment_source="PERSONAL_ACCOUNT", financial_purpose="MEMBER_SPLIT",
            source_account_id=self.accounts[payer]["bank"], personal_transaction_id=tx,
            created_at=self.at(day, 18), updated_at=self.at(day, 18),
        )))
        for member in members:
            self.links.append(("group_expense_splits", dict(
                id=key(expense_id, member), expense_id=expense_id, user_id=member, amount=share,
            )))
        for index, member in enumerate(members[1:3]):
            confirmed = index == 1
            day = self.day - timedelta(days=3-index)
            paid = share // 2 if confirmed else share
            settlement = dict(
                id=key(group, "settlement", member), group_id=group, from_user_id=member, to_user_id=payer,
                from_account_id=self.accounts[member]["bank"], amount=paid, currency="VND",
                settlement_date=day, status="CONFIRMED" if confirmed else "PENDING",
                created_at=self.at(day),
            )
            if confirmed:
                settlement.update(
                    to_account_id=self.accounts[payer]["bank"], confirmed_at=self.at(day),
                    outgoing_transaction_id=self.tx(member, "bank", "EXPENSE", paid, day,
                        "Thanh toán công nợ nhóm", "OTHER_EXPENSE", excluded=True),
                    incoming_transaction_id=self.tx(payer, "bank", "INCOME", paid, day,
                        "Nhận thanh toán công nợ nhóm", "OTHER_INCOME", excluded=True),
                )
            self.links.append(("group_settlements", settlement))

    def children(self, group, parent):
        for user in self.users:
            if not user["is_kid"]:
                continue
            child = user["id"]
            wallet = key("child-wallet", child)
            allowance = 100000 if user["username"] == "bin_kid" else 70000
            self.add(
                "child_wallets", id=wallet, group_id=group, child_name=user["name"],
                date_of_birth=user["dob"], user_id=child, child_username=user["username"],
                balance=allowance * 4, privacy_level="PARENT_SUPERVISED", weekly_allowance=0,
                require_approval_above=allowance, allowance_source="PERSONAL_ACCOUNT",
                allowance_account_id=self.accounts[parent]["bank"], created_at=self.created,
                updated_at=self.at(self.day),
            )
            for week in range(4):
                day = self.day - timedelta(days=2 + week * 7)
                note = f"Tiền tiêu vặt của {user['name']}"
                tx = self.tx(parent, "bank", "EXPENSE", allowance, day, note, "FAMILY", hour=8)
                self.links.append(("child_spend_requests", dict(
                    id=key(wallet, "deposit", week), wallet_id=wallet, amount=allowance,
                    category_id=self.categories["FAMILY"], description=f"[INCOME_DEPOSIT] {note}",
                    status="APPROVED", responded_by_user_id=parent, responded_at=self.at(day, 8),
                    transaction_id=tx, created_at=self.at(day, 8), updated_at=self.at(day, 8),
                )))
            self.add(
                "child_chores", id=key(wallet, "chore"), wallet_id=wallet, title="Dọn góc học tập",
                reward_amount=30000, frequency="ONCE", difficulty="EASY",
                estimated_minutes=20, status="ASSIGNED", created_at=self.at(self.day), updated_at=self.at(self.day),
            )
            self.add(
                "child_spend_requests", id=key(wallet, "request"), wallet_id=wallet, amount=45000,
                category_id=self.categories["EDUCATION"], description="Xin mua vở và bút đi học",
                status="PENDING", created_at=self.at(self.day), updated_at=self.at(self.day),
            )

    def notifications(self):
        self.cursor.execute("""
            SELECT id,user_id,name,status,percentage_used FROM core.budgets
            WHERE start_date=%s AND period_type='MONTHLY' AND status IN ('WARNING','EXCEEDED')
        """, (month(self.day),))
        stamp = self.at(self.day, 10).replace(tzinfo=None)
        for budget, owner, name, status, percent in self.cursor.fetchall():
            exceeded = status == "EXCEEDED"
            kind = "BUDGET_EXCEEDED" if exceeded else "BUDGET_ALERT"
            self.add(
                "notifications", id=key("budget-notice", budget), user_id=owner, type=kind,
                priority="HIGH" if exceeded else "NORMAL",
                title="Vượt ngân sách" if exceeded else "Ngân sách sắp chạm hạn mức",
                body=f"{name} đã sử dụng {percent:.0f}% hạn mức.",
                action_url="/budget", action_text="Xem ngân sách",
                data=json.dumps({"fixture": "budget", "budgetId": budget}), is_read=not exceeded,
                read_at=None if exceeded else stamp, created_at=stamp,
            )

        owner = self.by_name["bao_dev"]["id"]
        self.cursor.execute("""
            SELECT id,name,next_occurrence_date FROM core.schedules
            WHERE user_id=%s ORDER BY next_occurrence_date,id LIMIT 1
        """, (owner,))
        schedule, name, due = self.cursor.fetchone()
        self.add(
            "notifications", id=key("schedule-notice", schedule), user_id=owner, type="RECURRING_DUE",
            title="Sắp đến hạn giao dịch định kỳ", body=f"{name} dự kiến ngày {due:%d/%m/%Y}.",
            action_text="Xem lịch", action_url="/schedules",
            data=json.dumps({"fixture": "schedule", "scheduleId": schedule}), is_read=True,
            read_at=stamp, created_at=stamp,
        )

    def feedback(self):
        self.add(
            "feedbacks", id=key("feedback", "budget"), user_id=self.by_name["bao_dev"]["id"],
            title="Lọc ngân sách theo quý", content="Mong có thể chọn kỳ khi xem lại chi phí sinh hoạt.",
            created_at=self.at(self.day), updated_at=self.at(self.day),
        )

    def seed(self):
        self.users_and_accounts()
        self.history()
        self.goals_and_debts()
        self.schedules()
        self.groups()
        self.write_ledger()
        for table, row in self.links:
            self.add(table, **row)
        self.budgets()
        self.notifications()
        self.feedback()


def guard(cursor):
    cursor.execute("""
        SELECT d.datname, current_setting('finora.demo_database', true), EXISTS (
            SELECT 1 FROM pg_db_role_setting s WHERE s.setdatabase=d.oid AND s.setrole=0
            AND s.setconfig @> ARRAY['finora.demo_database=isolated-v1']
        )
        FROM pg_database d WHERE d.datname=current_database()
    """)
    if cursor.fetchone() != ("finora_demo", "isolated-v1", True):
        raise SystemExit("Refusing database without the isolated Finora demo marker.")
    cursor.execute("SELECT max(version::int) FROM core.flyway_schema_history WHERE success AND version ~ '^[0-9]+$'")
    if (cursor.fetchone()[0] or 0) < 86:
        raise SystemExit("Run Finora backend migrations through V86 before seeding.")


def verify(cursor):
    cursor.execute(Path(__file__).with_name("verify.sql").read_text(encoding="utf-8"))
    for name, count in cursor.fetchall():
        print(f"{name}: {count}")
        if count:
            raise ValueError(f"Invariant failed: {name}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("seed", "verify"))
    cutoff = datetime.now(ZONE)
    parser.add_argument("--as-of", type=date.fromisoformat, default=os.environ.get("DEMO_DATE") or cutoff.date())
    args = parser.parse_args()
    password = os.environ.get("FINORA_DEMO_PASSWORD", "")
    if args.as_of > cutoff.date():
        parser.error("--as-of cannot be in the future")
    if args.action == "seed" and not 12 <= len(password.encode()) <= 72:
        parser.error("Set FINORA_DEMO_PASSWORD to a local demo password of 12–72 bytes.")
    if any(os.environ.get(name, "").lower().find("prod") >= 0
           for name in ("SPRING_PROFILES_ACTIVE", "APP_ENV", "ENVIRONMENT")):
        parser.error("Production environment is not allowed.")
    with psycopg2.connect(
        dbname="finora_demo", host=os.environ["FINORA_DEMO_DB_HOST"],
        port=os.environ.get("FINORA_DEMO_DB_PORT", "5432"), user="postgres",
        password=os.environ["FINORA_DEMO_DB_PASSWORD"], connect_timeout=5,
    ) as connection, connection.cursor() as cursor:
        if args.action == "verify":
            cursor.execute("SET TRANSACTION READ ONLY")
        guard(cursor)
        if args.action == "verify":
            cursor.execute("SELECT to_regclass('finora_demo_control.seed_run')")
            if cursor.fetchone()[0] is None:
                raise SystemExit("Demo data has not been initialized.")
            verify(cursor)
            return

        # Serialize first-time runs and keep the marker in the same transaction as all fixtures.
        cursor.execute("SELECT pg_advisory_xact_lock(20261124)")
        cursor.execute("SELECT to_regclass('finora_demo_control.seed_run')")
        if cursor.fetchone()[0] is not None:
            print("Demo already seeded. Use verify or start a fresh demo volume.")
            return
        cursor.execute("""
            SELECT username,email,system_role,
                   password_hash=crypt(%s,password_hash) AND deleted_at IS NULL
            FROM core.users
        """, (password,))
        existing = cursor.fetchall()
        bootstrap = [("admin_demo", "admin_demo@finora.demo", "ADMIN", True)]
        if existing not in ([], bootstrap):
            raise SystemExit("Expected zero users or only the matching isolated bootstrap administrator.")
        cursor.execute("SELECT crypt(%s, gen_salt('bf', 12))", (password,))
        demo = Demo(cursor, args.as_of, cursor.fetchone()[0], bool(existing), cutoff)
        demo.seed()
        cursor.execute("CREATE SCHEMA finora_demo_control")
        cursor.execute("CREATE TABLE finora_demo_control.seed_run (as_of date NOT NULL, seed bigint NOT NULL)")
        cursor.execute("INSERT INTO finora_demo_control.seed_run VALUES (%s,%s)", (args.as_of, SEED))
        verify(cursor)
        print(f"Seeded {len(demo.users)} users and {len(demo.tx_rows)} transactions as of {args.as_of}.")


if __name__ == "__main__":
    main()
