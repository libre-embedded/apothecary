"""
YouTube API video upload script.
"""

# built-in
from asyncio import get_running_loop
import functools
import http.client as httplib
from logging import getLogger
import os
from pathlib import Path
import random
import time
from typing import Any

# third-party
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload
import httplib2
from oauth2client.client import flow_from_clientsecrets
from oauth2client.file import Storage
from oauth2client.tools import _CreateArgumentParser, run_flow
from vcorelib.logging import log_time

MAX_SHORT_S = 180

# Explicitly tell the underlying HTTP transport library not to retry, since
# we are handling retry logic ourselves.
httplib2.RETRIES = 1

# Maximum number of times to retry before giving up.
MAX_RETRIES = 10

# Always retry when these exceptions are raised.
RETRIABLE_EXCEPTIONS = (
    httplib2.HttpLib2Error,
    IOError,
    httplib.NotConnected,
    httplib.IncompleteRead,
    httplib.ImproperConnectionState,
    httplib.CannotSendRequest,
    httplib.CannotSendHeader,
    httplib.ResponseNotReady,
    httplib.BadStatusLine,
)

# Always retry when an apiclient.errors.HttpError with one of these status
# codes is raised.
RETRIABLE_STATUS_CODES = [500, 502, 503, 504]

# The CLIENT_SECRETS_FILE variable specifies the name of a file that contains
# the OAuth 2.0 information for this application, including its client_id and
# client_secret. You can acquire an OAuth 2.0 client ID and client secret from
# the Google API Console at
# https://console.cloud.google.com/.
# Please ensure that you have enabled the YouTube Data API for your project.
# For more information about using OAuth2 to access the YouTube Data API, see:
#   https://developers.google.com/youtube/v3/guides/authentication
# For more information about the client_secrets.json file format, see:
#   https://developers.google.com/api-client-library/python/guide/aaa_client_secrets
CLIENT_SECRETS_FILE = "client_secrets.json"

# This OAuth 2.0 access scope allows an application to upload files to the
# authenticated user's YouTube channel, but doesn't allow other types of
# access.
YOUTUBE_UPLOAD_SCOPE = "https://www.googleapis.com/auth/youtube.upload"
YOUTUBE_API_SERVICE_NAME = "youtube"
YOUTUBE_API_VERSION = "v3"

# This variable defines a message to display if the CLIENT_SECRETS_FILE is
# missing.
MISSING_CLIENT_SECRETS_MESSAGE = f"""
WARNING: Please configure OAuth 2.0

To make this sample run you will need to populate the client_secrets.json file
found at:

   {os.path.abspath(os.path.join(os.path.dirname(__file__),
    CLIENT_SECRETS_FILE))}

with information from the API Console
https://console.cloud.google.com/

For more information about the client_secrets.json file format, please visit:
https://developers.google.com/api-client-library/python/guide/aaa_client_secrets
"""

VALID_PRIVACY_STATUSES = ("public", "private", "unlisted")
LOG = getLogger(__name__)


def get_authenticated_service(args):
    """todo"""

    flow = flow_from_clientsecrets(
        CLIENT_SECRETS_FILE,
        scope=YOUTUBE_UPLOAD_SCOPE,
        message=MISSING_CLIENT_SECRETS_MESSAGE,
    )

    storage = Storage("oauth2.json")
    credentials = storage.get()

    if credentials is None or credentials.invalid:
        credentials = run_flow(flow, storage, args)

    return build(
        YOUTUBE_API_SERVICE_NAME,
        YOUTUBE_API_VERSION,
        http=credentials.authorize(httplib2.Http()),
    )


