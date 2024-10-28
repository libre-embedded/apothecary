"""
A module implementing libre-embedded specific SSL interfaces.
"""

# built-in
import ssl

# internal
from apothecary.libre_embedded.constants import LIBRE

SSL_CERT = str(LIBRE.joinpath("site.cert"))
SSL_KEY = str(LIBRE.joinpath("site.key"))
SSL_HOSTNAME = "vaughnkottler.com"


def ssl_context(client: bool = True) -> ssl.SSLContext:
    """Get an SSL context."""

    context = ssl.create_default_context(
        purpose=ssl.Purpose.SERVER_AUTH if client else ssl.Purpose.CLIENT_AUTH
    )
    context.load_cert_chain(SSL_CERT, keyfile=SSL_KEY)
    return context
