from enum import StrEnum


class AccountMode(StrEnum):
    SIMULATION = "simulation"
    AWS = "aws"


class ResourceType(StrEnum):
    EC2_INSTANCE = "ec2_instance"
    EBS_VOLUME = "ebs_volume"
    S3_BUCKET = "s3_bucket"


class RunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class Severity(StrEnum):
    INFO = "info"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class FindingOutcome(StrEnum):
    # A rule had enough data and recommends an action (always carries a savings estimate).
    RECOMMENDATION = "recommendation"
    # Observation window or data coverage (< 80%) was not enough to evaluate the rule.
    INSUFFICIENT_DATA = "insufficient_data"
