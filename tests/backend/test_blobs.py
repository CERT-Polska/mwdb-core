from .relations import *
from .utils import ShouldRaise, random_name, rand_string


def test_adding_blobs(admin_session):
    testCase = RelationTestCase(admin_session)

    Alice = testCase.new_user("Alice", capabilities=["reading_blobs", "adding_blobs"])
    blob = Alice.session.add_blob(None, blobname="malwarex.blob", blobtype="inject", content="""
    TESTTESTTESTTESTTESTTESTTESTTESTTESTTEST
    Binary junk: \x00\x01\x02\x03\x04\x05\x07

    HELLO WORLD!
    ========""" + random_name() + "XPADDINGX" * 60)

    assert "\x00\x01" in Alice.session.get_blob(blob["id"])["content"]


def test_blob_permissions(admin_session):
    testCase = RelationTestCase(admin_session)

    Alice = testCase.new_user("Alice", capabilities=["reading_blobs", "adding_blobs"])
    Bob = testCase.new_user("Blob")

    SampleA = testCase.new_sample("SampleA")
    SampleB = testCase.new_sample("SampleB")
    BlobA = testCase.new_blob("BlobA")
    BlobB = testCase.new_blob("BlobB")
    BlobC = testCase.new_blob("BlobC")

    SampleA([
        SampleB(),
        BlobA(),
        BlobB(),
        BlobC()
    ]).create()

    SampleA.create(Alice)
    SampleA.create(Bob)

    SampleA([
        SampleB(should_access=[Alice, Bob]),
        BlobA(should_access=[Alice, Bob]),
        BlobB(should_access=[Alice, Bob]),
        BlobC(should_access=[Alice, Bob])
    ], should_access=[Alice, Bob]).test()


def test_blog_search_by_tags_transactional_added(admin_session):
    test = admin_session

    blob_name = rand_string(15)
    tag_1 = rand_string(15)
    tag_2 = rand_string(15)
    tags = [{"tag": tag_1}, {"tag": tag_2}]

    blob = test.add_blob(None, blobname=blob_name, blobtype="inject", content="""
    Binary junk: \x00\x01\x02\x03\x04\x05\x07
    HELLO WORLD!
    ========""" + random_name(), tags=tags)

    blobs_found_by_tag_1 = test.search(f'tag:{tag_1}')
    blobs_found_by_tag_2 = test.search(f'tag:{tag_2}')
    assert len(blobs_found_by_tag_1) > 0
    assert len(blobs_found_by_tag_2) > 0

    first_found_obj = blobs_found_by_tag_1[0]
    second_found_obj = blobs_found_by_tag_2[0]

    blob_search_1 = test.get_blob(first_found_obj["id"])
    blob_search_2 = test.get_blob(second_found_obj["id"])

    assert blob_search_1["id"] == blob["id"]
    assert blob_search_2["id"] == blob["id"]


def test_blob_search_multi(admin_session):
    test = admin_session

    blob_name_1 = rand_string(15)
    blob_content_insert_1 = rand_string(15)
    blob_content_1 = """
    Binary junk: \x00\x01\x02\x03\x04\x05\x07
    HELLO WORLD!
    ========""" + blob_content_insert_1 + """
    HELLO WORLD
    """

    blob_name_2 = rand_string(15)
    blob_content_insert_2 = rand_string(15)
    blob_content_2 = """
    Binary junk: \x00\x01\x02\x03\x04\x05\x07
    HELLO WORLD!
    ========""" + blob_content_insert_2 + """
    HELLO WORLD
    """

    blob_1 = test.add_blob(None, blobname=blob_name_1, blobtype="inject", content=blob_content_1)
    blob_2 = test.add_blob(None, blobname=blob_name_2, blobtype="inject", content=blob_content_2)

    # blob content and dhash search
    query = f'blob.multi:"{blob_content_insert_1} {blob_2["id"]}"'
    found_objs = test.search(query)
    assert len(found_objs) == 2

    # only blog content search in multi field
    query = f'blob.multi:"{blob_content_insert_1}"'
    found_obj = test.search(query)[0]
    assert found_obj["id"] == blob_1["id"]

    # only blog dhash search in multi field
    query = f'blob.multi:"{blob_2["id"]}"'
    found_obj = test.search(query)[0]
    assert blob_2["id"] == found_obj["id"]


