"""Hermetic P0 assertions. All provider sends and backend transports are fake."""
import logging
import os
import unittest
from unittest.mock import patch
from uuid import uuid4

from gateway.ai_gateway import Credential, Gateway, GatewayError
from google.genai.errors import ClientError
from finai.agent.action_agent import BackendToolClient, _trace
from finai.agent import finai_p0_trace as p0


class FinAiP0Test(unittest.TestCase):
    def test_tool_transport_propagates_private_trace_and_never_logs_values(self):
        canary = "P0_UNSAFE_CANARY"
        args = {"search": canary, "accountId": str(uuid4()), "pageSize": 43, canary: "secret"}
        with patch.dict(os.environ, {"FINAI_P0_TRACE": "true"}):
            token = p0.begin("caller-supplied-api-key")
            try:
                with self.assertLogs(p0._log, logging.INFO) as records:
                    with patch("finai.agent.action_agent.requests.post") as post:
                        post.return_value.status_code = 200
                        post.return_value.json.return_value = {"note": canary}
                        result = BackendToolClient(canary).execute_read("get_transactions", args)
                        self.assertEqual(result, {"note": canary})
                        headers = post.call_args.kwargs["headers"]
                        self.assertEqual(headers[p0.HEADER], p0.trace_id())
                        self.assertIn(headers[p0.TOOL_HEADER], " ".join(records.output))
                output = " ".join(records.output)
                for value in (canary, args["accountId"], "caller-supplied-api-key", ":43", "secret"):
                    self.assertNotIn(value, output)
                self.assertIn('"search":"string"', output)
                self.assertIn('"unknownFields":1', output)
            finally:
                p0.end(token)
        self.assertIsNone(p0.trace_id())

    def test_existing_schema_log_keeps_count_without_unknown_field_name(self):
        with patch("finai.agent.action_agent.trace_logger.info") as capture:
            _trace("tool_validation_failed", validationIssues=[{"field": "secret-sentinel"}])
        formatted = capture.call_args.args[1]
        self.assertNotIn("secret-sentinel", formatted)
        self.assertIn('"validationIssueCount":1', formatted)

    def test_gateway_counts_attempts_and_admission_without_secrets(self):
        with patch.dict(os.environ, {"FINAI_P0_TRACE": "true"}):
            token = p0.begin(None)
            try:
                p0.set_round(2)
                with self.assertLogs(p0._log, logging.INFO) as records:
                    gateway = Gateway([Credential("alias-a", "bucket-a", "private-key-a"),
                                       Credential("alias-b", "bucket-a", "private-key-b")])
                    result = gateway.generate("gemini-flash-lite-latest", 1, lambda _: "fake",
                                              lambda _: (1, 2), timeout=1)
                    self.assertEqual(result, "fake")
                    p0.set_round(3)
                    def deny(_):
                        raise ClientError(403, {"error": {"code": 403, "status": "PERMISSION_DENIED",
                                                          "message": "private-message"}})
                    with self.assertRaises(GatewayError):
                        gateway.generate("gemini-flash-lite-latest", 1, deny, lambda _: (1, 2),
                                         timeout=1, attempts=3)
                    with patch.object(gateway, "_acquire", side_effect=GatewayError("daily")):
                        with self.assertRaises(GatewayError):
                            gateway.generate("gemini-flash-lite-latest", 1, lambda _: self.fail("sent"),
                                             lambda _: (1, 2), timeout=1)
                output = " ".join(records.output)
                self.assertIn('"stage":"provider_attempt"', output)
                self.assertIn('"stage":"gateway_admission"', output)
                self.assertIn('"outcome":"daily"', output)
                self.assertIn('"round":2', output)
                self.assertIn('"round":3', output)
                self.assertIn('"credential":"alias-a"', output)
                self.assertIn('"credential":"alias-b"', output)
                self.assertIn('"group":"bucket-a"', output)
                self.assertIn('"errorStatus":"PERMISSION_DENIED"', output)
                self.assertEqual(output.count('"stage":"provider_attempt"'), 2)
                self.assertNotIn("private-", output)
            finally:
                p0.end(token)

    def test_toggle_and_event_budget(self):
        with patch.dict(os.environ, {"FINAI_P0_TRACE": "false"}):
            with patch.object(p0._log, "info") as sink:
                token = p0.begin(None)
                p0.event("router")
                p0.end(token)
                sink.assert_not_called()
        with patch.dict(os.environ, {"FINAI_P0_TRACE": "true"}):
            token = p0.begin(None)
            try:
                with patch.object(p0._log, "info") as sink:
                    for _ in range(100):
                        p0.event("router")
                    p0.event("python_request")
                    self.assertEqual(p0._MAX_DETAIL + 1, sink.call_count)
                    self.assertIn('"dropped":4', sink.call_args.args[1])
            finally:
                p0.end(token)
