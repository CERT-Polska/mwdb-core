import hashlib

from .relations import *
from .utils import ShouldRaise, rand_string


def test_adding_config_with_inblobs(admin_session):
    testCase = RelationTestCase(admin_session)

    Alice = testCase.new_user("Alice", capabilities=["reading_blobs", "adding_blobs", "adding_configs"])

    config_json = {
        "cnc": [1, 2, 3],
        "raw_cfg": {
            "in-blob": {
                "blob_name": "In blob name",
                "blob_type": "Blob type",
                "content": "Blob content"
            }
        },
        "peers": {
            "in-blob": {
                "blob_name": "Peers blob name",
                "blob_type": "Peers blob type",
                "content": "Hello"
            }
        }
    }

    config = Alice.session.add_config(None, "malwarex", config_json)

    assert sorted([config["cfg"]["raw_cfg"]["in-blob"], config["cfg"]["peers"]["in-blob"]]) == \
           sorted([config["children"][0]["id"], config["children"][1]["id"]])

    blob1 = Alice.session.get_blob(config["children"][0]["id"])
    blob2 = Alice.session.get_blob(config["children"][1]["id"])

    assert blob1["blob_name"] in ["In blob name", "Peers blob name"] and \
           blob2["blob_name"] in ["In blob name", "Peers blob name"]


def test_config_search_by_tags_transactional_added(admin_session):
    test = admin_session

    config_json = {
        "cnc": [1, 2, 3],
        "raw_cfg": {
            "in-blob": {
                "blob_name": "In blob name",
                "blob_type": "Blob type",
                "content": "Blob content"
            }
        },
        "peers": {
            "in-blob": {
                "blob_name": "Peers blob name",
                "blob_type": "Peers blob type",
                "content": "Hello"
            }
        }
    }

    tag_1 = rand_string(15)
    tag_2 = rand_string(15)
    tags = [{"tag": tag_1}, {"tag": tag_2}]

    config = test.add_config(None, "malwarex", config_json, tags)

    config_found_by_tag_1 = test.search(f'tag:{tag_1}')
    config_found_by_tag_2 = test.search(f'tag:{tag_2}')
    assert len(config_found_by_tag_1) > 0
    assert len(config_found_by_tag_2) > 0

    first_found_obj = config_found_by_tag_1[0]
    second_found_obj = config_found_by_tag_2[0]

    config_search_1 = test.get_config(first_found_obj["id"])
    config_search_2 = test.get_config(second_found_obj["id"])

    assert config_search_1["id"] == config["id"]
    assert config_search_2["id"] == config["id"]


def test_config_search_multi(admin_session):
    test = admin_session

    config_json_insert_1 = rand_string(15)
    config_json_1 = {
        "cnc": [1, 2, config_json_insert_1],
        "raw_cfg": {
            "in-blob": {
                "blob_name": "In blob name",
                "blob_type": "Blob type",
                "content": "Blob content"
            }
        },
        "peers": {
            "in-blob": {
                "blob_name": "Peers blob name",
                "blob_type": "Peers blob type",
                "content": "Hello"
            }
        }
    }

    config_json_insert_2 = rand_string(15)
    config_json_2 = {
        "cnc": [1, 3, config_json_insert_2],
        "raw_cfg": {
            "in-blob": {
                "blob_name": "In blob name",
                "blob_type": "Blob type",
                "content": "Blob content"
            }
        },
        "peers": {
            "in-blob": {
                "blob_name": "Peers blob name",
                "blob_type": "Peers blob type",
                "content": "Hello world"
            }
        }
    }

    config_1 = test.add_config(None, "malwarex", config_json_1)
    config_2 = test.add_config(None, "malwarex", config_json_2)

    # config cfg and dhash search
    query = f'config.multi:"{config_json_insert_1} {config_2["id"]}"'
    found_objs = test.search(query)
    assert len(found_objs) == 2

    # only cfg content search in multi field
    query = f'config.multi:"{config_json_insert_1}"'
    found_obj = test.search(query)[0]
    assert found_obj["id"] == config_1["id"]

    # only blog dhash search in multi field
    query = f'config.multi:"{config_2["id"]}"'
    found_obj = test.search(query)[0]
    assert config_2["id"] == found_obj["id"]


def test_config_search_upload_count(admin_session):
    value_1 = rand_string()
    value_2 = rand_string()
    config_json = {
        "cnc": [1, 2, 3],
        "raw_cfg": {
            "in-blob": {
                "blob_name": value_1,
                "blob_type": "Blob type",
                "content": "Blob content"
            }
        },
        "peers": {
            "in-blob": {
                "blob_name": "Peers blob name",
                "blob_type": "Peers blob type",
                "content": value_2
            }
        }
    }

    tag = rand_string(15)

    # create 2 test users
    test_users = []
    for _ in range(2):
        user_name = random_name()
        user_password = random_name()
        admin_session.register_user(user_name, user_password, ["adding_tags", "adding_configs", "adding_blobs"])
        test_users.append({'user_name': user_name, 'user_password': user_password})

    users_session = MwdbTest()
    for user in test_users:
        users_session.login_as(user['user_name'], user['user_password'])
        config = users_session.add_config(None, "malwarex", config_json)
        users_session.add_tag(config["id"], tag)

    found_configs = admin_session.search(f'tag:{tag} AND config.upload_count:{len(test_users)}')
    assert len(found_configs) == 1

    found_configs = users_session.search(f'tag:{tag} AND config.upload_count:[{len(test_users)} TO *]')
    assert len(found_configs) == 1

    found_configs = users_session.search(f'tag:{tag} AND config.upload_count:[* TO {len(test_users)}]')
    assert len(found_configs) == 1

    found_configs = users_session.search(f'tag:{tag} AND config.upload_count:{{{len(test_users)} TO *]')
    assert len(found_configs) == 0

    found_configs = users_session.search(f'tag:{tag} AND config.upload_count:[* TO {len(test_users)}}}')
    assert len(found_configs) == 0


