from typing import Annotated

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, EmailStr, Field, StringConstraints

from app.core.enums import ActiveStatus, Role

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
Password = Annotated[str, StringConstraints(min_length=10, max_length=128)]
ExistingPassword = Annotated[str, StringConstraints(min_length=1, max_length=128)]


def normalize_email(value):
    return value.strip().lower() if isinstance(value, str) else value


def limit_email(value: str) -> str:
    if len(value) > 100:
        raise ValueError("電子郵件長度須在 100 字元以內")
    return value


Email = Annotated[EmailStr, BeforeValidator(normalize_email), AfterValidator(limit_email)]


class RequestBody(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SignIn(RequestBody):
    email: Email
    password: ExistingPassword


class SignUp(SignIn):
    user_name: Name
    password: Password


class ProfileUpdate(RequestBody):
    user_name: Name
    email: Email | None = None
    current_password: ExistingPassword | None = None


class PasswordUpdate(RequestBody):
    current_password: ExistingPassword
    new_password: Password


class UserAccess(RequestBody):
    status: ActiveStatus
    roles: Annotated[set[Role], Field(min_length=1, max_length=4)]


class UserView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: int
    user_name: str
    email: str
    status: ActiveStatus
    roles: list[Role]