def initialize_upload(youtube, options) -> Any:
    """todo"""

    tags = None
    if options.keywords:
        tags = options.keywords.split(",")

    body = {
        "snippet": {
            "title": options.title,
            "description": options.description,
            "tags": tags,
            "categoryId": options.category,
        },
        "status": {
            "privacyStatus": VALID_PRIVACY_STATUSES[2],
            "embeddable": True,
            "publicStatsViewable": True,
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": False,
            "license": "youtube",
            # publishAt
        },
        # recordingDetails.recordingDate
    }

    # Call the API's videos.insert method to create and upload the video.
    insert_request = youtube.videos().insert(
        part=",".join(body.keys()),
        body=body,
        # The chunksize parameter specifies the size of each chunk of data, in
        # bytes, that will be uploaded at a time. Set a higher value for
        # reliable connections as fewer chunks lead to faster uploads. Set a
        # lower value for better recovery on less reliable connections.
        #
        # Setting "chunksize" equal to -1 in the code below means that the
        # entire file will be uploaded in a single HTTP request. (If the
        # upload fails, it will still be retried where it left off.) This is
        # usually a best practice, but if you're using Python older than 2.6
        # or if you're running on App Engine, you should set the chunksize to
        # something like 1024 * 1024 (1 megabyte).
        media_body=MediaFileUpload(options.file, chunksize=-1, resumable=True),
    )

    return resumable_upload(insert_request)  # type: ignore


# This method implements an exponential backoff strategy to resume a
# failed upload.
def resumable_upload(request):
    """tood"""

    response = None
    error = None
    retry = 0
    while response is None:
        try:
            status, response = request.next_chunk()
            LOG.info("(%s) %s", status, response)
        except HttpError as e:
            if e.resp.status in RETRIABLE_STATUS_CODES:
                error = (
                    f"A retriable HTTP error {e.resp.status} "
                    f"occurred:\n{e.content}"
                )
            else:
                raise
        except RETRIABLE_EXCEPTIONS as e:
            error = f"A retriable error occurred: {e}"

        if error is not None:
            LOG.error(error)
            retry += 1
            if retry > MAX_RETRIES:
                LOG.error("No longer attempting to retry.")
                return response

            max_sleep = 2**retry
            sleep_seconds = random.random() * max_sleep
            LOG.info("Sleeping %d seconds and then retrying...", sleep_seconds)
            time.sleep(sleep_seconds)

    return response


def thumbnail(image: Path, video_id: str) -> Any:
    """Upload a thumbnail image for a video."""

    youtube = get_authenticated_service(  # type: ignore
        _CreateArgumentParser().parse_args([]),
    )

    set_request = youtube.thumbnails().set(  # pylint: disable=no-member
        videoId=video_id,
        media_body=MediaFileUpload(str(image), chunksize=-1, resumable=True),
    )

    return resumable_upload(set_request)  # type: ignore


async def async_thumbnail(image: Path, video_id: str) -> Any:
    """Upload a thumbnail image for a video."""

    return await get_running_loop().run_in_executor(
        None, thumbnail, image, video_id
    )


def upload(
    video: Path,
    title: str,
    description: str,
    *keywords: str,
    music: bool = False,
) -> Any:
    """Upload a YouTube video."""

    argparser = _CreateArgumentParser()

    argparser.add_argument("--file", required=True)
    argparser.add_argument("--title", required=True)
    argparser.add_argument("--description", required=True)

    # https://developers.google.com/youtube/v3/docs/videoCategories/list
    argparser.add_argument("--category", required=True)

    argparser.add_argument("--keywords", help="comma separated", default="")

    cli_args = [
        "--file",
        str(video),
        "--title",
        title,
        "--description",
        description,
        "--category",
        "10" if music else "20",  # 10 - Music, 20 - Gaming
    ]
    if keywords:
        cli_args.append("--keywords")
        cli_args.append(",".join(keywords))

    args = argparser.parse_args(cli_args)

    assert os.path.exists(args.file), args.file

    with log_time(
        LOG, "Uploading '%s' as '%s'", str(video), title, reminder=True
    ):
        # should run this in executor and make this function async
        return initialize_upload(
            get_authenticated_service(args),  # type: ignore
            args,
        )


async def async_upload(
    video: Path,
    title: str,
    description: str,
    *keywords: str,
    music: bool = False,
) -> Any:
    """Upload a YouTube video."""

    return await get_running_loop().run_in_executor(
        None,
        functools.partial(
            upload, video, title, description, *keywords, music=music
        ),
    )
