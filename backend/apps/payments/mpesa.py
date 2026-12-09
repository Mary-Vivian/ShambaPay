"""Safaricom Daraja B2C client plus a mock that behaves the same way locally.

Flow: OAuth token -> POST /mpesa/b2c/v3/paymentrequest -> Safaricom answers
synchronously with "accepted" (ResponseCode 0) -> later POSTs the real outcome to
ResultURL, or to QueueTimeOutURL if the request expired in its queue."""

import base64
import logging
import uuid
from dataclasses import dataclass

import requests
from django.conf import settings
from django.core.cache import cache

log = logging.getLogger(__name__)


@dataclass
class SubmitResult:
    accepted: bool
    conversation_id: str = ""
    response_code: str = ""
    description: str = ""
    definitive: bool = True  # False when we could not tell whether Safaricom received it
    raw: dict | None = None


def callback_urls():
    cfg = settings.MPESA
    base = cfg["CALLBACK_BASE_URL"].rstrip("/")
    token = cfg["CALLBACK_TOKEN"]
    return (
        f"{base}/api/v1/mpesa/b2c/result/{token}/",
        f"{base}/api/v1/mpesa/b2c/timeout/{token}/",
    )


def status_callback_urls():
    cfg = settings.MPESA
    base = cfg["CALLBACK_BASE_URL"].rstrip("/")
    token = cfg["CALLBACK_TOKEN"]
    return (
        f"{base}/api/v1/mpesa/status/result/{token}/",
        f"{base}/api/v1/mpesa/status/timeout/{token}/",
    )


def balance_callback_urls():
    cfg = settings.MPESA
    base = cfg["CALLBACK_BASE_URL"].rstrip("/")
    token = cfg["CALLBACK_TOKEN"]
    return (
        f"{base}/api/v1/mpesa/balance/result/{token}/",
        f"{base}/api/v1/mpesa/balance/timeout/{token}/",
    )


def parse_account_balance(value):
    """'Working Account|KES|46713.00|46713.00|0.00|0.00&Utility Account|KES|228037.00|...'
    -> {"Working Account": Decimal("46713.00"), "Utility Account": Decimal("228037.00")}.
    The third field of each account is the available amount."""
    from decimal import Decimal, InvalidOperation

    out = {}
    for part in str(value or "").split("&"):
        fields = part.split("|")
        if len(fields) >= 3:
            try:
                out[fields[0].strip()] = Decimal(fields[2].strip())
            except InvalidOperation:
                continue
    return out


def _parse_submit(resp):
    try:
        data = resp.json()
    except ValueError:
        data = {"raw": resp.text[:500]}
    if resp.status_code >= 500:
        return SubmitResult(accepted=False, definitive=False, description=f"HTTP {resp.status_code}", raw=data)
    code = str(data.get("ResponseCode", data.get("errorCode", resp.status_code)))
    accepted = resp.status_code == 200 and code == "0"
    return SubmitResult(
        accepted=accepted,
        conversation_id=data.get("ConversationID", ""),
        response_code=code,
        description=data.get("ResponseDescription") or data.get("errorMessage") or "",
        raw=data,
    )


