"""Custom application exceptions."""


class AppError(Exception):
    """Base application error with user-friendly message."""

    def __init__(self, message: str, user_message: str | None = None):
        super().__init__(message)
        self.user_message = user_message or message


class LinkedInError(AppError):
    """LinkedIn automation error."""


class LinkedInNotLoggedInError(LinkedInError):
    """User is not logged into LinkedIn."""


class LinkedInChallengeError(LinkedInError):
    """LinkedIn presented CAPTCHA, MFA, or security challenge."""


class PostPublishError(AppError):
    """Post could not be published."""


class AIError(AppError):
    """AI generation error."""
