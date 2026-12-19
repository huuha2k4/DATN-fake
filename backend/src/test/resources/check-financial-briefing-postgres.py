"""Check production PostgreSQL statements against an isolated synthetic schema."""
from pathlib import Path
import re
import subprocess
import sys


root = Path(__file__).resolve().parents[4]
container = sys.argv[1]


def docker(*args, data=None):
    return subprocess.check_output(["docker", *args], input=data, encoding="utf-8").strip()


if "finora.test=briefing-acceptance" not in docker(
    "ps", "--filter", f"name=^{container}$", "--format", "{{.Labels}}"
):
    raise SystemExit("An isolated container labelled finora.test=briefing-acceptance is required")

user = "'00000000-0000-0000-0000-000000000001'"
job = "'00000000-0000-0000-0000-000000000101'"
retry_job = "'00000000-0000-0000-0000-000000000102'"
now = "TIMESTAMPTZ '2026-12-17 07:59:00+07'"
eight = "TIMESTAMPTZ '2026-12-17 08:00:00+07'"
late = "TIMESTAMPTZ '2026-12-17 12:00:00+07'"
base = root / "backend/src/main/java/com/finance/finance/modules/analytics/service"
snapshot = (base / "FinancialSnapshotService.java").read_text(encoding="utf-8")
service = (base / "DailyBriefingService.java").read_text(encoding="utf-8")
query = next(s.strip() for s in re.findall(r'"""(.*?)"""', snapshot, re.S)
             if "AS income_count" in s)
direct_activity = next(s.strip() for s in re.findall(r'"""(.*?)"""', snapshot, re.S)
                       if "FROM core.goal_contributions g WHERE g.transaction_id=t.id" in s)
query = (query.replace(":principal", user).replace(":start", "'2026-12-16'")
         .replace(":end", "'2026-12-16'"))
claim = next(s.strip() for s in re.findall(r'"""(.*?)"""', service, re.S)
             if "INSERT INTO core.daily_financial_briefings AS previous" in s)
claim = claim.replace("now()", now).replace("clock_timestamp()", now).replace("?", job, 1)
due = next(s.strip() for s in re.findall(r'"""(.*?)"""', service, re.S)
           if "FOR UPDATE OF b,p,u SKIP LOCKED" in s)
inbox = (base.parents[1] / "notification/engine/NotificationInbox.java").read_text(encoding="utf-8")
inbox_sql = re.findall(r'"""(.*?)"""', inbox, re.S)
insert_notice = (next(sql for sql in inbox_sql if "VALUES (?,?,?,left(?,255)" in sql).strip() + "\n"
                 + next(sql for sql in inbox_sql if "ON CONFLICT (user_id,dedup_key)" in sql).strip())
args = (user, "'INSIGHT_GENERATED'", "'NORMAL'", "'Bản tin tài chính hôm nay'",
        "'Mở Finora để xem gợi ý hôm nay.'", "'/dashboard?briefing=today'", "'Xem bản tin'",
        "NULL", "'daily-financial-briefing:2026-12-17'", "NULL")
parts = insert_notice.split("?")
insert_notice = "".join(part + arg for part, arg in zip(parts, (*args, ""), strict=True))
fixture = Path(__file__).with_name("financial-briefing-oracle.sql").read_text(encoding="utf-8")
migrations = root / "backend/src/main/resources/db/migration"
migration = "\n".join(next(migrations.glob(f"V{version}__*.sql")).read_text(encoding="utf-8")
                      for version in (87, 88)).replace("clock_timestamp()", now)
test_sql = f"""
BEGIN;
{fixture}
{migration}
INSERT INTO core.financial_briefing_preferences SELECT id,true,true FROM core.users;
{query.replace(':includeGroupShares', 'true')};
{query.replace(':includeGroupShares', 'false')};
{query.replace(':includeGroupShares', 'false')} {direct_activity};
{claim};
{claim.replace(job, retry_job)};
UPDATE core.daily_financial_briefings SET status='FAILED',cooldown_until={eight} WHERE id={job};
{claim.replace(job, retry_job)};
UPDATE core.financial_briefing_preferences SET enabled=false WHERE user_id<>{user};
{claim.replace(job, retry_job).replace(now, late)};
UPDATE core.daily_financial_briefings SET status='READY' WHERE id={job} AND status='GENERATING';
SELECT count(*) FROM ({due.replace('now()', late)}) AS stale_completion;
UPDATE core.daily_financial_briefings SET status='READY',insight='{{"observation":"test"}}' WHERE id={retry_job};
SELECT count(*) FROM ({due.replace('now()', now)}) AS before_eight;
SELECT count(*) FROM ({due.replace('now()', eight)}) AS at_eight;
SELECT count(*) FROM ({due.replace('now()', late)}) AS catchup;
UPDATE core.financial_briefing_preferences SET notify_at_eight=false WHERE user_id={user};
SELECT count(*) FROM ({due.replace('now()', eight)}) AS opted_out;
UPDATE core.financial_briefing_preferences SET notify_at_eight=true WHERE user_id={user};
{insert_notice};
{insert_notice};
UPDATE core.daily_financial_briefings SET notified_at={late} WHERE id={retry_job};
SELECT count(*) FROM core.notifications WHERE user_id={user} AND action_url='/dashboard?briefing=today';
SELECT count(*) FROM ({due.replace('now()', late)}) AS after_restart;
ROLLBACK;
"""

observed = docker("exec", "-i", container, "psql", "-XqAt", "-U", "postgres", "-v", "ON_ERROR_STOP=1",
                  "-d", "briefing_oracle", data=test_sql).splitlines()
expected = [
    "600000|170000|2|4",
    "600000|150000|2|3",
    "500000|80000|1|1",
    "00000000-0000-0000-0000-000000000101|00000000-0000-0000-0000-000000000001|2026-12-17|Asia/Ho_Chi_Minh",
    "00000000-0000-0000-0000-000000000102|00000000-0000-0000-0000-000000000001|2026-12-17|Asia/Ho_Chi_Minh",
    "0",
    "0",
    "1",
    "1",
    "0",
    "1",
    "0",
]
assert observed == expected, (observed, expected)
print("PASS: cashflow exclusions, principal isolation, retry fencing, 08:00 gate, catch-up, opt-out and inbox dedup")
