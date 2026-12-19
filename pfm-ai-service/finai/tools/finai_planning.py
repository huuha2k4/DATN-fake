"""Bounded READ plans for finite, independently verifiable obligations."""
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from contextvars import ContextVar, copy_context
from dataclasses import dataclass
from decimal import Decimal, ROUND_CEILING
from threading import BoundedSemaphore

from finai.conversation.finai_claims import evidence_scope, require_metric, require_window
from finai.conversation.finai_intent_context import fold, selectors
from finai.conversation.finai_publication import active_observation
from finai.security.finai_read_safety import (UNVERIFIED_REPLY, amount_line, calendar_events, debt_rows, mapping, money, number,
                               overview_facets_match, period_label, receipt_refs, safe_label, verified_reply, wire_key)
from finai.tools.finai_recipes import CATEGORY, PERIOD
from finai.agent.action_dialog import amounts


turn_cancelled = ContextVar("finai_plan_cancelled", default=None)
# The experiment can add at most two concurrent outbound READs across the service.
_parallel_slots = BoundedSemaphore(2)

SUM = re.compile(rf"(?:chi tieu danh muc )?({CATEGORY}) va ({CATEGORY}) ({PERIOD}) cong lai bao nhieu")
COMPARE = re.compile(rf"so sanh tong chi ({CATEGORY}) va ({CATEGORY}) ({PERIOD}) (?:voi|so voi) ({PERIOD})")
GOAL = re.compile(r"(?:co \d+ muc tieu,? )?neu moi thang de danh (\d+(?:[.,]\d+)?\s*(?:k|cu|trieu|nghin|dong))"
                  r" cho (?:quy|muc tieu) ([\w -]{1,70}) thi con bao lau")
AGGREGATE = re.compile(rf"(?:cho toi |xem )?tong quan(?: tai chinh)? ({PERIOD}),? gom (.+)")
CALENDAR = re.compile(rf"lich nhac va no den han ({PERIOD}) (?:co gi,? kiem tra ca hai|co bao nhieu tung loai)")
GROUP = re.compile(rf"(?:xem )?so du quy nhom ([\w -]{{1,70}}) va (?:tong chi|chi tieu) ca nhan ({PERIOD})")


@dataclass(frozen=True)
class Node:
    key: str
    tool: str
    arguments: dict
    after: str | None = None


@dataclass(frozen=True)
class Plan:
    kind: str
    nodes: tuple[Node, ...]
    label: str | None = None
    assumption: Decimal | None = None
    categories: tuple[str, ...] = ()


