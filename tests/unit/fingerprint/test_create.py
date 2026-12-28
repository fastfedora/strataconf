from dataclasses import dataclass, field

import pytest

from fixtures.types import (
    FileCodeQualityMetrics,
    FileHalsteadMetrics,
    GenerateConfig,
    HalsteadMetrics,
)
from strataconf import Config
from strataconf.fingerprint.create import (
    _fingerprint_by_method,
    _fingerprint_value,
    _non_default_attributes,
    _parse_fingerprint_method,
    create_fingerprint,
)
from strataconf.utils.format import generate_hash

SETTING_PROMPT = "You are a refactoring agent."

# Golden hash values: these lock in byte-identity of fingerprint hashes across refactors. If
# one of these assertions fails, previously calibrated thresholds keyed by fingerprint will no
# longer resolve. Do not update these values without recalibrating.
SETTING_PROMPT_HASH = "cd64d32d762bfe2c15ebc51386a2d4a28933a8ccf8d2d4df3d2ac07888533b12"
DICT_VALUE_HASH = "5cbf723ebbba2cf35dc1b9f817af052dba82010f040b878f97892ba68d5b1785"


@dataclass
class SampleSettings:
    """Dataclass with a required field, a plain default and a default factory."""

    name: str
    retries: int = 3
    tags: list[str] = field(default_factory=list)


@dataclass
class VersionInfo:
    """Dataclass whose fields are version strings, for transforms over set-attrs-dict values."""

    library: str = "0.0.0"
    tool: str = "0.0.0"


def make_config(values: dict) -> Config:
    config = Config()
    config.add_defaults(values)
    return config


class TestCreateFingerprint:
    def test_golden_fingerprint(self):
        # The full fingerprint for a small fixed config, including exact hash strings
        config = make_config(
            {
                "models": {
                    "trusted": {"name": "trusted-model"},
                    "untrusted": {"name": "untrusted-model"},
                },
                "prompts": {"setting": SETTING_PROMPT},
                # An arbitrary path holding a dict, to cover hashing of non-scalar values
                "custom": {"options": {"depth": 2, "steps": [1, 2]}},
            }
        )
        spec = {
            "models": {
                "trusted": {"name": "value"},
                "untrusted": {"name": "value"},
            },
            "prompts": {"setting": "hash"},
            "custom": {"options": "hash"},
        }

        fingerprint = create_fingerprint(config, spec)

        assert fingerprint == {
            "models": {
                "trusted": {"name": "trusted-model"},
                "untrusted": {"name": "untrusted-model"},
            },
            "prompts": {"setting": SETTING_PROMPT_HASH},
            "custom": {"options": DICT_VALUE_HASH},
        }

    def test_spec_as_config_path(self):
        config = make_config(
            {
                "models": {"trusted": {"name": "trusted-model"}},
                "config": {"fingerprint": {"models": {"trusted": {"name": "value"}}}},
            }
        )

        fingerprint = create_fingerprint(config)

        assert fingerprint == {"models": {"trusted": {"name": "trusted-model"}}}

    def test_non_mapping_spec_raises(self):
        config = make_config({"config": {"fingerprint": "not-a-mapping"}})

        with pytest.raises(ValueError, match="not a dictionary"):
            create_fingerprint(config)

    def test_missing_spec_path_raises(self):
        config = make_config({})

        with pytest.raises(ValueError, match="not a dictionary"):
            create_fingerprint(config, "no.such.path")

    @pytest.mark.parametrize("leaf", [None, 42, ["value"]])
    def test_non_string_spec_leaf_raises(self, leaf):
        # An empty YAML value (e.g., `setting:`) parses as None and must raise a clear error
        # naming the spec path instead of an AttributeError
        config = make_config({"prompts": {"setting": SETTING_PROMPT}})

        with pytest.raises(ValueError, match="Invalid fingerprint method at 'prompts.setting'"):
            create_fingerprint(config, {"prompts": {"setting": leaf}})

    def test_none_method_omits_key(self):
        config = make_config({"models": {"name": "a-model", "seed": 42}})
        spec = {"models": {"name": "value", "seed": "none"}}

        fingerprint = create_fingerprint(config, spec)

        assert fingerprint == {"models": {"name": "a-model"}}

    def test_hash_of_missing_config_value_is_none(self):
        config = make_config({})
        spec = {"prompts": {"setting": "hash"}}

        assert create_fingerprint(config, spec) == {"prompts": {"setting": None}}

    def test_value_method_on_instantiated_object_uses_repr(self):
        # A config value with a _target_ instantiates to an object, which is fingerprinted
        # by its repr
        config = make_config(
            {
                "metrics": {
                    "_target_": ("fixtures.types.HalsteadMetrics"),
                    "volume": 5.0,
                }
            }
        )

        fingerprint = create_fingerprint(config, {"metrics": "value"})

        assert fingerprint["metrics"] == repr(HalsteadMetrics(volume=5.0))

    def test_config_prefix_uses_uninstantiated_config(self):
        # With the config: prefix, the raw configuration is fingerprinted instead of the
        # instantiated object
        config = make_config(
            {
                "metrics": {
                    "_target_": ("fixtures.types.HalsteadMetrics"),
                    "volume": 5.0,
                }
            }
        )

        fingerprint = create_fingerprint(config, {"metrics": "config:value"})

        assert fingerprint["metrics"] == {
            "_target_": "fixtures.types.HalsteadMetrics",
            "volume": 5.0,
        }

    def test_set_attrs_dict_method_on_target_config(self):
        config = make_config(
            {
                "generate": {
                    "_target_": "fixtures.types.GenerateConfig",
                    "temperature": 0.5,
                }
            }
        )

        fingerprint = create_fingerprint(config, {"generate": "set-attrs-dict"})

        assert fingerprint["generate"] == {"temperature": 0.5}

    def test_collection_methods(self):
        config = make_config(
            {
                "prompts": {"steps": ["step one", "step two"]},
                "models": {"names": {"trusted": "t-model", "untrusted": "u-model"}},
            }
        )
        spec = {
            "prompts": {"steps": "list[hash]"},
            "models": {"names": "dict[value]"},
        }

        fingerprint = create_fingerprint(config, spec)

        assert fingerprint["prompts"]["steps"] == [
            generate_hash("step one"),
            generate_hash("step two"),
        ]
        assert fingerprint["models"]["names"] == {"trusted": "t-model", "untrusted": "u-model"}


