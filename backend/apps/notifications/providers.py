"""SMS gateways. `console` logs instead of sending; `africastalking` calls the
Africa's Talking messaging API (sandbox or live, chosen by AT_ENVIRONMENT)."""

import logging
from dataclasses import dataclass

import requests
from django.conf import settings

log = logging.getLogger(__name__)


@dataclass
class SendResult:
    ok: bool
    message_id: str = ""
    status: str = ""
    error: str = ""
    cost: str = ""


class ConsoleProvider:
    name = "console"

    def send(self, phone, message):
        log.info("SMS to %s: %s", phone, message)
        return SendResult(ok=True, message_id=f"console-{abs(hash((phone, message))) % 10**10}", status="Success")


class AfricasTalkingProvider:
    name = "africastalking"

    def __init__(self, cfg):
        self.cfg = cfg
        host = "api.sandbox.africastalking.com" if cfg["AT_ENVIRONMENT"] == "sandbox" else "api.africastalking.com"
        self.url = f"https://{host}/version1/messaging"

    def send(self, phone, message):
        data = {"username": self.cfg["AT_USERNAME"], "to": f"+{phone}", "message": message}
        if self.cfg["AT_SENDER_ID"]:
            data["from"] = self.cfg["AT_SENDER_ID"]
        try:
            resp = requests.post(
                self.url,
                data=data,
                headers={"apiKey": self.cfg["AT_API_KEY"], "Accept": "application/json"},
                timeout=15,
            )
        except requests.RequestException as exc:
            return SendResult(ok=False, error=f"network: {exc}"[:255])
        if resp.status_code >= 400:
            return SendResult(ok=False, error=f"HTTP {resp.status_code}: {resp.text[:200]}")
        recipients = resp.json().get("SMSMessageData", {}).get("Recipients", [])
        if not recipients:
            return SendResult(ok=False, error=resp.text[:255])
        r = recipients[0]
        ok = r.get("statusCode") in (100, 101, 102) or r.get("status") == "Success"
        return SendResult(
            ok=ok,
            message_id=r.get("messageId", ""),
            status=r.get("status", ""),
            cost=r.get("cost", ""),
            error="" if ok else r.get("status", "rejected"),
        )


def get_provider():
    cfg = settings.SMS
    if cfg["PROVIDER"] == "africastalking":
        return AfricasTalkingProvider(cfg)
    return ConsoleProvider()
