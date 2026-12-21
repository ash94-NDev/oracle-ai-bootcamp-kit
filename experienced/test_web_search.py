import io
import json
import os
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlparse

import pandas as pd

import assistant
import web_search


class RoutingTests(unittest.TestCase):
    def test_existing_sql_and_document_routes(self):
        examples = {
            "Which channel had the highest sales in 2022?": "data",
            "What percentage of sales rows had no promotion?": "data",
            "Which SH tables are partitioned?": "docs",
            "Who is the CEO of the fictional SH sample company?": "docs",
            "What were Oracle's total revenues in fiscal 2026?": "docs",
            "What are Oracle's risk factors?": "docs",
            "Who owns Oracle?": "web",
            "According to the 10-K, who owns Oracle?": "docs",
            "Who is the Prime Minister of India currently?": "web",
            "According to the document, who is the Prime Minister of India?": "docs",
        }
        for question, expected in examples.items():
            with self.subTest(question=question), \
                 patch.object(assistant, "classify_scope", return_value="data"):
                self.assertEqual(assistant.route(question), expected)

    def test_external_company_metric_reaches_scope_classifier(self):
        with patch.object(assistant, "classify_scope", return_value="web") as classify:
            self.assertEqual(assistant.route("How many customers does Microsoft have?"), "web")
        classify.assert_called_once()

    def test_self_contained_general_questions_use_web(self):
        for question in ("what are the provinces in Canada?", "name Canada's provinces",
                         "what is the capital of Japan?", "who founded Microsoft?",
                         "What is the periodic table?", "Who invented the relational database?"):
            with self.subTest(question=question), \
                 patch.object(assistant, "llm", side_effect=[
                     '{"route":"web"}', '{"self_contained":true}']):
                self.assertEqual(assistant.route(question), "web")

    def test_unresolved_web_question_requests_clarification(self):
        with patch.object(assistant, "llm", side_effect=[
                '{"route":"web"}', '{"self_contained":false}']), \
             patch.object(assistant, "search_web") as search:
            result = assistant.ask("What happened to it?")
        self.assertEqual(result["type"], "clarify")
        search.assert_not_called()

    def test_unanchored_document_classification_requests_clarification(self):
        with patch.object(assistant, "llm", return_value='{"route":"docs"}'), \
             patch.object(assistant, "search_web") as search:
            result = assistant.ask("What does it say about ownership?")
        self.assertEqual(result["type"], "clarify")
        search.assert_not_called()

    def test_document_refusal_never_searches_web(self):
        with patch.object(assistant, "answer", return_value=("NOT FOUND", [])), \
             patch.object(assistant, "search_web") as search:
            result = assistant.ask("According to the 10-K, who owns Oracle?")
        self.assertEqual((result["type"], result["answer"]), ("docs", "NOT FOUND"))
        search.assert_not_called()

    def test_company_ownership_uses_web(self):
        with patch.object(assistant, "search_web", return_value=("answer", ["https://example.com"])) as search, \
             patch.object(assistant, "answer") as answer:
            result = assistant.ask("Who owns Oracle?")
        self.assertEqual(result["type"], "web")
        search.assert_called_once_with("Who owns Oracle?", assistant.llm, assistant.ROOT)
        answer.assert_not_called()

    def test_unavailable_router_asks_for_clarification(self):
        with patch.object(assistant, "llm", return_value="invalid"), \
             patch.object(assistant, "search_web") as search, \
             self.assertWarns(UserWarning):
            result = assistant.ask("What does it say about ownership?")
        self.assertEqual(result["type"], "clarify")
        search.assert_not_called()

    def test_empty_sql_only_searches_when_scope_is_clearly_web(self):
        with patch.object(assistant, "route", return_value="data"), \
             patch.object(assistant, "ask_data", return_value=("SELECT 1", pd.DataFrame())), \
             patch.object(assistant, "classify_scope", return_value="web"), \
             patch.object(assistant, "search_web", return_value=("answer", ["https://example.com"])) as search:
            result = assistant.ask("A general question")
        self.assertEqual(result["type"], "web")
        search.assert_called_once()

    def test_empty_sh_sql_never_searches_web(self):
        with patch.object(assistant, "ask_data", return_value=("SELECT 1", pd.DataFrame())), \
             patch.object(assistant, "search_web") as search:
            result = assistant.ask("How many SH sales were in 1900?")
        self.assertEqual(result["type"], "data")
        search.assert_not_called()

    def test_empty_sql_with_uncertain_scope_asks_for_clarification(self):
        with patch.object(assistant, "route", return_value="data"), \
             patch.object(assistant, "ask_data", return_value=("SELECT 1", pd.DataFrame())), \
             patch.object(assistant, "classify_scope", return_value="clarify"), \
             patch.object(assistant, "search_web") as search:
            result = assistant.ask("A question with uncertain scope")
        self.assertEqual(result["type"], "clarify")
        search.assert_not_called()


