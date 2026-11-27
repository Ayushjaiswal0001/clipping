import unittest

from clipforge.models import JobStatus, validate_job_transition


class JobTransitionTests(unittest.TestCase):
    def test_valid_retry_transition(self) -> None:
        validate_job_transition(JobStatus.RUNNING, JobStatus.RETRY_WAIT)

    def test_terminal_job_cannot_be_requeued(self) -> None:
        with self.assertRaises(ValueError):
            validate_job_transition(JobStatus.SUCCEEDED, JobStatus.QUEUED)


if __name__ == "__main__":
    unittest.main()
