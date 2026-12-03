class FeedError(Exception):
    """Base class for acme_feed errors."""


class UnsupportedSchema(FeedError):
    pass


class ChecksumMismatch(FeedError):
    pass


class SchemaGateError(FeedError):
    """Raised when a partner-gated schema is opened by an unregistered consumer."""
