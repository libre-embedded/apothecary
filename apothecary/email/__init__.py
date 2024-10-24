"""
A module implementing email-related interfaces.
"""

# built-in
from contextlib import contextmanager
from email.headerregistry import Address
from email.message import EmailMessage
import smtplib
from typing import Iterator

# internal
from apothecary.libre_embedded import BOT_ADDRESS, EMAIL_SERVER
from apothecary.libre_embedded.ssl import SSL_HOSTNAME, ssl_context

# third-party
from markdown import markdown

# SAMPLE_MARKDOWN = """\
# # Libre Embedded
#
# **Free as in freedom.**
#
# *Site under construction!*
#
# (consider [sponsoring development](https://github.com/sponsors/vkottler))
# """
#
# with send_markdown_email("markdown email testing", SAMPLE_MARKDOWN) as msg:
#     msg["To"] = (
#         Address(username="vaughnkottler", domain="gmail.com"),
#         Address(username="mmbrea", domain="hotmail.com"),
#     )


@contextmanager
def send_markdown_email(
    subject: str,
    content: str,
    host: str = EMAIL_SERVER,
    local_hostname: str = SSL_HOSTNAME,
    from_addr: Address = BOT_ADDRESS,
) -> Iterator[EmailMessage]:
    """A utility for sending a markdown email."""

    with smtplib.SMTP_SSL(
        host=host,
        local_hostname=local_hostname,
        context=ssl_context(),
    ) as smtp:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = from_addr
        msg.set_content(content)
        msg.add_alternative(markdown(content), subtype="html")

        # Caller should set 'To'.
        yield msg

        smtp.send_message(msg)
