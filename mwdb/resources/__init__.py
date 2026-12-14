import uuid
from functools import wraps
from json import JSONDecodeError

from flask import g
from marshmallow import EXCLUDE, ValidationError
from werkzeug.exceptions import BadRequest, Forbidden, NotFound, Unauthorized

from mwdb.core import log
from mwdb.core.auth import DownloadType
from mwdb.core.capabilities import Capabilities
from mwdb.model import Config, File, Group, Object, TextBlob

logger = log.getLogger()


def ensure_file_download_access(download_type):
    if download_type == DownloadType.raw:
        capability = Capabilities.downloading_files
    elif download_type == DownloadType.zip:
        capability = Capabilities.downloading_zipped_files
    else:
        raise ValueError(f"Unknown download type: {download_type}")

    if not g.auth_user or not g.auth_user.has_rights(capability):
        raise Forbidden(
            f"You don't have required capability ({capability}) to download this file"
        )


def requires_file_download_access(download_type):
    def decorator(f):
        @wraps(f)
        def endpoint(*args, **kwargs):
            ensure_file_download_access(download_type)
            return f(*args, **kwargs)

        return endpoint

    return decorator


def requires_capabilities(*required_caps):
    """
    Decorator for endpoints which require specific permission.
    Available capabilities are declared in capabilities.Capabilities
    """

    def decorator(f):
        @wraps(f)
        def endpoint(*args, **kwargs):
            for required_cap in required_caps:
                if not g.auth_user.has_rights(required_cap):
                    raise Forbidden(
                        f"You don't have required capability "
                        f"({required_cap}) to perform this action"
                    )
            return f(*args, **kwargs)

        return endpoint

    return decorator


def requires_authorization(f):
    """
    Decorator for endpoints which require authorization.
    """

    @wraps(f)
    def endpoint(*args, **kwargs):
        if not g.auth_user:
            raise Unauthorized("Not authenticated.")
        return f(*args, **kwargs)

    # Keep track of authenticated endpoints for API key policy
    # enforcement (see mwdb.core.service.Resource.dispatch_request)
    endpoint._requires_auth = True

    return endpoint


def allow_api_key(management=False):
    """
    Marks the endpoint as available for API key authentication.

    Is enforced along with the default-deny API key policy in
    mwdb.core.service.Resource.dispatch_request:

    - allow_api_key(): data-plane endpoints, available for all API keys
    - allow_api_key(management=True): management endpoints, available only
      for API keys that were issued with the "Allow management API" scope

    The policy applies only to endpoints that require authorization:
    without that marker, such endpoints reject requests authenticated
    with an API key (session tokens are not affected).

    Must be applied below requires_authorization/requires_capabilities.
    """

    def decorator(f):
        f._api_key_policy = "management" if management else "data"
        return f

    return decorator


def get_type_from_str(s):
    object_types = {"object": Object, "file": File, "config": Config, "blob": TextBlob}
    if s not in object_types:
        # Should never happen, routes should be restricted on route definition level
        raise ValueError(f"Incorrect object type '{s}'")
    return object_types[s]


def access_object(object_type, identifier):
    """
    Get object by provided string type and identifier
    :param object_type: String type [file, config, blob, object]
    :param identifier: Object identifier
    :return: Returns specified object or None when object doesn't exist,
             has different type or user doesn't have access to this object.
    """
    return get_type_from_str(object_type).access(identifier)


def loads_schema(request_data, schema):
    try:
        obj = schema.loads(request_data, unknown=EXCLUDE)
    except ValidationError as val_err:
        raise BadRequest(f"ValidationError: {val_err}")
    except JSONDecodeError as json_decode_err:
        raise BadRequest(f"JSONDecodeError: {json_decode_err}")

    return obj


def load_schema(request_data, schema):
    try:
        obj = schema.load(request_data, unknown=EXCLUDE)
    except ValidationError as val_err:
        raise BadRequest(f"ValidationError: {val_err}")
    except JSONDecodeError as json_decode_err:
        raise BadRequest(f"JSONDecodeError: {json_decode_err}")

    return obj


def get_shares_for_upload(upload_as):
    """
    Translates 'upload_as' value from API into list of groups that
    object will be shared with
    """
    if upload_as == "*":
        # If '*' is provided: share with all user's groups except 'public'
        share_with = [group for group in g.auth_user.groups if group.workspace]
    elif upload_as == "private":
        share_with = [Group.get_by_name(g.auth_user.login)]
    else:
        share_group = Group.get_by_name(upload_as)
        # Does group exist?
        if share_group is None:
            raise NotFound(f"Group {upload_as} doesn't exist")
        # Has user access to group?
        if share_group not in g.auth_user.groups and not g.auth_user.has_rights(
            Capabilities.sharing_with_all
        ):
            raise NotFound(f"Group {upload_as} doesn't exist")
        # Is group pending?
        if share_group.pending_group is True:
            raise NotFound(f"Group {upload_as} is pending")
        share_with = [share_group, Group.get_by_name(g.auth_user.login)]

    return share_with


def is_valid_uuid(value):
    try:
        uuid.UUID(value)
    except ValueError:
        return False
    return True
