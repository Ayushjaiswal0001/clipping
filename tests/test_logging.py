import io
import logging
import unittest

from clipforge.logging import RedactingFilter


class LoggingTests(unittest.TestCase):
    def test_redacts_secret_assignments(self) -> None:
        stream = io.StringIO()
        handler = logging.StreamHandler(stream)
        handler.addFilter(RedactingFilter())
        logger = logging.Logger("clipforge-test")
        logger.addHandler(handler)

        logger.warning("request failed token=%s", "secret-value")

        self.assertNotIn("secret-value", stream.getvalue())
        self.assertIn("[REDACTED]", stream.getvalue())


if __name__ == "__main__":
    unittest.main()