def _sha256(text):
    return hashlib.sha256(str(text).encode("utf-8")).hexdigest()


def _config_pair_list(dict_value):
    """
    List-of-pairs form of a dict that has the same config_dhash as the
    original dict: config_dhash({"x": 1}) == config_dhash([["x", sha256("1")]]).
    """
    return [[key, _sha256(dict_value[key])] for key in dict_value]


def test_config_reupload_in_different_form_is_rejected(admin_session):
    testCase = RelationTestCase(admin_session)
    Alice = testCase.new_user("Alice", capabilities=["adding_configs"])

    # Structurally different cfg forms that have the same config_dhash
    # as the originally uploaded configuration
    collisions = [
        (
            {"raw_cfg": {"x": 1, "y": "z"}},
            {"raw_cfg": _config_pair_list({"x": 1, "y": "z"})},
        ),
        (
            {"outer": {"inner": {"b": "c"}}},
            {"outer": {"inner": _config_pair_list({"b": "c"})}},
        ),
    ]

    for original, different_form in collisions:
        Alice.session.add_config(None, "malwarex", original)

        # The dhash refers to an existing object, but the uploaded form
        # is not the same configuration: the re-use must be refused
        with ShouldRaise(status_code=409):
            Alice.session.add_config(None, "malwarex", different_form)


def test_config_reupload_scalar_of_container_is_rejected(admin_session):
    testCase = RelationTestCase(admin_session)
    Alice = testCase.new_user("Alice", capabilities=["adding_configs"])

    # Values [], {} and "[]" all have the same config_dhash,
    # but they are different configurations
    Alice.session.add_config(None, "malwarex", {"junk": []})

    for different_form in ({"junk": "[]"}, {"junk": {}}):
        with ShouldRaise(status_code=409):
            Alice.session.add_config(None, "malwarex", different_form)


def test_config_reupload_reordered_is_reused(admin_session):
    testCase = RelationTestCase(admin_session)
    Alice = testCase.new_user("Alice", capabilities=["adding_configs"])

    config_json = {
        "cnc": ["a.example", "b.example", "c.example"],
        "swp": {"id": 1, "ver": 2},
    }
    config = Alice.session.add_config(None, "malwarex", config_json)

    # Lists are hashed like multisets and dictionary keys are hashed
    # non-orderwise, so this is the same configuration
    reordered = {
        "cnc": ["c.example", "a.example", "b.example"],
        "swp": {"ver": 2, "id": 1},
    }
    reupload = Alice.session.add_config(None, "malwarex", reordered)
    assert reupload["id"] == config["id"]


def test_config_reupload_stringified_scalar_is_reused(admin_session):
    testCase = RelationTestCase(admin_session)
    Alice = testCase.new_user("Alice", capabilities=["adding_configs"])

    # Scalar values are stringified during hashing, so 8080 and "8080"
    # are considered the same configuration
    config = Alice.session.add_config(None, "malwarex", {"port": 8080})
    reupload = Alice.session.add_config(None, "malwarex", {"port": "8080"})
    assert reupload["id"] == config["id"]


def test_config_in_blob_list_form_is_not_reused(admin_session):
    """
    Regression test: 'in-blob' references are validated only in the
    dictionary form. The list form below used to bypass that check and,
    because it shares the same config_dhash with the dictionary form,
    re-used the existing object: the uploader got access to someone
    else's config and, by propagation, to the private blob embedded in it.
    """
    testCase = RelationTestCase(admin_session)
    Alice = testCase.new_user(
        "Alice", capabilities=["adding_blobs", "adding_configs"]
    )
    Mallory = testCase.new_user("Mallory", capabilities=["adding_configs"])

    blob_content = "Blob content " + rand_string()
    config = Alice.session.add_config(
        None,
        "malwarex",
        {
            "raw_cfg": {
                "in-blob": {
                    "blob_name": "In blob name",
                    "blob_type": "Blob type",
                    "content": blob_content,
                }
            }
        },
    )
    blob_id = config["cfg"]["raw_cfg"]["in-blob"]

    # Same config_dhash as Alice's config, but in a form that is not
    # verified against the referenced blob
    same_hash_form = {"raw_cfg": [["in-blob", _sha256(blob_id)]]}
    with ShouldRaise(status_code=409):
        Mallory.session.add_config(None, "malwarex", same_hash_form)

    # The rejected upload doesn't give access to the existing object
    # nor to the blob embedded in it
    with ShouldRaise(status_code=404):
        Mallory.session.get_config(config["id"])
    with ShouldRaise(status_code=404):
        Mallory.session.get_blob(blob_id)

    # Alice's config is untouched
    assert Alice.session.get_config(config["id"])["id"] == config["id"]