def compile_plan(intent, question, clock, parse_period, calendar_period):
    if (len(intent.clauses) != 1 or intent.clauses[0].polarity != "AFFIRM"
            or intent.clauses[0].act not in {"READ", "CLARIFY"}):
        return None
    text = fold(question).strip().rstrip("?!. ")

    def cashflow(bounds, category=None):
        return {"fromDate": bounds[0], "toDate": bounds[1], "sections": ["cashflow"], "timezone": clock.timezone,
                **({"categoryName": category} if category else {})}

    if match := COMPARE.fullmatch(text):
        labels = [selectors(part).get("category") for part in match.groups()[:2]]
        windows = [parse_period(raw, clock) for raw in match.groups()[2:]]
        if (all(labels) and len(set(labels)) == 2 and all(window and window[0] <= window[1] for window in windows)
                and windows[0] != windows[1]):
            return Plan("category_comparison", (Node("categories", "get_categories", {"kind": "EXPENSE"}),
                        Node("cashflow", "get_financial_overview", {**cashflow(windows[0]),
                             "comparisonFromDate": windows[1][0], "comparisonToDate": windows[1][1]})),
                        categories=tuple(labels))
    elif match := SUM.fullmatch(text):
        labels = [selectors(part).get("category") for part in match.groups()[:2]]
        bounds = parse_period(match[3], clock)
        if bounds and bounds[0] <= bounds[1] and all(labels) and len(set(labels)) == 2:
            return Plan("category_sum", (Node("categories", "get_categories", {"kind": "EXPENSE"}),
                        Node("cashflow", "get_financial_overview", cashflow(bounds))), categories=tuple(labels))
    elif match := CALENDAR.fullmatch(text):
        bounds = calendar_period(match[1], clock) if parse_period(match[1], clock) else None
        if bounds and bounds[0] <= bounds[1]:
            args = dict(zip(("fromDate", "toDate"), bounds))
            return Plan("calendar", (Node("schedule", "get_schedules", {**args, "page": 1, "pageSize": 50}),
                                     Node("debt_calendar", "get_debts", {**args, "summaryOnly": False})))
    elif match := GROUP.fullmatch(text):
        label, bounds = match[1].strip(), parse_period(match[2], clock)
        if bounds and bounds[0] <= bounds[1] and safe_label(label):
            return Plan("group_and_cashflow", (
                Node("groups", "get_groups", {"page": 1, "pageSize": 50}),
                Node("cashflow", "get_financial_overview", cashflow(bounds)),
                Node("fund", "get_group_finances", {"section": "fund"}, after="groups"),
            ), label)
    elif match := AGGREGATE.fullmatch(text):
        terms = {part.strip() for part in re.split(r",\s*|\s+va\s+", match[2])}
        if "no hien tai" in terms:
            terms.remove("no hien tai")
            terms.add("no dang mo")
        tools = {"tong tai san": "get_accounts", "ngan sach hien tai": "get_budgets", "muc tieu hien tai": "get_goals",
                 "no dang mo": "get_debts", "tung vi": "get_accounts"}
        if not {"thu", "chi"} <= terms or not terms <= {"thu", "chi", *tools} or len(terms) < 3:
            return None
        bounds = parse_period(match[1], clock)
        if bounds and bounds[0] <= bounds[1]:
            nodes = [Node("cashflow", "get_financial_overview", cashflow(bounds))]
            for term, tool in tools.items():
                if term in terms:
                    key = {"no dang mo": "open_debts", "tung vi": "wallets"}.get(term, tool)
                    args = {"summaryOnly": key not in {"open_debts", "wallets", "get_goals", "get_budgets"}}
                    if key == "get_budgets":
                        year, month, _ = clock.currentMonthStart.split("-")
                        args.update(periodType="MONTHLY", year=int(year), month=int(month))
                    nodes.append(Node(key, tool, args))
            return Plan("overview", tuple(nodes))
    elif match := GOAL.fullmatch(text):
        stake = amounts(match[1])
        if len(stake) == 1 and 0 < stake[0] <= 10**18 and safe_label(match[2]):
            return Plan("goal_scenario", (Node("goal", "get_goals", {"summaryOnly": False}),), match[2], stake[0])
    return None


def validate_plan(plan, registry):
    if not 1 <= len(plan.nodes) <= 6 or len({node.key for node in plan.nodes}) != len(plan.nodes):
        raise ValueError("Invalid node cap or duplicate node ID")
    levels = {}
    canonical = set()
    for node in plan.nodes:
        spec = registry.get(node.tool)
        if spec is None or spec.mode != "READ" or node.after and node.after not in levels:
            raise ValueError("Invalid tool or dependency")
        levels[node.key] = 1 if node.after is None else levels[node.after] + 1
        if levels[node.key] > 4:
            raise ValueError("Dependency cap exceeded")
        if node.after:
            source = next(item for item in plan.nodes if item.key == node.after)
            if (node.tool, source.tool) != ("get_group_finances", "get_groups") or "groupId" in node.arguments:
                raise ValueError("Invalid dependency binding")
            pending = {**node.arguments, "groupId": "00000000-0000-0000-0000-000000000000"}
        else:
            pending = node.arguments
        key = wire_key(node.tool, spec.args_model.model_validate(pending).model_dump(exclude_none=True))
        if key in canonical:
            raise ValueError("Duplicate effective READ")
        canonical.add(key)


