"""
A module implementing libre-embedded specific SSL interfaces.
"""

# built-in
import ssl

SSL_CERT = "/opt/libre-embedded/site.cert"
SSL_KEY = "/opt/libre-embedded/site.key"

SSL_HOSTNAME = "vaughnkottler.com"


def ssl_context(client: bool = True) -> ssl.SSLContext:
    """Get an SSL context."""

    context = ssl.create_default_context(
        purpose=ssl.Purpose.SERVER_AUTH if client else ssl.Purpose.CLIENT_AUTH
    )
    context.load_cert_chain(SSL_CERT, keyfile=SSL_KEY)
    return context
