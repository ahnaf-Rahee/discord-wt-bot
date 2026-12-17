import re
from typing import Optional
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

import db

USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_]{4,16}$")
SQUADRON_TAG_PATTERN = re.compile(r"^[A-Za-z0-9]{2,5}$")


class ValidationError(Exception):
    pass


def validate_username(username: str) -> str:
    cleaned = username.strip()

    if not cleaned:
        raise ValidationError("Username cannot be empty.")

    if len(cleaned) < 4 or len(cleaned) > 16:
        raise ValidationError("Username must be 4 to 16 characters long.")

    if not USERNAME_PATTERN.match(cleaned):
        raise ValidationError(
            "Username can only contain Latin letters, digits, and underscores."
        )

    if cleaned[0].isdigit():
        raise ValidationError("Username cannot start with a digit.")

    return cleaned


def validate_squadron_name(name: str) -> str:
    cleaned = name.strip()

    if not cleaned:
        raise ValidationError("Squadron name cannot be empty.")

    if len(cleaned) > 50:
        raise ValidationError("Squadron name is too long.")

    if any(c in cleaned for c in ["/", "\\", "?", "#", "&", "=", "%"]):
        raise ValidationError("Squadron name contains invalid characters.")

    return cleaned


def validate_squadron_tag(tag: str) -> str:
    cleaned = tag.strip().strip("[]")

    if not cleaned:
        raise ValidationError("Squadron tag cannot be empty.")

    if not SQUADRON_TAG_PATTERN.match(cleaned):
        raise ValidationError(
            "Squadron tag must be 2 to 5 letters or digits."
        )

    return cleaned


def is_valid_username(username: str) -> bool:
    try:
        validate_username(username)
        return True
    except ValidationError:
        return False


def is_valid_squadron_name(name: str) -> bool:
    try:
        validate_squadron_name(name)
        return True
    except ValidationError:
        return False


def sanitize_for_url(text: str) -> str:
    return text.strip().replace(" ", "%20")


if __name__ == "__main__":
    test_usernames = ["romarioKIEB", "ab", "123abc", "valid_name1", ""]
    for name in test_usernames:
        try:
            result = validate_username(name)
            print(f"VALID   : '{name}' -> '{result}'")
        except ValidationError as e:
            print(f"INVALID : '{name}' -> {e}")

    print()

    test_squadrons = ["Postmodern", "WAR THUNDER SQUAD", "", "bad/name"]
    for name in test_squadrons:
        try:
            result = validate_squadron_name(name)
            print(f"VALID   : '{name}' -> '{result}'")
        except ValidationError as e:
            print(f"INVALID : '{name}' -> {e}")