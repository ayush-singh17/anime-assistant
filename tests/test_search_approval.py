import io
import subprocess
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from agent import safety
from tools import web


class SearchApprovalTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.object(safety, "STOP", Path(directory) / "STOP"))
        self.enterContext(patch.dict(safety.state, tainted=False, denied=[], emit=None,
                                     user="check the news", deadline=time.time() + 60))
        self.enterContext(patch.object(safety, "audit"))
        self.dialog = self.enterContext(patch.object(subprocess, "run"))
        self.network = self.enterContext(patch.object(web._opener, "open"))

    def test_approves_exact_provider_and_query_before_network(self):
        raw = '  Frieren\n  "新章" & release? ' + "a" * 110
        expected = 'Frieren "新章" & release? ' + "a" * 76
        for search, provider, host, field, response in [
            (web.search_news, "Google News", "news.google.com", "q", b"<rss/>"),
            (web.search_wikipedia, "Wikipedia", "en.wikipedia.org", "gsrsearch", b"{}"),
        ]:
            with self.subTest(provider=provider):
                self.network.reset_mock()
                self.network.return_value = io.BytesIO(response)

                def allow(command, **kwargs):
                    self.network.assert_not_called()
                    self.assertIn(f"Search {provider} ({host})?", command[-1])
                    self.assertEqual(command[-1].split("Query: ")[1], expected)
                    return subprocess.CompletedProcess(command, 0, "Allow\n")

                self.dialog.side_effect = allow
                safety.guarded(search)(query=raw)
                request = self.network.call_args.args[0]
                url = urlsplit(request.full_url)
                self.assertEqual(url.hostname, host)
                self.assertEqual(parse_qs(url.query)[field], [expected])
        self.assertEqual(self.dialog.call_count, 2)

    def test_denial_timeout_and_dialog_failure_send_nothing(self):
        for response in [
            subprocess.CompletedProcess([], 0, "Deny\n"),
            subprocess.CompletedProcess([], 0, "deny\n"),
            subprocess.CompletedProcess([], 1, "Allow\n"),
            subprocess.TimeoutExpired("osascript", 35),
            FileNotFoundError("osascript"),
        ]:
            with self.subTest(response=response):
                safety.state["denied"] = []
                self.dialog.side_effect = [response]
                result = safety.guarded(web.search_news)(query="Frieren")
                self.assertTrue(result.startswith("DENIED"))
                self.network.assert_not_called()

    def test_approval_is_single_use(self):
        self.dialog.side_effect = [subprocess.CompletedProcess([], 0, "Allow"),
                                   subprocess.CompletedProcess([], 0, "Deny")]
        self.network.return_value = io.BytesIO(b"<rss/>")
        search = safety.guarded(web.search_news)
        search(query="release date")
        self.assertTrue(search(query="release date").startswith("DENIED"))
        self.assertEqual(self.dialog.call_count, 2)
        self.assertEqual(self.network.call_count, 1)

    def test_sensitive_or_invisible_queries_stay_local(self):
        for query in ["token=private", "hi\u202ethere", "   "]:
            result = safety.guarded(web.search_wikipedia)(query=query)
            self.assertTrue(result.startswith("DENIED"))
        self.dialog.assert_not_called()
        self.network.assert_not_called()

    def test_stop_during_approval_prevents_request(self):
        def stop(*args, **kwargs):
            safety.STOP.touch()
            return subprocess.CompletedProcess([], 0, "Allow")

        self.dialog.side_effect = stop
        result = safety.guarded(web.search_news)(query="release date")
        self.assertTrue(result.startswith("DENIED"))
        self.network.assert_not_called()
