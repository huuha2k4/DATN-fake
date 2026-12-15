"""Stage real OCR results through a loopback demo API, outside the base seed."""

import argparse
import hashlib
import json
import os
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen
from uuid import uuid4

import psycopg2

from seed_ecosystem import guard

ASSETS = Path(__file__).with_name("receipts")
FIXTURES = {
    "bach-hoa-mua-ha.png": (75000, True),
    "bep-nha.png": (144000, False),
    "ca-phe-ban-mai.png": (71000, False),
    "nha-thuoc-la-xanh.png": (76000, False),
    "dien-nuoc-thang-muoi-hai.png": (330000, False),
    "nha-sach-an-phuc.png": (92000, False),
    "xe-buyt-thanh-pho.png": (24000, False),
}
REJECTED = "thong-bao-khong-phai-hoa-don.png"


class DemoApi:
    def __init__(self, port):
        self.origin = f"http://127.0.0.1:{port}"
        self.headers = {}

    def request(self, path, *, data=None, image=None):
        headers = dict(self.headers)
        uri = urljoin(self.origin, path)
        if urlsplit(uri)[:2] != urlsplit(self.origin)[:2]:
            raise ValueError("Receipt media must use the same loopback backend.")
        if data is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(data).encode("utf-8")
        if image is not None:
            boundary = uuid4().hex
            headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
            data = (
                f'--{boundary}\r\nContent-Disposition: form-data; name="image"; '
                f'filename="{image.name}"\r\nContent-Type: image/png\r\n\r\n'
            ).encode("ascii") + image.read_bytes() + f"\r\n--{boundary}--\r\n".encode("ascii")
        try:
            with urlopen(Request(uri, data=data, headers=headers), timeout=60) as result:
                content = result.read()
                if result.headers.get_content_type().startswith("image/"):
                    return content
                body = json.loads(content)
                return body.get("data", body)
        except HTTPError as error:
            body = json.loads(error.read())
            raise RuntimeError(f"{path}: HTTP {error.code} {body.get('errorCode', '')}") from None

    def receipts_by_image(self):
        results = {}
        page = 1
        while True:
            batch = self.request(f"/api/v1/ocr/receipts?page={page}&pageSize=20")
            for receipt in batch["content"]:
                if receipt.get("imageUrl"):
                    digest = hashlib.sha256(self.request(receipt["imageUrl"])).digest()
                    if digest in results:
                        raise RuntimeError("The OCR user already has repeated copies of the same image.")
                    results[digest] = receipt
            if batch["last"]:
                return results
            page += 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--backend-port", type=int, required=True)
    parser.add_argument("--pending-only", action="store_true",
                        help="Stage receipt images without posting fixture transactions.")
    args = parser.parse_args()
    api = DemoApi(args.backend_port)
    connection = psycopg2.connect(
        dbname="finora_demo", host="127.0.0.1", port=os.environ["FINORA_DEMO_DB_PORT"],
        user="postgres", password=os.environ["FINORA_DEMO_DB_PASSWORD"], connect_timeout=5,
    )
    with connection, connection.cursor() as cursor:
        guard(cursor)
        cursor.execute("SELECT to_regclass('finora_demo_control.seed_run')")
        if cursor.fetchone()[0] is None:
            raise SystemExit("Run the canonical demo seeder before staging OCR.")
        cursor.execute("SELECT pg_advisory_xact_lock(20261211)")
        device = f"ocr-fixture-{uuid4()}"
        login = api.request("/api/v1/auth/login", data={
            "login": "bao_dev", "password": os.environ["FINORA_DEMO_PASSWORD"],
            "deviceId": device, "deviceName": "Finora OCR fixture",
        })
        owner = login["user"]["id"]
        cursor.execute("SELECT EXISTS (SELECT FROM core.refresh_tokens WHERE user_id=%s AND device_id=%s)",
                       (owner, device))
        if not cursor.fetchone()[0]:
            raise SystemExit("Backend login was not recorded in the selected demo database.")
        api.headers["Authorization"] = f"Bearer {login['tokens']['access_token']}"
        indexed = api.receipts_by_image()
        accounts = api.request("/api/v1/accounts")["accounts"]
        wallet = next(account for account in accounts if account["name"] == "Tài khoản dự phòng")
        for name, (amount, default_confirmation) in FIXTURES.items():
            confirm = default_confirmation and not args.pending_only
            image = ASSETS / name
            digest = hashlib.sha256(image.read_bytes()).digest()
            receipt = indexed.get(digest)
            if receipt is None:
                receipt = api.request("/api/v1/ocr/receipts", image=image)
            if not receipt.get("id") or receipt.get("totalAmount") != amount:
                raise ValueError(f"{name}: expected {amount}, OCR returned {receipt.get('totalAmount')}")
            original = api.request(receipt["imageUrl"])
            if hashlib.sha256(original).digest() != digest:
                raise ValueError(f"{name}: OCR media does not match the fixture.")
            if confirm and not receipt.get("transactionId"):
                confirmation = api.request(f"/api/v1/ocr/receipts/{receipt['id']}/create-transaction", data={
                    "accountId": wallet["id"], "description": "Hóa đơn Bách Hóa Mùa Hạ",
                })
                if confirmation["amount"] != amount:
                    raise ValueError("Confirmed transaction amount differs from the scanned amount.")
            cursor.execute("""
                SELECT r.is_processed, t.amount, t.balance_before-t.balance_after,
                       t.account_id, r.user_id=t.user_id AND r.id=t.receipt_id,
                       EXISTS (SELECT FROM core.personal_report_entries e WHERE e.id=t.id
                               AND e.amount=t.amount AND e.user_id=t.user_id AND e.type='EXPENSE')
                FROM core.receipts r LEFT JOIN core.transactions t ON t.id=r.transaction_id
                WHERE r.id=%s AND r.user_id=%s
            """, (receipt["id"], owner))
            actual = cursor.fetchone()
            expected = (True, amount, amount, wallet["id"], True, True) if confirm else (
                False, None, None, None, None, False
            )
            if actual != expected:
                raise ValueError(f"{name}: inconsistent receipt, ledger, or report data: {actual}")
            print(f"{name}: {amount}, {'confirmed' if confirm else 'pending'}, image verified")

        rejection = api.request("/api/v1/ocr/receipts", image=ASSETS / REJECTED)
        if rejection.get("id") or not rejection.get("rejectReason"):
            raise ValueError("The non-receipt image should be rejected before storage.")
        print(f"{REJECTED}: rejected by OCR ({rejection.get('kind')})")


if __name__ == "__main__":
    main()