def resolve_group(entry, label):
    envelope = mapping(entry.data)
    rows = envelope.get("content")
    if not isinstance(rows, list) or envelope.get("totalElements") != len(rows):
        return None
    candidates = [(row.get("id"), safe_label(row.get("name"))) for row in rows if isinstance(row, dict)]
    matches = [(key, name) for key, name in candidates if key and name and fold(name) == label]
    return matches[0] if len(matches) == 1 else None


def execute_plan(plan, registry, memo, request, deadline, timeout_error, tool_error, access_error):
    validate_plan(plan, registry)
    pending = list(plan.nodes)
    finished = {}
    failed = {}
    cancellation = turn_cancelled.get()

    def stopped():
        return (cancellation is not None and cancellation.is_set()) or time.monotonic() >= deadline

    def fetch(node, args):
        if stopped():
            raise timeout_error("Complex READ deadline expired")
        return request(node.tool, args, deadline)

    parallel = os.getenv("FINAI_P4_PARALLEL_READ", "false") == "true"
    waves = 0
    while pending:
        if stopped():
            raise timeout_error("Complex READ deadline expired")
        ready = [node for node in pending if node.after is None or node.after in finished or node.after in failed]
        pair = len(ready) > 1 and parallel and _parallel_slots.acquire(blocking=False)
        batch = ready[:2] if pair else ready[:1]
        try:
            work = []
            for node in batch:
                pending.remove(node)
                args = node.arguments
                if node.after:
                    source = finished.get(node.after)
                    match = resolve_group(source, plan.label) if source else None
                    if match is None:
                        failed[node.key] = "dependency"
                        continue
                    args = {**args, "groupId": str(match[0])}
                args = registry[node.tool].args_model.model_validate(args).model_dump(exclude_none=True)
                work.append((node, args))

            def accept(node, args, supply):
                try:
                    if stopped():
                        raise timeout_error("Complex READ deadline expired")
                    result, _ = memo.call(node.tool, args, supply)
                    if stopped():
                        raise timeout_error("Complex READ deadline expired")
                    if not memo.accepted(node.tool, result):
                        raise tool_error("Complex READ unavailable")
                    finished[node.key] = memo.evidence[wire_key(node.tool, args)]
                except access_error:
                    raise
                except timeout_error:
                    if stopped():
                        raise
                    failed[node.key] = "timeout"
                except tool_error:
                    failed[node.key] = "error"

            if pair and len(work) == 2:
                waves += 1
                with ThreadPoolExecutor(max_workers=2) as pool:
                    futures = [pool.submit(copy_context().run, fetch, node, args) for node, args in work]
                    for (node, args), future in zip(work, futures):
                        accept(node, args, future.result)
            else:
                for node, args in work:
                    accept(node, args, lambda: fetch(node, args))
        finally:
            if pair:
                _parallel_slots.release()
    return finished, failed, waves


def category_inputs(entry, profiles, selected):
    data, args = mapping(entry.data), entry.arguments
    profile, period_key, from_key, to_key = profiles
    bounds = (args.get(from_key), args.get(to_key))
    period = period_label(data.get(period_key), bounds)
    rows = mapping(data.get(profile)).get("byCategory")
    if not period or not isinstance(rows, list) or not overview_facets_match(entry):
        return None
    by_id = {}
    with evidence_scope(entry.facets):
        try:
            require_window(profile, bounds, "PRINCIPAL")
            for index, row in enumerate(rows):
                row = mapping(row)
                identity, value = row.get("categoryId"), number(row.get("totalAmount"))
                if not identity or identity in by_id or value is None or value < 0:
                    return None
                require_metric("totalAmount", value, "MONEY", "VND", profile, row=index)
                by_id[identity] = (row.get("categoryName"), value)
        except ValueError:
            return None
    components = []
    for name, identity in selected:
        actual_name, value = by_id.get(identity, (name, Decimal(0)))
        if actual_name != name:
            return None
        components.append((name, value))
    return period, components


