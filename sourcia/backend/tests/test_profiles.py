from app.profiles import profile_hash, vector_literal


def test_vector_literal_formatting():
    assert vector_literal([1, 0.5, 0.123456789]) == "[1,0.5,0.12345679]"


def test_profile_hash_changes_with_text_model_and_dimension():
    base = profile_hash("hồ sơ A", "titan-v2", 512)
    assert base == profile_hash("hồ sơ A", "titan-v2", 512)          # ổn định
    assert base != profile_hash("hồ sơ B", "titan-v2", 512)          # đổi hồ sơ
    assert base != profile_hash("hồ sơ A", "other-model", 512)       # đổi model
    assert base != profile_hash("hồ sơ A", "titan-v2", 1024)         # đổi số chiều