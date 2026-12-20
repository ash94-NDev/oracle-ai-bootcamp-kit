import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import assistant
import rag


class FinalRefusalTests(unittest.TestCase):
    def test_refusal_retains_hits_without_second_call(self):
        hits = [{"id": "source"}]
        with patch.object(assistant, "answer", return_value=("NOT FOUND", hits)) as answer:
            self.assertEqual(assistant.answer_docs("question"), ("NOT FOUND", hits))
        answer.assert_called_once_with("question", mode="hybrid", chunk_size=1200)

    def test_empty_hits_remain_empty_without_second_call(self):
        with patch.object(assistant, "answer", return_value=("NOT FOUND", [])) as answer:
            self.assertEqual(assistant.answer_docs("question"), ("NOT FOUND", []))
        answer.assert_called_once()

    def test_docs_result_keeps_sources_without_retry_fields(self):
        hits = [{"id": "source"}]
        with patch.object(assistant, "route", return_value="docs"), \
             patch.object(assistant, "answer", return_value=("NOT FOUND", hits)) as answer:
            result = assistant.ask("question")
        self.assertEqual(result["answer"], "NOT FOUND")
        self.assertEqual(result["sources"], ["source"])
        self.assertNotIn("retry_attempted", result)
        self.assertNotIn("retry_accepted", result)
        answer.assert_called_once()

    def test_rag_refusals_do_not_trigger_correction(self):
        hits = [{"id": "source", "text": "A passage."}]
        index = SimpleNamespace(search=Mock(return_value=hits))
        for refusal in ("NOT FOUND", "not found"):
            with self.subTest(refusal=refusal), \
                 patch.object(rag.ollama, "chat", return_value=SimpleNamespace(
                     message=SimpleNamespace(content=refusal))) as chat:
                self.assertEqual(rag.answer("question", index=index), ("NOT FOUND", hits))
                chat.assert_called_once()

    def test_nonexact_refusal_does_not_trigger_correction(self):
        index = SimpleNamespace(search=Mock(return_value=[{"id": "source", "text": "A passage."}]))
        reply = SimpleNamespace(message=SimpleNamespace(content="NOT FOUND [source]"))
        with patch.object(rag.ollama, "chat", return_value=reply) as chat:
            with self.assertRaises(ValueError):
                rag.answer("question", index=index)
        chat.assert_called_once()

    def test_invalid_citation_can_be_corrected(self):
        hits = [{"id": "source", "text": "A passage."}]
        index = SimpleNamespace(search=Mock(return_value=hits))
        replies = [SimpleNamespace(message=SimpleNamespace(content=text))
                   for text in ("Claim [wrong]", "Claim [source]")]
        with patch.object(rag.ollama, "chat", side_effect=replies) as chat:
            self.assertEqual(rag.answer("question", index=index), ("Claim [source]", hits))
        self.assertEqual(chat.call_count, 2)

    def test_uncited_unnumbered_answer_is_not_retried(self):
        index = SimpleNamespace(search=Mock(return_value=[{"id": "source", "text": "A passage."}]))
        reply = SimpleNamespace(message=SimpleNamespace(content="Uncited claim"))
        with patch.object(rag.ollama, "chat", return_value=reply) as chat:
            with self.assertRaises(ValueError):
                rag.answer("question", index=index)
        chat.assert_called_once()


if __name__ == "__main__":
    unittest.main()