def render_category_plan(plan, entries):
    discovery, aggregate = entries["categories"], entries["cashflow"]
    if not isinstance(discovery.data, list):
        return UNVERIFIED_REPLY
    selected = []
    for name in plan.categories:
        candidates = [(row["name"], row["id"]) for row in discovery.data if isinstance(row, dict)
                      and row.get("id") and safe_label(row.get("name")) and fold(row["name"]) == fold(name)]
        if len(candidates) != 1:
            return UNVERIFIED_REPLY
        selected.extend(candidates)
    if len({identity for _, identity in selected}) != 2:
        return UNVERIFIED_REPLY
    first = category_inputs(aggregate, ("cashflow", "period", "fromDate", "toDate"), selected)
    if not first:
        return UNVERIFIED_REPLY
    period, components = first
    proofs = receipt_refs(aggregate) | receipt_refs(discovery)
    detail = " + ".join(f"{name} {money(value)}" for name, value in components)
    total = sum(value for _, value in components)
    answer = f"{period}, tổng chi hai danh mục là {money(total)} ({detail})."
    if plan.kind == "category_comparison":
        other = category_inputs(aggregate, ("comparisonCashflow", "comparisonPeriod", "comparisonFromDate",
                                            "comparisonToDate"), selected)
        if not other:
            return UNVERIFIED_REPLY
        next_total = sum(value for _, value in other[1])
        answer += (f"\n{other[0]}, tổng chi cùng hai danh mục là {money(next_total)}."
                   f"\nChênh lệch kỳ đầu trừ kỳ sau là {money(total - next_total)}.")
    observation = active_observation.get()
    if observation is not None:
        observation.paragraph(answer, proofs)
    return answer


