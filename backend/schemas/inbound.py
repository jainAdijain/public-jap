"""What an inbound-email service posts to JAP (IDEA-16 route B, TEN-9)."""

from pydantic import BaseModel, Field


class InboundEmail(BaseModel):
    """One delivered message. Only the recipient and the text are wanted; whatever else
    the service sends is ignored rather than stored.

    A service that has already pulled the text out sends `text`; one that has only the
    message as it arrived (the Cloudflare Worker in infra/cloudflare/) sends `raw`, and JAP
    reads the text, the sender and the subject out of it with Python's own parser, so the
    Worker needs no library of its own."""

    to: str = Field(max_length=320)  # jap+<token>@...: the envelope recipient
    text: str = Field(default="", max_length=100_000)
    raw: str = Field(default="", max_length=2_000_000)
    sender: str = Field(default="", max_length=320)
    subject: str = Field(default="", max_length=1000)
    # How many characters the code has. Greenhouse's is 8; the form says so and
    # submit_form passes it on, so this is only the default for a service that cannot.
    length: int = Field(default=8, ge=4, le=16)


class InboundTaken(BaseModel):
    """Whether a code was found and given to an application that was waiting, or the mail
    was Gmail confirming the address and was kept for Settings (TEN-9)."""

    taken: bool
    confirmation: bool = False