class DarajaClient:
    name = "daraja"

    def __init__(self, cfg):
        self.cfg = cfg
        self.base = "https://sandbox.safaricom.co.ke" if cfg["ENVIRONMENT"] == "sandbox" else "https://api.safaricom.co.ke"

    def token(self):
        cached = cache.get("mpesa:token")
        if cached:
            return cached
        basic = base64.b64encode(f"{self.cfg['CONSUMER_KEY']}:{self.cfg['CONSUMER_SECRET']}".encode()).decode()
        resp = requests.get(
            f"{self.base}/oauth/v1/generate",
            params={"grant_type": "client_credentials"},
            headers={"Authorization": f"Basic {basic}"},
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()
        token = data["access_token"]
        cache.set("mpesa:token", token, max(int(data.get("expires_in", 3599)) - 60, 60))
        return token

    def b2c(self, *, originator_conversation_id, phone, amount, remarks, occasion=""):
        result_url, timeout_url = callback_urls()
        body = {
            "OriginatorConversationID": originator_conversation_id,
            "InitiatorName": self.cfg["INITIATOR_NAME"],
            "SecurityCredential": self.cfg["SECURITY_CREDENTIAL"],
            "CommandID": self.cfg["COMMAND_ID"],
            "Amount": int(amount),
            "PartyA": self.cfg["SHORTCODE"],
            "PartyB": phone,
            "Remarks": remarks[:100],
            "QueueTimeOutURL": timeout_url,
            "ResultURL": result_url,
            "Occasion": occasion[:100],
        }
        try:
            resp = requests.post(
                f"{self.base}/mpesa/b2c/v3/paymentrequest",
                json=body,
                headers={"Authorization": f"Bearer {self.token()}"},
                timeout=30,
            )
        except requests.RequestException as exc:
            # Unknown outcome: Safaricom may have received it. Do not mark failed.
            return SubmitResult(accepted=False, definitive=False, description=f"network: {exc}"[:255])
        return _parse_submit(resp)

    def transaction_status(self, *, query_ocid, original_ocid, phone, amount, receipt=""):
        """Transaction Status Query for a B2C payment. The answer arrives later at the
        status ResultURL. Safaricom finds the payment by our OriginatorConversationID
        (OriginalConversationID) when there is no M-Pesa receipt yet."""
        result_url, timeout_url = status_callback_urls()
        body = {
            "Initiator": self.cfg["INITIATOR_NAME"],
            "SecurityCredential": self.cfg["SECURITY_CREDENTIAL"],
            "CommandID": "TransactionStatusQuery",
            "TransactionID": receipt,
            "OriginalConversationID": original_ocid,
            "OriginatorConversationID": query_ocid,
            "PartyA": self.cfg["SHORTCODE"],
            "IdentifierType": "4",
            "ResultURL": result_url,
            "QueueTimeOutURL": timeout_url,
            "Remarks": "Payment status check",
            "Occasion": query_ocid[:100],
        }
        try:
            resp = requests.post(
                f"{self.base}/mpesa/transactionstatus/v1/query",
                json=body,
                headers={"Authorization": f"Bearer {self.token()}"},
                timeout=30,
            )
        except requests.RequestException as exc:
            return SubmitResult(accepted=False, definitive=False, description=f"network: {exc}"[:255])
        return _parse_submit(resp)

    def account_balance(self, *, query_ocid):
        """Account Balance query for the shortcode. The answer arrives at the balance ResultURL."""
        result_url, timeout_url = balance_callback_urls()
        body = {
            "Initiator": self.cfg["INITIATOR_NAME"],
            "SecurityCredential": self.cfg["SECURITY_CREDENTIAL"],
            "CommandID": "AccountBalance",
            "PartyA": self.cfg["SHORTCODE"],
            "IdentifierType": "4",
            "Remarks": "Float check before pay run",
            "QueueTimeOutURL": timeout_url,
            "ResultURL": result_url,
            "OriginatorConversationID": query_ocid,
        }
        try:
            resp = requests.post(
                f"{self.base}/mpesa/accountbalance/v1/query",
                json=body,
                headers={"Authorization": f"Bearer {self.token()}"},
                timeout=30,
            )
        except requests.RequestException as exc:
            return SubmitResult(accepted=False, definitive=False, description=f"network: {exc}"[:255])
        return _parse_submit(resp)


class MockClient:
    """Accepts every request and schedules a fake result callback. A phone ending in
    000 fails with ResultCode 2001 so the retry flow can be demonstrated. A phone ending
    in 999 is paid but its callback is "lost", so the status check can be demonstrated."""

    name = "mock"

    def b2c(self, *, originator_conversation_id, phone, amount, remarks, occasion=""):
        conversation_id = f"AG_MOCK_{uuid.uuid4().hex[:16]}"
        from .tasks import mock_result_callback

        if not phone.endswith("999"):
            mock_result_callback.apply_async(
                args=[originator_conversation_id, conversation_id, phone, str(amount)],
                countdown=settings.MPESA["MOCK_CALLBACK_DELAY_SECONDS"],
            )
        return SubmitResult(
            accepted=True,
            conversation_id=conversation_id,
            response_code="0",
            description="Accept the service request successfully.",
            raw={"mock": True},
        )

    def account_balance(self, *, query_ocid):
        conversation_id = f"AG_MOCKB_{uuid.uuid4().hex[:16]}"
        from .tasks import mock_balance_callback

        mock_balance_callback.apply_async(
            args=[query_ocid, conversation_id], countdown=settings.MPESA["MOCK_CALLBACK_DELAY_SECONDS"]
        )
        return SubmitResult(accepted=True, conversation_id=conversation_id, response_code="0", raw={"mock": True})

    def transaction_status(self, *, query_ocid, original_ocid, phone, amount, receipt=""):
        conversation_id = f"AG_MOCKQ_{uuid.uuid4().hex[:16]}"
        from .tasks import mock_status_callback

        mock_status_callback.apply_async(
            args=[query_ocid, conversation_id, original_ocid, phone, str(amount)],
            countdown=settings.MPESA["MOCK_CALLBACK_DELAY_SECONDS"],
        )
        return SubmitResult(accepted=True, conversation_id=conversation_id, response_code="0", raw={"mock": True})


def get_client():
    cfg = settings.MPESA
    if cfg["PROVIDER"] == "daraja":
        return DarajaClient(cfg)
    return MockClient()


def build_mock_result(originator_conversation_id, conversation_id, phone, amount):
    fail = phone.endswith("000")
    result = {
        "ResultType": 0,
        "ResultCode": 2001 if fail else 0,
        "ResultDesc": "The initiator information is invalid." if fail else "The service request is processed successfully.",
        "OriginatorConversationID": originator_conversation_id,
        "ConversationID": conversation_id,
        "TransactionID": "" if fail else f"S{uuid.uuid4().hex[:9].upper()}",
    }
    if not fail:
        result["ResultParameters"] = {
            "ResultParameter": [
                {"Key": "TransactionAmount", "Value": float(amount)},
                {"Key": "TransactionReceipt", "Value": result["TransactionID"]},
                {"Key": "ReceiverPartyPublicName", "Value": f"{phone} - Mock Farmer"},
            ]
        }
    return {"Result": result}


def build_mock_status_result(query_ocid, conversation_id, original_ocid, phone, amount):
    """What Safaricom's status ResultURL would receive: a phone ending in 000 was
    declined, anything else completed."""
    declined = phone.endswith("000")
    receipt = "" if declined else f"S{uuid.uuid4().hex[:9].upper()}"
    return {
        "Result": {
            "ResultType": 0,
            "ResultCode": 0,
            "ResultDesc": "The service request is processed successfully.",
            "OriginatorConversationID": query_ocid,
            "ConversationID": conversation_id,
            "TransactionID": receipt,
            "ResultParameters": {
                "ResultParameter": [
                    {"Key": "ReceiptNo", "Value": receipt},
                    {"Key": "TransactionStatus", "Value": "Declined" if declined else "Completed"},
                    {"Key": "Amount", "Value": float(amount)},
                    {"Key": "OriginatorConversationID", "Value": original_ocid},
                    {"Key": "DebitPartyName", "Value": "600000 - Mock Aggregator"},
                ]
            },
        }
    }


def build_mock_balance_result(query_ocid, conversation_id):
    utility = settings.MPESA["MOCK_BALANCE"]
    return {
        "Result": {
            "ResultType": 0,
            "ResultCode": 0,
            "ResultDesc": "The service request is processed successfully.",
            "OriginatorConversationID": query_ocid,
            "ConversationID": conversation_id,
            "ResultParameters": {
                "ResultParameter": [
                    {
                        "Key": "AccountBalance",
                        "Value": f"Working Account|KES|0.00|0.00|0.00|0.00&Utility Account|KES|{utility}|{utility}|0.00|0.00",
                    },
                    {"Key": "BOCompletedTime", "Value": 20261208120000},
                ]
            },
        }
    }
