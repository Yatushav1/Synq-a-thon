import re


PHONE_PATTERN = re.compile(
    r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)"
)

AADHAAR_PATTERN = re.compile(
    r"(?<!\d)\d{4}[\s-]?\d{4}[\s-]?\d{4}(?!\d)"
)

DL_PATTERN = re.compile(
    r"\b[A-Z]{2}[\s-]?\d{2}[\s-]?\d{11}\b",
    re.IGNORECASE
)


def mask_phone(value):
    if not value:
        return value

    value = str(value)

    return PHONE_PATTERN.sub(
        "[PHONE_REDACTED]",
        value
    )


def mask_aadhaar(value):
    if not value:
        return value

    value = str(value)

    return AADHAAR_PATTERN.sub(
        "[AADHAAR_REDACTED]",
        value
    )


def mask_license(value):
    if not value:
        return value

    value = str(value)

    return DL_PATTERN.sub(
        "[LICENSE_REDACTED]",
        value
    )


def mask_text(text):
    """Remove common PII from arbitrary text."""

    if not text:
        return text

    text = mask_phone(text)
    text = mask_aadhaar(text)
    text = mask_license(text)

    return text


def mask_driver_record(driver):
    """Create a safe driver record."""

    safe_driver = dict(driver)

    safe_driver["name"] = "[REDACTED]"
    safe_driver["phone"] = "[PHONE_REDACTED]"
    safe_driver["dl_number"] = "[LICENSE_REDACTED]"
    safe_driver["aadhaar"] = "[AADHAAR_REDACTED]"

    return safe_driver