def test_blob_search_upload_count(admin_session):
    blob_name = rand_string(15)
    blob_content = """
    TESTTESTTESTTESTTESTTESTTESTTESTTESTTEST
    Binary junk: \x00\x01\x02\x03\x04\x05\x07

    HELLO WORLD!
    ========""" + rand_string(10)
    
    tag = rand_string(15)

    # create 2 test users
    test_users = []
    for _ in range(2):
        user_name = random_name()
        user_password = random_name()
        admin_session.register_user(user_name, user_password, ["adding_tags", "reading_blobs", "adding_blobs"])
        test_users.append({'user_name': user_name, 'user_password': user_password})

    users_session = MwdbTest()
    for user in test_users:
        users_session.login_as(user['user_name'], user['user_password'])
        blob = users_session.add_blob(None, blobname=blob_name, blobtype="inject", content=blob_content)
        users_session.add_tag(blob["id"], tag)

    found_configs = admin_session.search(f'tag:{tag}')
    assert len(found_configs) == 1

    found_configs = admin_session.search(f'tag:{tag} AND blob.upload_count:{len(test_users)}')
    assert len(found_configs) == 1

    found_configs = users_session.search(f'tag:{tag} AND blob.upload_count:[{len(test_users)} TO *]')
    assert len(found_configs) == 1

    found_configs = users_session.search(f'tag:{tag} AND blob.upload_count:[* TO {len(test_users)}]')
    assert len(found_configs) == 1

    found_configs = users_session.search(f'tag:{tag} AND blob.upload_count:{{{len(test_users)} TO *]')
    assert len(found_configs) == 0

    found_configs = users_session.search(f'tag:{tag} AND blob.upload_count:[* TO {len(test_users)}}}')
    assert len(found_configs) == 0


def test_blob_reupload_with_identical_content_is_reused(admin_session):
    testCase = RelationTestCase(admin_session)
    Alice = testCase.new_user("Alice", capabilities=["reading_blobs", "adding_blobs"])
    Bob = testCase.new_user("Bob", capabilities=["reading_blobs", "adding_blobs"])

    # Blob identity is the SHA256 hash of the content itself, so uploading
    # the same content re-uses the same object: within the "possession equals
    # access" model the uploader then gets access to the existing blob
    blob_content = "Blob content " + random_name()
    alice_blob = Alice.session.add_blob(
        None, blobname="Alice blob name", blobtype="inject", content=blob_content
    )
    bob_blob = Bob.session.add_blob(
        None, blobname="Bob blob name", blobtype="other", content=blob_content
    )

    assert bob_blob["id"] == alice_blob["id"]
    assert Bob.session.get_blob(alice_blob["id"])["content"] == blob_content


def test_blob_reupload_doesnt_expose_parent_config(admin_session):
    testCase = RelationTestCase(admin_session)
    Alice = testCase.new_user(
        "Alice", capabilities=["reading_blobs", "adding_blobs", "adding_configs"]
    )
    Bob = testCase.new_user("Bob", capabilities=["reading_blobs", "adding_blobs"])

    # Alice uploads a config with an embedded blob:
    # the blob becomes a child of her config
    blob_content = "Blob content " + random_name()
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

    # Bob re-uploads the identical blob content
    # and gets access to the blob itself
    bob_blob = Bob.session.add_blob(
        None, blobname="Bob blob name", blobtype="inject", content=blob_content
    )
    assert bob_blob["id"] == blob_id

    # ... but the re-used blob doesn't reveal its private parent: the config
    # embedding it stays invisible and is not listed as a parent of the blob
    assert Bob.session.get_blob(blob_id)["parents"] == []
    with ShouldRaise(status_code=404):
        Bob.session.get_config(config["id"])


