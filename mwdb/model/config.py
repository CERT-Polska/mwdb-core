from typing import Any, Dict

from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.hybrid import hybrid_property

from mwdb.core.karton import send_config_to_karton
from mwdb.core.util import config_decode, config_dhash, config_encode, config_equal

from . import db
from .object import Object


class ConfigContentMismatchError(Exception):
    """
    Raised when an existing object has the same dhash as the uploaded
    configuration, but its stored contents are not semantically equal
    to the uploaded configuration contents (e.g. a config_dhash collision
    between structurally different cfg forms).
    """

    pass


class Config(Object):
    family = db.Column(db.String(32, collation="C"), index=True)
    config_type = db.Column(db.String(32, collation="C"), index=True)
    _cfg = db.Column("cfg", JSONB)

    __mapper_args__ = {
        "polymorphic_identity": "static_config",
    }

    @property
    def latest_config(self):
        raise NotImplementedError()

    @hybrid_property
    def cfg(self):
        return config_decode(self._cfg)

    @classmethod
    def get_or_create(
        cls,
        cfg,
        family,
        share_3rd_party,
        config_type=None,
        parent=None,
        attributes=None,
        share_with=None,
        analysis_id=None,
        tags=None,
    ):
        dhash = config_dhash(cfg)
        encoded_cfg = config_encode(cfg)

        def validate_existing(existing):
            # For configurations, equality of contents must be checked
            # as well: config_dhash alone is not sufficient, because it
            # also collides for structurally different cfg forms
            # (e.g. dict vs. list of key-value pairs).
            if not config_equal(existing._cfg, encoded_cfg):
                raise ConfigContentMismatchError

        cfg_obj = Config(
            dhash=dhash,
            _cfg=encoded_cfg,
            family=family,
            config_type=config_type or "static",
            share_3rd_party=share_3rd_party,
        )
        return cls._get_or_create(
            cfg_obj,
            share_3rd_party=share_3rd_party,
            parent=parent,
            attributes=attributes,
            share_with=share_with,
            analysis_id=analysis_id,
            tags=tags,
            validate_existing=validate_existing,
        )

    def _send_to_karton(self, arguments: Dict[str, Any]):
        return send_config_to_karton(self, arguments)


db.Index("ix_object_cfg", Config._cfg, postgresql_using="gin")

# Compatibility reasons
StaticConfig = Config
