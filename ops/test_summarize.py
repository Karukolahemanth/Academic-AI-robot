import json
import unittest

from summarize import summarize


class Summary(unittest.TestCase):
    def test_counts_overlap_without_adding_gateway_to_api(self):
        lines = [
            json.dumps({"event": "http", "status": status, "duration_ms": duration, "failure": failure})
            for status, duration, failure in [(200, 999, None), (403, 1, None), (429, 2, None), (503, 1000, "database")]
        ]
        lines.append('{"event":"gateway","status":503}')
        self.assertEqual(summarize(lines), {
            "requests": 4, "denied": 1, "throttled": 1, "client_errors": 2, "server_errors": 1,
            "database_errors": 1, "slow_requests": 1, "gateway_5xx": 1,
        })

    def test_ignore_unrelated_lines(self):
        self.assertFalse(any(summarize(["startup", "null", "[]", '{"status":500}', "broken {"]).values()))
