from __future__ import annotations


class UserFacingError(ValueError):
    """Its text is already in the user's language and tells them what to do,
    so it is said as it is. Any other failure is reported in general words."""