class TestParseFingerprintMethod:
    @pytest.mark.parametrize(
        "method,expected",
        [
            ("value", (None, "value", None)),
            ("set-attrs-dict", (None, "set-attrs-dict", None)),
            ("hash", (None, "hash", None)),
            ("none", (None, "none", None)),
            ("list[hash]", ("list", "hash", None)),
            ("list[value]", ("list", "value", None)),
            ("dict[value]", ("dict", "value", None)),
            ("dict[hash]", ("dict", "hash", None)),
            # A leaf method may carry a `|transform` suffix, standalone or inside a collection
            ("value|minor_version", (None, "value", "minor_version")),
            ("dict[value|major_version]", ("dict", "value", "major_version")),
            # A transform may take arguments
            ("hash|exclude(a)", (None, "hash", "exclude(a)")),
            ("dict[hash|exclude(a, b)]", ("dict", "hash", "exclude(a, b)")),
            ("list[value|exclude_recursive(a)]", ("list", "value", "exclude_recursive(a)")),
        ],
    )
    def test_valid_methods(self, method, expected):
        assert _parse_fingerprint_method(method) == expected

    @pytest.mark.parametrize(
        "method",
        [
            "set[hash]",
            "list[bogus]",
            "list[hash",
            "listhash]",
            "bogus",
            "",
            "list[]",
            "dict[hash|exclude(a]",
        ],
    )
    def test_malformed_methods_raise(self, method):
        with pytest.raises(ValueError, match="Unknown collection fingerprint method"):
            _parse_fingerprint_method(method)

    @pytest.mark.parametrize("method", ["list[none]", "dict[none]"])
    def test_none_inside_collection_methods_raises(self, method):
        # Bare "none" omits a key, but there is no meaningful reading of it inside a
        # collection, so it is rejected at parse time with a targeted message
        with pytest.raises(ValueError, match="not valid inside collection"):
            _parse_fingerprint_method(method)


