import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from search_and_score import _generate_with_retry


class GeminiRetryTests(unittest.TestCase):
    def test_retries_temporary_overload_then_succeeds(self):
        response = SimpleNamespace(text='{}')
        client = SimpleNamespace(models=SimpleNamespace(
            generate_content=Mock(side_effect=[RuntimeError("503 UNAVAILABLE high demand"), response])
        ))
        with patch("search_and_score.time.sleep") as sleep:
            result = _generate_with_retry(client, model="test")
        self.assertIs(result, response)
        self.assertEqual(client.models.generate_content.call_count, 2)
        sleep.assert_called_once_with(1.5)

    def test_does_not_retry_permanent_errors(self):
        client = SimpleNamespace(models=SimpleNamespace(
            generate_content=Mock(side_effect=ValueError("invalid request"))
        ))
        with patch("search_and_score.time.sleep") as sleep:
            with self.assertRaisesRegex(ValueError, "invalid request"):
                _generate_with_retry(client, model="test")
        self.assertEqual(client.models.generate_content.call_count, 1)
        sleep.assert_not_called()


if __name__ == "__main__":
    unittest.main()