@unittest.skipUnless(os.environ.get("RUN_LIVE_ROUTING_TESTS") == "1", "requires local Ollama")
class LiveRoutingTests(unittest.TestCase):
    def test_expected_routes(self):
        cases = [
            ("what are the provinces in Canada?", "web"),
            ("name Canada's provinces", "web"),
            ("what is the capital of Japan?", "web"),
            ("who founded Microsoft?", "web"),
            ("According to the 10-K, who owns Oracle?", "docs"),
            ("Which SH tables are partitioned?", "docs"),
            ("What is the CEO's favourite food, according to the 10-K?", "docs"),
            ("Which channel had the highest sales in 2022?", "data"),
        ]
        for question, expected in cases:
            with self.subTest(question=question):
                actual = assistant.route(question)
                print(f"{question} | {expected} | {actual}", flush=True)
                self.assertEqual(actual, expected)


class WebSearchTests(unittest.TestCase):
    def setUp(self):
        self.root = Path("unused")
        self.env = patch.dict("os.environ", {"SERPAPI_API_KEY": "test-key"})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.opener = Mock()
        self.open_patch = patch.object(web_search, "build_opener", return_value=self.opener)
        self.open_patch.start()
        self.addCleanup(self.open_patch.stop)

    def response(self, data):
        self.opener.open.return_value = io.BytesIO(json.dumps(data).encode())

    def test_request_contains_only_question_and_configuration(self):
        self.response({"organic_results": [{
            "title": "Example", "link": "https://example.com/page", "snippet": "There are 10 provinces."
        }]})
        llm = Mock(return_value="There are 10 provinces. [1]")
        answer, sources = web_search.search_web("How many provinces?", llm, self.root)
        self.assertEqual(answer, "There are 10 provinces. [1]")
        self.assertEqual(sources, ["https://example.com/page"])
        request = self.opener.open.call_args.args[0]
        self.assertEqual(urlparse(request.full_url).netloc, "serpapi.com")
        self.assertEqual(parse_qs(urlparse(request.full_url).query), {
            "engine": ["duckduckgo"], "q": ["How many provinces?"],
            "api_key": ["test-key"], "output": ["json"],
        })

    def test_http_and_timeout_errors_are_clear_and_hide_key(self):
        cases = [
            (HTTPError("https://example.com/?api_key=test-key", 401, "bad key", {}, None), "authentication"),
            (HTTPError("https://example.com/?api_key=test-key", 429, "rate", {}, None), "rate limit"),
            (URLError(TimeoutError()), "timed out"),
            (URLError("failure"), "Could not reach"),
        ]
        for error, expected in cases:
            with self.subTest(expected=expected):
                self.opener.open.side_effect = error
                with self.assertRaises(web_search.WebSearchError) as caught:
                    web_search.search_web("question", Mock(), self.root)
                self.assertIn(expected, str(caught.exception))
                self.assertNotIn("test-key", str(caught.exception))

    def test_empty_results_and_provider_error_do_not_call_llm(self):
        for data in ({"organic_results": []},
                     {"search_metadata": {"status": "Success"}, "error": "No results"}):
            with self.subTest(data=data):
                self.response(data)
                llm = Mock()
                with self.assertRaisesRegex(web_search.WebSearchError, "no usable results"):
                    web_search.search_web("question", llm, self.root)
                llm.assert_not_called()

    def test_uncited_or_unsupported_answer_is_rejected(self):
        self.response({"organic_results": [{
            "title": "Example", "link": "https://example.com", "snippet": "There are 10 provinces."
        }]})
        for answer in ("There are 10 provinces.", "There are 11 provinces. [1]", "There are 10. [2]"):
            with self.subTest(answer=answer):
                self.response({"organic_results": [{
                    "title": "Example", "link": "https://example.com",
                    "snippet": "There are 10 provinces."
                }]})
                with self.assertRaises(web_search.WebSearchError):
                    web_search.search_web("question", Mock(return_value=answer), self.root)

    def test_real_uncited_india_answer_keeps_links_without_showing_answer(self):
        self.response({"organic_results": [{
            "title": "Prime Minister of India",
            "link": "https://www.pmindia.gov.in/en/",
            "snippet": "Shri Narendra Modi was sworn-in as India's Prime Minister."
        }]})
        raw = "Narendra Modi is the current Prime Minister of India."
        with patch.object(assistant, "route", return_value="web"), \
             patch.object(assistant, "llm", return_value=raw):
            result = assistant.ask("Who is the Prime Minister of India currently?")
        self.assertEqual(result["answer"], "Could not produce a cited answer")
        self.assertEqual(result["sources"], ["https://www.pmindia.gov.in/en/"])
        self.assertNotIn(raw, result["answer"])

    def test_valid_citation_uses_numbered_results_and_not_urls_in_prompt(self):
        self.response({"organic_results": [
            {"title": "First", "link": "https://example.com/first", "snippet": "First snippet."},
            {"title": "Second", "link": "https://example.com/second", "snippet": "Second snippet."},
        ]})
        llm = Mock(return_value="Supported answer. [2]")
        text, links = web_search.search_web("question", llm, self.root)
        self.assertEqual(text, "Supported answer. [2]")
        self.assertEqual(links[1], "https://example.com/second")
        prompt = llm.call_args.args[0]
        self.assertIn('[2] {"title": "Second"', prompt)
        self.assertNotIn("https://example.com", prompt)

    def test_grouped_real_citations_are_mapped_to_numbered_links(self):
        self.response({"organic_results": [
            {"title": str(i), "link": f"https://example.com/{i}", "snippet": "10 provinces, 3 territories."}
            for i in range(1, 11)
        ]})
        raw = "Canada has 10 provinces [1, 3, 4, 5, 6, 8, 10] and 3 territories [1, 2, 3, 4, 6, 8, 10]."
        text, links = web_search.search_web("question", Mock(return_value=raw), self.root)
        self.assertIn("[1][3][4][5][6][8][10]", text)
        self.assertEqual(links[9], "https://example.com/10")

    def test_grouped_citation_with_out_of_range_number_is_rejected(self):
        self.response({"organic_results": [
            {"title": "First", "link": "https://example.com/first", "snippet": "A result."}
        ]})
        with self.assertRaises(web_search.WebSearchError) as caught:
            web_search.search_web("question", Mock(return_value="Claim [1, 2]."), self.root)
        self.assertEqual(str(caught.exception), "Could not produce a cited answer")
        self.assertEqual(caught.exception.sources, ["https://example.com/first"])

    def test_missing_key_fails_before_network(self):
        with patch.dict("os.environ", {"SERPAPI_API_KEY": ""}), \
             patch.object(web_search, "dotenv_values", return_value={"SERPAPI_API_KEY": "YOUR_SERPAPI_API_KEY"}):
            with self.assertRaisesRegex(web_search.WebSearchError, "not configured"):
                web_search.search_web("question", Mock(), self.root)
        self.opener.open.assert_not_called()


if __name__ == "__main__":
    unittest.main()