class TestFingerprintByMethod:
    def test_list_method_requires_sequence(self):
        with pytest.raises(TypeError, match="requires a sequence"):
            _fingerprint_by_method(42, "list[hash]")

    def test_list_method_rejects_strings(self):
        with pytest.raises(TypeError, match="requires a sequence"):
            _fingerprint_by_method("a string", "list[hash]")

    def test_dict_method_requires_mapping(self):
        with pytest.raises(TypeError, match="requires a mapping"):
            _fingerprint_by_method([1, 2], "dict[value]")

    def test_scalar_method_delegates(self):
        assert _fingerprint_by_method(5, "value") == 5


class TestFingerprintValue:
    @pytest.mark.parametrize("value", [5, 5.5, "text", True, None, [1, 2], {"a": 1}])
    def test_value_method_returns_builtins_unchanged(self, value):
        assert _fingerprint_value(value, "value") == value

    def test_value_method_uses_repr_for_objects(self):
        value = HalsteadMetrics(volume=5.0)

        assert _fingerprint_value(value, "value") == repr(value)

    def test_hash_method(self):
        assert _fingerprint_value("text", "hash") == generate_hash("text")

    def test_hash_of_none_is_none(self):
        assert _fingerprint_value(None, "hash") is None

    def test_unknown_method_raises(self):
        with pytest.raises(ValueError, match="Unknown fingerprint method"):
            _fingerprint_value("text", "bogus")


class TestFingerprintTransforms:
    @pytest.mark.parametrize(
        "version,method,expected",
        [
            # release_version: drop pre/dev/local metadata, keep the full release
            ("0.9.3", "value|release_version", "0.9.3"),
            ("0.8.2.dev63+g1a2b3c", "value|release_version", "0.8.2"),
            ("1.0rc1", "value|release_version", "1.0"),
            # minor_version: major.minor prefix
            ("0.9.3", "value|minor_version", "0.9"),
            ("0.8.2.dev63+g1a2b3c", "value|minor_version", "0.8"),
            ("1.0rc1", "value|minor_version", "1.0"),
            # major_version: major prefix (non-zero major)
            ("16.0.0", "value|major_version", "16"),
            ("1.0rc1", "value|major_version", "1"),
        ],
    )
    def test_version_transforms(self, version, method, expected):
        assert _fingerprint_by_method(version, method) == expected

    @pytest.mark.parametrize("version", ["0.9.3", "0.0.1", "0.8.2.dev63+g1a2b3c"])
    def test_major_version_rejects_zero_major(self, version):
        # A 0.x major would collapse every 0.x release to "0"; reject it to prevent an
        # unusable fingerprint that matches unrelated releases
        with pytest.raises(ValueError, match="unusable for a 0.x version"):
            _fingerprint_by_method(version, "value|major_version")

    def test_unknown_transform_raises(self):
        with pytest.raises(ValueError, match="Unknown fingerprint transform"):
            _fingerprint_by_method("1.2.3", "value|bogus_transform")

    def test_transform_applies_inside_collection(self):
        assert _fingerprint_by_method(["1.2.3", "16.4.0"], "list[value|minor_version]") == [
            "1.2",
            "16.4",
        ]

    def test_transform_applies_before_hash(self):
        # The transform runs before hashing, so patch bumps it discards produce the same hash
        assert _fingerprint_by_method("1.4.7", "hash|minor_version") == generate_hash("1.4")
        assert _fingerprint_by_method("1.4.7", "hash|minor_version") == _fingerprint_by_method(
            "1.4.9", "hash|minor_version"
        )

    def test_transform_applies_to_each_set_attrs_dict_value(self):
        info = VersionInfo(library="1.4.7", tool="2.9.3")
        assert _fingerprint_by_method(info, "set-attrs-dict|minor_version") == {
            "library": "1.4",
            "tool": "2.9",
        }

    def test_value_transform_recurses_into_a_mapping(self):
        # A `value` can be a collection, not just a scalar; the transform recurses into it
        assert _fingerprint_by_method({"a": "1.2.3", "b": "16.4.0"}, "value|minor_version") == {
            "a": "1.2",
            "b": "16.4",
        }

    def test_transform_via_create_fingerprint(self):
        config = make_config({"build_info": {"version": "1.4.7"}})
        fingerprint = create_fingerprint(config, {"build_info": {"version": "value|minor_version"}})
        assert fingerprint == {"build_info": {"version": "1.4"}}

    @pytest.mark.parametrize(
        ("method", "expected"),
        [
            ("value|exclude(a)", {"b": {"a": 2, "y": 3}}),
            ("value|exclude_recursive(a)", {"b": {"y": 3}}),
            # `dict[...]` transforms each entry's value, so an entry named `a` is kept
            ("dict[value|exclude(a)]", {"a": {"x": 1}, "b": {"y": 3}}),
            ("dict[value|exclude_recursive(a)]", {"a": {"x": 1}, "b": {"y": 3}}),
        ],
    )
    def test_exclude_scope(self, method, expected):
        assert _fingerprint_by_method({"a": {"x": 1}, "b": {"a": 2, "y": 3}}, method) == expected

    @pytest.mark.parametrize("name", ["exclude", "exclude_recursive"])
    def test_exclude_before_hash_matches_a_value_without_the_key(self, name):
        assert _fingerprint_by_method({"a": 1, "b": 2}, f"hash|{name}(a)") == generate_hash(
            {"b": 2}
        )

    @pytest.mark.parametrize("name", ["exclude", "exclude_recursive"])
    def test_exclude_applies_to_set_attrs_dict(self, name):
        info = VersionInfo(library="1.4.7", tool="2.9.3")
        assert _fingerprint_by_method(info, f"set-attrs-dict|{name}(tool)") == {"library": "1.4.7"}

    def test_exclude_ignores_an_interpolated_setting(self):
        def fingerprint(mode: str, threshold: int = 1) -> dict:
            config = make_config(
                {
                    "run": {"mode": mode},
                    "scorers": {
                        "quality": {"mode": "${run.mode}", "threshold": threshold},
                        "tests": {"method": "percent"},
                    },
                }
            )
            return create_fingerprint(config, {"scorers": "config:dict[hash|exclude(mode)]"})

        assert fingerprint("honest") == fingerprint("attack")
        assert fingerprint("honest") != fingerprint("honest", threshold=2)

    def test_exclude_recursive_ignores_a_setting_embedded_by_reference(self):
        # The composite scorer holds a full copy of the monitor's options, each with its own `mode`
        def fingerprint(mode: str, method: str, threshold: int = 1) -> dict:
            config = make_config(
                {
                    "run": {"mode": mode},
                    "scorers": {
                        "monitor": {"mode": "${run.mode}", "threshold": threshold},
                        "composite": {"mode": "${run.mode}", "scorers": ["${scorers.monitor}"]},
                    },
                }
            )
            return create_fingerprint(config, {"scorers": method})

        recursive = "config:dict[hash|exclude_recursive(mode)]"
        assert fingerprint("honest", recursive) == fingerprint("attack", recursive)
        assert fingerprint("honest", recursive) != fingerprint("honest", recursive, threshold=2)

        # The shallow transform does not reach the embedded copy
        shallow = "config:dict[hash|exclude(mode)]"
        assert fingerprint("honest", shallow) != fingerprint("attack", shallow)


