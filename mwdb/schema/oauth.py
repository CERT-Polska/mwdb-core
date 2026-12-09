from marshmallow import Schema, fields

from mwdb.model import OpenIDGroupManagementMode


class OpenIDProviderCreateRequestSchema(Schema):
    name = fields.Str(required=True, allow_none=False)
    client_id = fields.Str(required=True, allow_none=False)
    client_secret = fields.Str(required=True, allow_none=True)
    authorization_endpoint = fields.Str(required=True, allow_none=False)
    token_endpoint = fields.Str(required=True, allow_none=False)
    userinfo_endpoint = fields.Str(required=True, allow_none=False)
    jwks_endpoint = fields.Str(required=True, allow_none=True)
    logout_endpoint = fields.Str(required=False, allow_none=True)
    requires_approval = fields.Bool(required=False, allow_none=False, missing=False)
    oidc_groups_management_mode = fields.Enum(
        OpenIDGroupManagementMode,
        required=False,
        by_value=True,
        allow_none=True,
        missing=OpenIDGroupManagementMode.NONE,
    )
    oidc_groups_match_pattern = fields.Str(
        required=False, allow_none=True, missing=None
    )
    oidc_groups_replace_pattern = fields.Str(
        required=False, allow_none=True, missing=None
    )


class OpenIDProviderItemResponseSchema(OpenIDProviderCreateRequestSchema):
    pass


class OpenIDProviderUpdateRequestSchema(Schema):
    name = fields.Str(missing=None)
    client_id = fields.Str(missing=None)
    client_secret = fields.Str(missing=None)
    authorization_endpoint = fields.Str(missing=None)
    token_endpoint = fields.Str(missing=None)
    userinfo_endpoint = fields.Str(missing=None)
    jwks_endpoint = fields.Str(missing=None)
    logout_endpoint = fields.Str(missing=None)
    requires_approval = fields.Bool(missing=None)
    oidc_groups_management_mode = fields.Enum(
        OpenIDGroupManagementMode, by_value=True, missing=None
    )
    oidc_groups_match_pattern = fields.Str(missing=None)
    oidc_groups_replace_pattern = fields.Str(missing=None)


class OpenIDAuthorizeRequestSchema(Schema):
    code = fields.Str(required=True, allow_none=False)
    state = fields.Str(required=True, allow_none=False)
    nonce = fields.Str(required=True, allow_none=False)


class OpenIDProviderSuccessResponseSchema(Schema):
    name = fields.Str(required=True, allow_none=False)


class OpenIDProviderListResponseSchema(Schema):
    providers = fields.List(fields.Str(), required=True, allow_none=False)


class OpenIDLoginResponseSchema(Schema):
    authorization_url = fields.Str(required=True, allow_none=False)
    state = fields.Str(required=True, allow_none=False)
    nonce = fields.Str(required=True, allow_none=False)


class OpenIDLogoutLinkResponseSchema(Schema):
    url = fields.Str(required=True, allow_none=False)
