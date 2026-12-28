import pytest

from strataconf.fingerprint._transforms import apply_transform


class TestApplyTransform:
    def test_scalar(self):
        assert apply_transform("1.2.3", "minor_version") == "1.2"

    def test_string_is_treated_as_scalar(self):
        # A string is a Sequence, but must not be iterated character-by-character
        assert apply_transform("16.4.0", "major_version") == "16"

    def test_sequence_transforms_each_element(self):
        assert apply_transform(["1.2.3", "16.4.0"], "minor_version") == ["1.2", "16.4"]

    def test_tuple_returns_a_list(self):
        assert apply_transform(("1.2.3", "16.4.0"), "minor_version") == ["1.2", "16.4"]

    def test_mapping_transforms_each_value(self):
        assert apply_transform({"lib": "1.2.3", "tool": "16.4.0"}, "minor_version") == {
            "lib": "1.2",
            "tool": "16.4",
        }

    def test_nested_collections_recurse(self):
        value = {"libs": ["1.2.3", "3.4.5"], "tool": "16.4.0"}
        assert apply_transform(value, "minor_version") == {
            "libs": ["1.2", "3.4"],
            "tool": "16.4",
        }

    def test_unknown_transform_raises(self):
        with pytest.raises(ValueError, match="Unknown fingerprint transform"):
            apply_transform("1.2.3", "bogus_transform")

    def test_transform_error_propagates_from_within_a_collection(self):
        with pytest.raises(ValueError, match="unusable for a 0.x version"):
            apply_transform(["1.2.3", "0.9.3"], "major_version")

    @pytest.mark.parametrize("transform", ["minor_version()", "major_version(a)"])
    def test_version_transform_with_arguments_raises(self, transform):
        with pytest.raises(ValueError, match="does not take arguments"):
            apply_transform("1.2.3", transform)


class TestExcludeTransforms:
    def test_exclude_drops_only_top_level_keys(self):
        value = {"a": 1, "b": {"a": 2, "c": 3}, "d": [{"a": 4}]}
        assert apply_transform(value, "exclude(a)") == {"b": {"a": 2, "c": 3}, "d": [{"a": 4}]}

    def test_exclude_leaves_a_list_unchanged(self):
        assert apply_transform([{"a": 1, "b": 2}], "exclude(a)") == [{"a": 1, "b": 2}]

    def test_exclude_recursive_drops_keys_at_every_level(self):
        value = {"a": 1, "b": {"a": 2, "c": 3}, "d": [{"a": 4, "e": [{"a": 5, "f": 6}]}]}
        assert apply_transform(value, "exclude_recursive(a)") == {
            "b": {"c": 3},
            "d": [{"e": [{"f": 6}]}],
        }

    @pytest.mark.parametrize("name", ["exclude", "exclude_recursive"])
    @pytest.mark.parametrize("args", ["a,b-c", "a, b-c", " a , b-c "])
    def test_multiple_keys(self, name, args):
        assert apply_transform({"a": 1, "b-c": 2, "d": 3}, f"{name}({args})") == {"d": 3}

    @pytest.mark.parametrize("name", ["exclude", "exclude_recursive"])
    @pytest.mark.parametrize("value", ["a", 1, None, {}, {"b": {"c": 1}}])
    def test_values_without_the_key_are_unchanged(self, name, value):
        assert apply_transform(value, f"{name}(a)") == value

    @pytest.mark.parametrize("name", ["exclude", "exclude_recursive"])
    def test_input_is_not_mutated(self, name):
        value = {"a": 1, "b": [{"a": 2}]}
        apply_transform(value, f"{name}(a)")
        assert value == {"a": 1, "b": [{"a": 2}]}

    @pytest.mark.parametrize("name", ["exclude", "exclude_recursive"])
    @pytest.mark.parametrize("args", ["", "()", "( )", "(a,)", "(,a)"])
    def test_missing_or_empty_keys_raise(self, name, args):
        with pytest.raises(ValueError, match=f"'{name}' transform requires one or more"):
            apply_transform({"a": 1}, f"{name}{args}")

    @pytest.mark.parametrize("transform", ["exclude(a", "exclude(a.b)", "exclude(a)b"])
    def test_malformed_transform_raises(self, transform):
        with pytest.raises(ValueError, match="Unknown fingerprint transform"):
            apply_transform({"a": 1}, transform)