def render_plan(plan, completed, failed):
    observation = active_observation.get()

    def status(message):
        if observation is not None:
            observation.paragraph(message, ())
        return message

    if plan.kind in {"category_sum", "category_comparison", "calendar", "goal_scenario"}:
        if failed:
            suffix = "Có nguồn hết thời gian truy vấn." if "timeout" in failed.values() else "Có nguồn chưa xác minh được."
            return status(f"Mình chưa xác minh được đầy đủ các nguồn để tính tổng. {suffix}")
        if plan.kind.startswith("category_"):
            return render_category_plan(plan, completed)
        if plan.kind == "goal_scenario":
            entry = completed["goal"]
            rows = mapping(entry.data).get("goals")
            eligible = [row for row in rows if isinstance(row, dict) and row.get("id") and safe_label(row.get("name"))
                        and fold(row["name"]) in {plan.label, "quy " + plan.label, "muc tieu " + plan.label}]
            if len(eligible) != 1:
                return status("Bạn muốn tính cho mục tiêu nào? Hãy cho mình tên mục tiêu cụ thể.")
            row = eligible[0]
            target, current = number(row.get("targetAmount")), number(row.get("currentAmount"))
            if target is None or current is None or target <= 0 or current < 0 or row.get("currencyCode") != "VND":
                return UNVERIFIED_REPLY
            with evidence_scope(entry.facets):
                from finai.conversation.finai_claims import Operand
                remaining = max(0, target - current)
                line = amount_line(f"Còn cần góp vào {safe_label(row['name'])}", remaining, operands=(
                    Operand("goalList", "targetAmount", target, rows.index(row)),
                    Operand("goalList", "currentAmount", current, rows.index(row))), operation="REMAINING_TARGET")
            if not line:
                return UNVERIFIED_REPLY
            months = int((remaining / plan.assumption).to_integral_value(rounding=ROUND_CEILING)) if remaining else 0
            answer = f"{line} Nếu mỗi tháng góp {money(plan.assumption)} đều đặn và không tính lãi, cần {months} tháng."
            if observation is not None:
                observation.paragraph(answer, receipt_refs(entry))
            return answer
        schedules = calendar_events(completed["schedule"])
        debts = calendar_events(completed["debt_calendar"])
        if not schedules or not debts or schedules[0] != debts[0]:
            return UNVERIFIED_REPLY
        payable = sum(value[0] == "Trả nợ" for value in debts[1].values())
        lines = (f"Từ {schedules[0][0]} đến {schedules[0][1]}, có {schedules[2]} lịch định kỳ.",
                 f"Theo nguồn nợ đến hạn cùng kỳ, có {payable} kỳ trả nợ và {debts[2] - payable} kỳ thu nợ.")
        if observation is not None:
            for line, key in zip(lines, ("schedule", "debt_calendar")):
                observation.paragraph(line, receipt_refs(completed[key]))
        return "\n".join(lines)

    parts = []
    incomplete = set(failed)
    for key, entry in completed.items():
        if key == "groups":
            continue
        if key == "open_debts":
            debts = mapping(entry.data).get("debts")
            if not isinstance(debts, list) or any(not isinstance(row, dict) or row.get("status") not in
                    {"ACTIVE", "OVERDUE", "PAID_OFF", "CANCELLED"} for row in debts):
                incomplete.add(key)
                continue
            rows = [row for row in debts if row["status"] in {"ACTIVE", "OVERDUE"}]
            if any(row.get("currencyCode") != "VND" for row in rows):
                incomplete.add(key)
                continue
            with evidence_scope(entry.facets):
                rendered = debt_rows(rows, None, None)
            if rendered and all(rendered) and len(rows) <= 10:
                answer = "Nợ đang mở · " + "\n".join(rendered)
                if observation is not None:
                    observation.paragraph(answer, receipt_refs(entry))
            else:
                answer = UNVERIFIED_REPLY
        elif key == "wallets":
            accounts = mapping(entry.data).get("accounts")
            if not isinstance(accounts, list) or len(accounts) > 10 or any(not isinstance(row, dict)
                    or row.get("currencyCode") != "VND" for row in accounts):
                incomplete.add(key)
                continue
            answer = verified_reply([entry], "Số dư từng ví", None, required_claims=max(1, len(accounts)))
        elif key == "fund":
            resolved = resolve_group(completed["groups"], plan.label)
            fund = mapping(mapping(entry.data).get("fund"))
            answer = UNVERIFIED_REPLY
            if resolved and str(resolved[0]) == entry.arguments.get("groupId"):
                with evidence_scope(entry.facets):
                    answer = amount_line(f"Nhóm {resolved[1]} · Số dư quỹ nhóm", fund.get("balance"),
                                         fund.get("currencyCode", fund.get("currency", "VND")),
                                         fields=("fund.balance",), profile="fund") or UNVERIFIED_REPLY
                if answer != UNVERIFIED_REPLY and observation is not None:
                    observation.paragraph(answer, receipt_refs(entry))
        elif key in {"get_budgets", "get_goals"}:
            noun = "ngân sách" if key == "get_budgets" else "mục tiêu"
            rows = mapping(entry.data).get("budgets" if key == "get_budgets" else "goals")
            if not isinstance(rows, list) or len(rows) > 10 or any(not isinstance(row, dict)
                    or row.get("currencyCode") != "VND" for row in rows):
                incomplete.add(key)
                continue
            answer = verified_reply([entry], noun, None, required_claims=max(1, 3 * len(rows)))
        else:
            question, count = {
                "cashflow": ("Chi tiêu" if plan.kind == "group_and_cashflow" else "Tổng thu chi", 1 if
                             plan.kind == "group_and_cashflow" else 2),
                "get_accounts": ("Tổng tài sản", 1),
            }[key]
            answer = verified_reply([entry], question, None, required_claims=count)
        if answer == UNVERIFIED_REPLY:
            incomplete.add(key)
        else:
            parts.append(answer)
    if incomplete:
        labels = {"groups": "quyền nhóm", "fund": "số dư quỹ nhóm", "cashflow": "thu chi", "wallets": "từng ví",
                  "open_debts": "nợ đang mở", "get_accounts": "tài sản", "get_budgets": "ngân sách",
                  "get_goals": "mục tiêu"}
        missing = ", ".join(labels[key] for key in sorted(incomplete))
        suffix = " (có nguồn hết thời gian truy vấn)" if "timeout" in failed.values() else ""
        parts.append(status(f"Mình chưa xác minh được phần {missing}{suffix}."))
    return "\n".join(parts) if parts else UNVERIFIED_REPLY
