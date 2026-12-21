import pytest

from leasing_desk.privacy import mask_contacts

MOBILE = "50" + "1234567"


@pytest.mark.parametrize(
    "contact",
    [
        "0" + MOBILE,
        "+971 50 " + "123 4567",
        "٠٥٠" + "١٢٣٤٥٦٧",
        "04 " + "123 4567",
        "+44 20 " + "7946 0958",
        "0044 7700 " + "900123",
        "50 123 " + "4567",
    ],
)
def test_masks_phone_numbers(contact):
    assert mask_contacts(f"call {contact} today") == "call [PHONE] today"


def test_masks_emails():
    assert mask_contacts("write to sara.k+home@example.co.uk.") == "write to [EMAIL]."


@pytest.mark.parametrize(
    "text",
    [
        "2 bed, 130,000 to 150,000, 4 cheques",
        "budget 120000 - 130000",
        "move by 2027-02-01",
        "max 10k a month, 1 bed",
        "الميزانية 100 ألف",
    ],
)
def test_leaves_the_rest_alone(text):
    assert mask_contacts(text) == text