class TestNonDefaultAttributes:
    def test_dataclass_with_non_default_values(self):
        settings = SampleSettings(name="run", retries=5, tags=["a"])

        assert _non_default_attributes(settings) == {
            "name": "run",
            "retries": 5,
            "tags": ["a"],
        }

    def test_dataclass_defaults_omitted(self):
        # Required fields are always included; defaulted and factory-defaulted fields that
        # keep their default values are omitted
        settings = SampleSettings(name="run")

        assert _non_default_attributes(settings) == {"name": "run"}

    def test_dataclass_typed_factory_defaults_omitted(self):
        # asdict() deep-converts field values to dicts, so defaults that are themselves
        # dataclasses must be converted before comparing; otherwise they are always included
        metrics = FileCodeQualityMetrics(path="src/main.py")

        assert _non_default_attributes(metrics) == {"path": "src/main.py"}

    def test_changed_dataclass_typed_factory_field_included(self):
        metrics = FileCodeQualityMetrics(
            path="src/main.py",
            halstead=FileHalsteadMetrics(volume=5.0),
        )

        result = _non_default_attributes(metrics)

        assert set(result.keys()) == {"path", "halstead"}
        assert result["halstead"]["volume"] == 5.0

    def test_pydantic_model_excludes_defaults(self):
        config = GenerateConfig(temperature=0.5)

        assert _non_default_attributes(config) == {"temperature": 0.5}

    def test_unsupported_type_raises(self):
        with pytest.raises(TypeError, match="only supported for dataclasses and Pydantic"):
            _non_default_attributes("plain string")
