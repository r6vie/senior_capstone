import re
from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, EmailStr, Field, SecretStr, field_validator, model_validator

from trove.core.models import NonEmptyText, RequestBody


class LoginRequest(RequestBody):
    email: EmailStr
    password: SecretStr = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        # Email addresses are case-insensitive account names.
        return value.casefold()


def not_blank(password: SecretStr) -> SecretStr:
    if password.get_secret_value().isspace():
        raise ValueError("Password cannot consist only of spaces.")
    return password


Name = Annotated[NonEmptyText, Field(max_length=60)]
Affiliation = Literal["current_student", "alumni", "not_cwru"]
# For members with no CWRU tie (Josef, 2026-12-05), so it can't be combined with the other two.
NOT_CWRU = "not_cwru"


class SignupRequest(LoginRequest):
    first_name: Name
    last_name: Name
    # The token from an invite link. Signing up with one skips the emailed code.
    invite: Annotated[str, Field(min_length=1, max_length=100)] | None = None
    password: SecretStr = Field(min_length=12, max_length=128)

    @field_validator("password")
    @classmethod
    def reject_blank_password(cls, value: SecretStr) -> SecretStr:
        return not_blank(value)


class NameUpdate(RequestBody):
    """Change the name on the account. Leave out a field to keep it."""

    first_name: Name | None = None
    last_name: Name | None = None

    @model_validator(mode="after")
    def require_a_change(self) -> "NameUpdate":
        if self.first_name is None and self.last_name is None:
            raise ValueError("Send a first_name, a last_name or both.")
        return self


LINKEDIN_PROFILE = re.compile(r"^https://(?:www\.)?linkedin\.com/in/[A-Za-z0-9%_\-]{2,100}/?$")
PHONE_CHARACTERS = re.compile(r"^\+?[0-9 ()\-.]+$")


class ContactDetailsUpdate(RequestBody):
    """What a member shares once an author says yes.

    The sign-in email is always shared. LinkedIn and phone are optional: send null or leave one out
    to stop sharing it. Both are replaced together, so the settings form sends the whole picture.
    """

    linkedin_url: Annotated[str, Field(max_length=200)] | None = None
    phone: Annotated[str, Field(max_length=30)] | None = None

    @field_validator("linkedin_url", "phone", mode="before")
    @classmethod
    def blank_means_unset(cls, value: object) -> object:
        # An emptied form field clears the detail instead of failing validation.
        if isinstance(value, str):
            return value.strip() or None
        return value

    @field_validator("linkedin_url")
    @classmethod
    def check_linkedin(cls, value: str | None) -> str | None:
        if value is not None and not LINKEDIN_PROFILE.match(value):
            raise ValueError(
                "Use the link to your LinkedIn profile, like https://www.linkedin.com/in/your-name."
            )
        return value

    @field_validator("phone")
    @classmethod
    def check_phone(cls, value: str | None) -> str | None:
        if value is None:
            return None
        digits = sum(character.isdigit() for character in value)
        if not PHONE_CHARACTERS.match(value) or not 7 <= digits <= 15:
            raise ValueError("Enter a phone number with 7 to 15 digits. Spaces, dashes and + are fine.")
        return value


class ContactDetailsResponse(BaseModel):
    email: EmailStr
    linkedin_url: str | None
    phone: str | None


class NotificationSettingsUpdate(RequestBody):
    """The one email switch. Account emails, like the welcome message, are sent either way."""

    email_notifications: bool


def _known_zone(value: str) -> str:
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError):
        raise ValueError("Unknown time zone.") from None
    return value


class TimeZoneUpdate(RequestBody):
    """The browser's IANA time zone, sent by the web when it changes. Not a visible setting (Josef, 2026-12-07)."""

    time_zone: Annotated[str, Field(min_length=1, max_length=64), AfterValidator(_known_zone)]


class MemberContextUpdate(RequestBody):
    """How the member relates to CWRU (student, alumni, both, or not part of CWRU), plus founder status.
    Neither limits who they can meet."""

    affiliations: list[Affiliation] = Field(min_length=1, max_length=2)
    founder: bool

    @field_validator("affiliations")
    @classmethod
    def affiliations_are_unique(cls, value: list[Affiliation]) -> list[Affiliation]:
        if len(value) != len(set(value)):
            raise ValueError("Choose each affiliation only once.")
        if NOT_CWRU in value and len(value) > 1:
            raise ValueError("Not part of CWRU can't be combined with student or alumni.")
        return value


class DeleteAccountRequest(RequestBody):
    """Deleting an account cannot be undone, so the member types their email to confirm."""

    email: EmailStr

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.casefold()


class UserResponse(BaseModel):
    id: str
    first_name: str
    # Null for accounts made before last names were collected, until the member sets one.
    last_name: str | None
    # What books show (trove.md §3): first and last name, or the first name alone.
    full_name: str
    email: EmailStr
    email_notifications: bool
    # Null until an existing member supplies the one-time context. A member can be both.
    affiliations: list[Affiliation] | None
    founder: bool | None
    # False until the member enters the code sent to their email.
    verified: bool
    # The browser's IANA zone, last sent by the web; null until then (emails then use UTC).
    time_zone: str | None = None
    created_at: datetime


class LoginResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int


class VerifyRequest(RequestBody):
    email: EmailStr
    code: Annotated[str, Field(pattern=r"^[0-9]{6}$")]

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.casefold()


class ResendRequest(RequestBody):
    email: EmailStr

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.casefold()


class InviteView(BaseModel):
    id: str
    created_at: datetime
    expires_at: datetime


class InviteCreated(InviteView):
    # Shown once: only a hash of the token is stored.
    link: str


class InviteCheckRequest(RequestBody):
    invite: Annotated[str, Field(min_length=1, max_length=100)]


class InviteCheckResponse(BaseModel):
    inviter_name: str


class PasswordForgotRequest(ResendRequest):
    pass


class PasswordResetRequest(VerifyRequest):
    # The same rules as at sign-up.
    new_password: SecretStr = Field(min_length=12, max_length=128)

    @field_validator("new_password")
    @classmethod
    def reject_blank_password(cls, value: SecretStr) -> SecretStr:
        return not_blank(value)
