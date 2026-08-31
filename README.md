# strataconf

A layered configuration library for Python. `strataconf` merges configuration from three layers:
defaults, configs and overrides. Each layer can have multiple sources with all sources and layers
being maintained independently.

Features include:

- Includes via `includes:` from files or published packages
- Interpolation via `${...}` using configuration paths or resolvers
- Object instantiation via `_target_` with typed coercion
- Configuration of `argparse` from YAML files to enable command-line overrides
- Extracting field defaults from dataclass/Pydantic classes
- Tracking actively-used configuration values
- Creating a unique fingerprint of a subset of configuration values

It is built on [OmegaConf](https://omegaconf.readthedocs.io/), with some changes to streamline usage
(e.g., resolvers are not namespaced). Refer to the OmegaConf docs for the underlying
[expression grammar](https://omegaconf.readthedocs.io/en/2.3_branch/grammar.html).

## Contents

- [Install](#install)
- [Quick Start](#quick-start)
- [Basic Structure](#basic-structure)
- [Includes](#includes)
- [Expressions](#expressions)
- [Defaults & Overrides](#defaults--overrides)
- [Object Instantiation](#object-instantiation)
- [CLI Argument Parsing](#cli-argument-parsing)
- [Class Field Defaults](#class-field-defaults)
- [Active-Configuration Tracking](#active-configuration-tracking)
- [Fingerprinting](#fingerprinting)
- [Programmatic Usage](#programmatic-usage)
- [Development](#development)
- [License](#license)

## Install

```bash
pip install strataconf
```

## Quick Start

```python
from strataconf import Config

config = Config()
config.load_defaults("configs/defaults.yaml")     # base layer
config.load_config("configs/config.yaml")         # main layer, on top of defaults
config.add_overrides({"server": {"port": 9000}})  # highest-precedence layer

port = config.get("server.port")                  # merged + interpolated value
```

## Basic Structure

Configuration files are standard YAML files:

```yaml
# config.yaml
server:
  host: localhost
  port: 8080

database:
  url: postgres://localhost/app
```

Code accesses configuration settings using dot-separated configuration paths. For instance, to get
the server port from the above configuration, use `config.get("server.port")`. To check whether a
value exists before retrieving it, use `config.has("database.url")`, and to fall back to a default
when a path is not set, pass it as the second argument, e.g., `config.get("server.timeout", 30)`.

## Includes

Configurations can be split into multiple files using includes. To include a file, add an `includes`
key with a list of files to include. For instance:

```yaml
# scenario.yaml
includes:
  - ../config.yaml
  - custom/extra

database:
  pool_size: 20
```

Include paths are resolved relative to the file containing them and the `.yaml` extension is
optional.

### Package Paths

When distributing configuration files inside an installed Python package, it can be convenient to
refer to the files shipped in the distribution. This can be done using package paths.

A package path can be absolute or relative:

- Absolute path: `package://package_name/path/to/file.yaml`
- Relative path: `package:file.yaml`

Absolute paths are resolved by looking for the path to the file in the named package. Relative paths
look for the file relative to the package configured as the default config package. Package names
must be the one used to import the package in Python, and not the PyPI package name (e.g.,
`my_package`, not `my-package`). As with regular paths, the `.yaml` extension can be omitted.

The default config package is set when constructing the config:

```python
config = Config(default_config_package="my_package/configs")
```

With that in place, the following includes are equivalent:

```yaml
includes:
  - package:config
  - package://my_package/configs/config.yaml
```

A relative `package:` include raises a `ValueError` if no `default_config_package` is set; a
package-absolute `package://...` include always resolves.

## Expressions

Expressions can be used to reference other configuration parameters or to call resolvers to get the
values of environment variables, imported symbols, command execution results and more.

To return the value of other configuration parameters, use the dotted path to the parameter within
the `${` and `}` delimiters.

For example, in the configuration below, calling `config.get("url")` will automatically resolve the
expression and return `http://localhost:8080`:

```yaml
server:
  host: localhost
  port: 8080

url: "http://${server.host}:${server.port}"
```

Resolved values do not have to be simple scalars and all nested and recursive expressions are
resolved. For instance, the expression `${server}` resolves to the mapping
`{"host": "localhost", "port": 8080}`, while `${url}` recursively resolves `${server.host}` and
`${server.port}` to return `http://localhost:8080`.

When a configuration uses a special key like `_target_` to instantiate an object, the expression will
resolve to the return value of the function call or constructor (see
[Object Instantiation](#object-instantiation)).

_Note: At present, return values are not cached, so when instantiating objects via classes or
functions, multiple calls to `config.get` or resolving multiple expressions within a file may return
different instances. This behavior should not, however, be relied upon, as caching may be introduced
as the default behavior in the future._

### Resolvers

Resolvers can be used for extended access to configuration values or to access values outside of the
configuration.

Expressions with resolvers take the form `${resolver:parameter,default_value}`.

For instance, `${env:PORT,8080}` calls the `env` resolver to retrieve the value of the `PORT`
environment variable. If the return value is empty, then the value of `8080` is used instead.

Parameters to resolvers can also be expressions. For instance, `${decode:${env:LIMIT},10}` would look
up the environment variable `LIMIT` and, if it looks like an integer, convert it to an integer. If
`LIMIT` was not set in the environment, then the value `10` would be decoded into an integer instead.

A list of supported resolvers is below.

#### decode

Resolves the parameter as an expression and coerces it to the datatype it appears to be.

For instance, `${decode:10}` returns the integer 10, as does `${decode:${server.port}}` if
`server.port` contains the string `"10"`.

Recognized data types include `bool`, `int`, `float`, `bytes`, `dict` and `list`, e.g., `"true"`,
`"1"`, `"1e-3"`, `b"123"`, `"{a: b}"` and `"[a, b, c]"`, with `null` being decoded as `None`.

_Note: The YAML parser already coerces values that follow certain patterns, so `decode` is mainly
useful for decoding values from other resolvers, or those explicitly stored as strings within a
configuration file._

#### env

Returns the value of an environment variable, or a default value if the variable is not set.

For instance, `${env:PORT}` returns the value of the `PORT` environment variable and `${env:PORT,8080}`
does the same, but returns the value `8080` if `PORT` is not set in the environment.

#### exec

Executes a shell command and returns the output, or `None` if the command fails.

For instance, a configuration might use this to record the current git revision in its build info:

```yaml
build_info:
  git_revision: ${exec:git rev-parse HEAD}
```

_Note: Because it runs arbitrary shell commands, `exec` is not registered by default. A project that
needs it must opt in. See [Registering Resolvers](#registering-resolvers)._

#### import

Imports a symbol from a Python package.

For instance, a configuration might use this to record the current package version in its build info:

```yaml
build_info:
  version: ${import:my_package.__version__}
```

This can also be used to import objects such as shared singletons, for functions or constructors that
need a reference to them.

#### keys

Returns a list of the keys for the mapping at the specified configuration path.

For instance, `${keys:plugins.options}` returns a list of the keys at the configuration path
`plugins.options`.

#### select

Selects a value from the configuration with the ability to provide a default value if the value is not
set.

For instance, `${select:server.port,8080}` resolves to the value at `server.port` in the
configuration, or `8080` if that value is not set.

It can also be used to resolve configuration paths which contain colons that make them appear to be
custom resolvers. For instance, it is possible to use a colon as part of a mapping key within YAML:

```yaml
options:
  "currency:usd": "$"
```

However, the expression `${options.currency:usd}` will be parsed as passing the `usd` parameter to the
`options.currency` resolver. To retrieve this value, `${select:"options.currency:usd"}` can be used
instead.

#### Registering Resolvers

The `decode`, `env`, `import`, `keys` and `select` resolvers are registered automatically. A project
can register its own resolvers, or opt into ones that are not enabled by default, with
`register_resolver`:

```python
from strataconf import exec_resolver, register_resolver

register_resolver("exec", exec_resolver)             # opt into the built-in exec resolver
register_resolver("slugify", my_slugify_function)    # register a custom resolver
```

A resolver can be removed again with `unregister_resolver("exec")`. Resolvers are registered globally
with OmegaConf, so registering one makes it available to every configuration in the process.

## Defaults & Overrides

The configuration system uses three layers that merge in order of precedence:

1. **Defaults**: values that apply across most usages of an application
2. **Configs**: values that change or extend the defaults to define a runtime scenario
3. **Overrides**: values that define exceptions for a specific run, e.g., via command-line arguments

Higher layers override lower layers, allowing flexible configuration composition.

Each layer can load values from one of these sources:

- **Files**: Values loaded from YAML files via `load_<defaults|config|override>` methods.
- **Mappings**: Values added from a `dict` or `DictConfig` via `add_<defaults|config|override>`
  methods.
- **Class Field Defaults**: Values parsed from the field defaults of dataclasses or Pydantic models
  into a `DictConfig`, then added as a Mapping. See
  [Class Field Defaults](#class-field-defaults) for details.
- **CLI Arguments**: Values parsed from command-line arguments and options into a `DictConfig`, then
  added as a Mapping. See [CLI Argument Parsing](#cli-argument-parsing) for details.

While they can be used at any layer, the class field defaults work best when added to the defaults
layer, while the CLI arguments work best when added to the overrides layer.

## Object Instantiation

The configuration system supports constructing objects and calling factory functions to generate the
values returned by specific configuration paths. This can be used to retrieve fully-configured
instances of classes and functions from the configuration that are immediately ready to be used.

_Note: At present, return values are not cached, so multiple calls to `config.get` or resolving
multiple expressions within a file may return different instances. This behavior should not, however,
be relied upon, as caching may be introduced as the default behavior in the future._

### Object Construction

The configuration can construct [attrs](https://www.attrs.org/) classes,
[dataclasses](https://docs.python.org/3/library/dataclasses.html) and
[Pydantic models](https://docs.pydantic.dev/latest/concepts/models/).

To construct an object, add the `_target_` key to a mapping whose value is the fully-qualified class
name. The remaining keys in that mapping will be set as attributes on the constructed object with
values coerced to match the type of each attribute. Attributes too complex to be coerced can use a
nested mapping with its own `_target_` key. All nested values will be resolved before constructing the
parent value.

For instance, `database` returns an instantiated `DatabaseConfig` object via this configuration:

```yaml
database:
  _target_: my_package.db.DatabaseConfig
  url: ${env:DATABASE_URL}
  pool_size: 20
```

```python
db = config.get("database")   # a DatabaseConfig instance
```

In this case, all of the keys except `_target_` are set on the instantiated `DatabaseConfig` object.
Only attributes you want configurable need to be specified; all others will use their default values.

### Factory Functions

The configuration can also call factory functions to resolve the value for a configuration path.

To resolve a value via a factory function, add the `_target_` key to a mapping whose value is the
fully-qualified import name of the function. The remaining keys in that mapping will be passed as
keyword parameters to the function with values coerced to match the type of each parameter. Parameters
too complex to be coerced can use a nested mapping with its own `_target_` key. All nested values will
be resolved before the factory function is called.

For instance, the `cache` path is defined to return a configured cache when `config.get("cache")` is
called:

```yaml
cache:
  _target_: my_package.cache.build_cache
  backend: ${services.backend}
  database:
    url: ${env:DATABASE_URL}
    pool_size: 20
  ttl: 3600
```

In this case, `build_cache` is called with three named parameters:

- `backend`, whose value is resolved from `services.backend` elsewhere in the config.
- `database`, whose mapping will be coerced into a `DatabaseConfig` instance with its `url` set to
  the environment variable `DATABASE_URL` and its `pool_size` set to 20.
- `ttl`, whose value will be set to the integer 3600.

If `build_cache` takes a parameter whose type is `Config`, it will also be passed, even though it
doesn't appear in the YAML above; see [Config Injection](#config-injection) below. The value
returned will be whatever the function produces.

### Config Injection

Factory functions and classes frequently need access to the configuration itself, e.g., for a
factory that reads other settings from the config. Because referring to the configuration within the
configuration itself can cause issues when fingerprinting or exporting the configuration, any
`_target_` parameter annotated with the `Config` type is automatically injected with the active
configuration, so it does not need to be (and generally should not be) set in the YAML.

For instance, if the `build_cache` factory declares a `config: Config` parameter:

```python
from strataconf import Config

def build_cache(config: Config, backend: str, database: DatabaseConfig, ttl: int):
    ...
```

Nothing sets `config` in the YAML below; the config system supplies it when the factory is
instantiated:

```yaml
cache:
  _target_: my_package.cache.build_cache
  backend: redis
  database: ${database}
  ttl: 3600
```

An explicitly-provided value always takes precedence over injection, so you can still pass a specific
`Config` in the rare case you need to. Because injected parameters are not written in the YAML, they
are also excluded from the [configuration fingerprint](#fingerprinting), which avoids circular
reference issues when generating hashes of configuration values.

## CLI Argument Parsing

The configuration system supports parsing command-line interface (CLI) arguments into commands,
arguments and options using the format:

> `my-app [<command>] [<arguments>] [--<option-1-name> <option-1-value>] [--<option-2-name>]`

Where:

- **command:** is the first argument, which may be omitted if a default command is defined.
- **arguments:** are one or more positional arguments following the command.
- **options:** are one or more flags before or after the arguments, which can pass in a value or be
  a standalone boolean flag.

Command-line arguments are defined as an `argsparse` spec in a YAML file (e.g., `args.yaml`).
`ConfigArgsParser` reads this spec, resolves `help` and default expressions against the `Config` it
is given and returns a `DictConfig`.

The values of the `DictConfig` are set based on the `config`
key for each argument or option, with the command stored under the path `<key>.command` (where `key`
is passed into `ConfigArgsParser` and defaults to `None`). This `DictConfig` can then be added to
the override layer of the configuration using `add_overrides`.

Arguments and options automatically:

- Resolve expressions using the provided configuration
- Save override configuration values to the path specified by the `config` key
- Provide help text and validation
- Support type conversion
- Support short option names (e.g., `-y` for `--auto-confirm`)

If the command contains an argument or option that is invalid, or does not contain a required
argument or option, a short usage line is printed with an error message.

If `-h` or `--help` is passed, the complete help for the current command will be displayed, with the
`epilog` from the arguments configuration for that command appended at the end. The epilog can be
used to include examples or other text which further clarifies the command.

### Argument Spec

The top-level spec declares a `default_command`, `global_options` (flags accepted before
or after any command), and `commands`, with the latter usually split into per-command files via
`includes`:

```yaml
# args.yaml
includes:
  - commands/run.yaml

cli:
  default_command: run
  global_options:
    verbose:
      short_name: v
      type: bool
      action: store_true
      help: "Enable verbose logging"
      config: logging.verbose
```

Each command declares positional `arguments` and named `options`. This `run` command exercises the
full grammar:

```yaml
# commands/run.yaml
cli:
  commands:
    run:
      description: Run the application server.
      epilog: |
        Examples:
          myapp run ./app.yaml
          myapp run ./app.yaml --host 0.0.0.0 --port 8080 --workers 4 --reload

      arguments:                 # positional, in declaration order (always required when defined)
        config_file:
          type: str
          help: "Path to the app config file"
          config: run.config_file

      options:                   # named flags
        host:
          type: str
          default: localhost
          help: "Interface to bind (default: ${server.host})"
          config: server.host

        port:
          short_name: p          # also accepts -p
          type: int
          default: 8080
          help: "Port to listen on"
          config: server.port

        workers:
          type: int
          required: true         # options are optional unless required
          help: "Number of worker processes"
          config: server.workers

        log-level:
          type: str
          choices: [debug, info, warning, error]
          default: info
          help: "Logging verbosity"
          config: logging.level

        reload:
          type: bool
          action: store_true     # boolean flag; consumes no value
          help: "Restart workers when files change"
          config: server.reload
```

The argument parser reads the YAML spec file and uses it to parse the command and its arguments and
options. The parsed values are then saved to the configuration at the path specified by the `config`
key for each argument or option.

For example, given this code:

```python
from .global_config import config

args_config = ConfigArgsParser.parse(config=config, spec="args.yaml", key="cli")
config.add_overrides(args_config)
```

Running `myapp run ./app.yaml -p 9000 --reload` would:

- Store the resolved comment name at `cli.command` (the `key` you passed to `parse`).
- Store the positional `./app.yaml` argument at `run.config_file`.
- Store the option flags `-p 9000` and `--reload` at `server.port` and `server.reload`,
  respectively.
- Store the default values defined for the option flags `host` and `log-level` (i.e., `localhost`
  and `info`) into `server.host` and `logging.level`, respectively.

These values would then all be added into the overrides layer, overriding all other values of the
configuration.

### Argument Grammar

Each entry under `arguments` (positional) or `options` / `global_options` (named flags) accepts:

- **`config`:** dot-path where the parsed value is written (omit it and the value is parsed but not
  stored).
- **`type`:** `str` (default), `int`, `float`, `bool`, or a fully-qualified type path (resolved via
  the `import` machinery).
- **`help`:** help text; may contain `${...}` expressions resolved against the provided config.
- **`default`:** value used when the flag is absent.
- **`choices`:** list of allowed values.
- **`action`:** an argparse action such as `store_true` / `store_false` (boolean flags consume no
  value).
- **`required`:** whether the option is required (options only; positionals are always required).
- **`short_name`:** a single-character alias, e.g., `p` → `-p` (options only).

Each command entry (a value under `commands`) accepts:

- **`description`:** the command's full help text, shown in `<command> --help`.
- **`help`:** a one-line summary shown in the parent command listing (falls back to `description`).
- **`epilog`:** text appended after the help, e.g., usage examples.
- **`arguments`:** positional arguments (a mapping of name to the argument grammar above).
- **`options`:** named flags (a mapping of name to the argument grammar above).
- **`commands`:** nested subcommands, one level deep; each value is itself a command entry.
- **`default_command`:** the subcommand injected when the user omits it (only meaningful alongside
  `commands`).

The resolved command is written to `{key}.command` (subcommands as `command:subcommand`).

When not using commands, set the `default_command` to `default` and define your arguments and
options under `cli.commands.default`.

## Class Field Defaults

The configuration system supports parsing the field defaults from
[dataclasses](https://docs.python.org/3/library/dataclasses.html) and
[Pydantic models](https://pydantic.dev/docs/validation/latest/concepts/models/).

Extract the field defaults of a dataclass or Pydantic model into a `DictConfig` with
`ConfigFieldParser`. The result is a plain config that can be added as a defaults layer:

```python
field_defaults = ConfigFieldParser.parse(MySettings, key="setting")
config.add_defaults(field_defaults)
```

This allows programmatic defaults to be merged into the configuration system so they can be
referenced and/or overridden.

## Active-Configuration Tracking

The configuration system can keep track of every key that is accessed via `config.get` and save the
retrieved value to a nested dict that can be accessed by calling `config.get_usage`.

The value saved is the value of the configuration key after all expressions are resolved, but before
object instantiation has occurred. This creates a representation of the configuration state that can
be used to recreate the configuration for a future run.

Usage tracking is off by default. It can be enabled by calling `config.track_usage` (which will also
clear any existing tracked configuration). Because it records exactly which values a run actually
used, it is a convenient way to capture a reproducible snapshot of a configuration—for example, to
store alongside a run's output or in its metadata.

## Fingerprinting

A fingerprint uniquely identifies a specific configuration, so you can detect whether anything
significant changed between runs or to define configuration-specific parameters (e.g., in AI Control
research, suspiciousness threshold values may vary depending on the configuration used to calculate
them).

A fingerprint is built from a specification that mirrors the config's key structure, with leaf
values naming an encoding method for the value at that path. A fingerprint can be defined for the
entire configuration, or only a subset. By convention the spec lives at `config.fingerprint`.

For instance, this spec:

```yaml
config:
  fingerprint:
    model:
      name: value
    prompts:
      system: hash
    build_info:
      version: value|minor_version
```

May result in a fingerprint that looks something like:

```yaml
model:
  name: openai/gpt-4o
prompts:
  system: a6d75ef920b9785a2a94469c030926e7b62cbc6e111801db909bd30a113cb972
build_info:
  version: "1.4"
```

Fingerprints can be generated with `create_fingerprint` by passing in a configuration and a spec,
where the spec can be a `Mapping` or a string pointing to a path in the configuration to load the
`Mapping` from. By default the spec is read from `config.fingerprint`.

### Encoding Methods

The specification mirrors the shape of the merged configuration: nested mappings recurse while leaf
values name an encoding method for the config value at that path.

Regular encoding methods include:

- `hash`: a stable hash of the value.
- `value`: for built-ins (scalars, dicts, lists, etc.), the value is used as-is; otherwise its
  `repr` representation is used.
- `set-attrs-dict`: for dataclasses and Pydantic models, a dict of only the attributes that
  differ from the defaults; otherwise raises a `TypeError`.
- `none`: omit this part of the configuration (useful when overriding a default spec).

Collection encoding methods can be applied to sequences or mappings:

- `list[method]`: Fingerprint each list element with one of the methods listed above.
- `dict[method]`: Fingerprint the value in each mapping entry with one of the methods listed
  above.

Finally, a fingerprint method can be prefixed with `config:` to indicate that the value should be
retrieved from the configuration without instantiating (e.g., use the raw configuration). This can
be helpful for fingerprinting functions or classes that require creating a fingerprint to be
constructed, thus avoiding circular dependencies.

### Transforms

Values can be transformed before being encoded using the form `method|transform` (e.g.,
`value|minor_version`, `dict[value|major_version]`). If a value is a sequence, the transform will be
applied to every element in the sequence; if the value is a mapping, the transform will be applied
to the value of each entry in the mapping.

Values can be transformed using one of the following transforms:

- `release_version`: the release segments only, dropping any pre-release, dev or local metadata
  (`0.8.2.dev63+g1a2b3c` → `0.8.2`).
- `minor_version`: the `major.minor` prefix (`0.9.3` → `0.9` or `3.4.1` → `3.4`).
- `major_version`: the `major` prefix (`16.0.0` → `16`).  This raises a `ValueError` for `0.x`
   versions, since every `0.x` release would collapse to `0` and match unrelated releases.

Version transforms can be used to truncate a version string so that non-breaking releases do not
change the fingerprint.

### Named Fingerprints

Fingerprints for different configurations can be stored under a key like `fingerprints` that maps
unique names to fingerprints.

For instance:

```yaml
# fingerprints.yaml (loaded as part of your config, e.g., via `includes`)
fingerprints:
  gpt-4o_factored-task-prompts:
    model:
      name: openai/gpt-4o
    prompts:
      system: a6d75ef920b9785a2a94469c030926e7b62cbc6e111801db909bd30a113cb972
    build_info:
      version: "1.4"

  sonnet-4-5_factored-task-prompts:
    model:
      name: anthropic/claude-sonnet-4-5
    prompts:
      system: a6d75ef920b9785a2a94469c030926e7b62cbc6e111801db909bd30a113cb972
    build_info:
      version: "1.4"
```

These fingerprints can then be searched to identify the fingerprint that matches the current
configuration using `current_fingerprint`:

```python
from strataconf import current_fingerprint

# e.g., returns "sonnet-4-5_factored-task-prompts", or None if nothing matches
name = current_fingerprint(
  config=config,                    # the current configuration
  fingerprints_key="fingerprints",  # defaults to `fingerprints`
  spec="config.fingerprint"         # defaults to `config.fingerprint`; can be a string or dict
)
```

The name makes it easy to identify the current configuration and reference it from elsewhere. It is
completely arbitrary; though best practice is to identify the parts of the fingerprint that are
expected to change between different configurations and use these in the fingerprint name.

Names allow you to tie configuration-specific values to a fingerprint name and resolve them for the
current configuration. For example, `config.get(f"thresholds.{fingerprint_name}")` would return
threshold values tied to the current configuration or `None` if the critical values defined by the
fingerprint had been overridden such that no match could be found.

The current fingerprint is the first fingerprint defined under the fingerprints key that matches the
fingerprint of the current configuration, where a match occurs when all of the shared keys are the
same.

More specifically, the current fingerprint is resolved via this process:

1. Create a fingerprint for the current configuration using the fingerprint spec.
2. Retrieve an ordered mapping of fingerprints under the fingerprints key.
3. For each entry, compare the shared keys between the entry and the current fingerprint.
4. Return the name of the first entry whose shared keys all match the current fingerprint.

When the logging mode is set to debug, information on why each fingerprint did not match is logged.
This can be helpful for identifying configuration changes that are causing fingerprint mismatches.

## Programmatic Usage

An empty configuration can be constructed using `Config`:

```python
from strataconf import Config

config = Config(default_config_package="my_package/configs")
```

If `default_config_package` is passed in, it will be used to resolve relative package paths. See
[Package Paths](#package-paths) for details.

Settings can be retrieved from the configuration system using `get(path)` by passing in a
dot-separated path to the property, while `has(path)` checks whether a property exists before
retrieving it:

```python
if config.has("server.port"):
    port = config.get("server.port")
```

Settings can be added into the defaults, config or overrides layer using native Python `dict` or
OmegaConf `DictConfig` objects:

```python
values = {
  "server": {
    "port": 9000
  }
}

config.add_defaults(values)
config.add_config(values)
config.add_overrides(values)
```

Alternatively, settings can be loaded directly from YAML files into these layers:

```python
config.load_defaults("configs/defaults.yaml")
config.load_config("configs/config.yaml")
config.load_overrides("configs/overrides.yaml")
```

Two special parsers return `DictConfig` objects, whose return values can then be added to any layer:

```python
# Extract the field defaults of a settings class
setting_config = ConfigFieldParser.parse(MySettings, key="setting")
config.add_defaults(setting_config)

# Parse command-line arguments defined in `args.yaml` in the current working directory
args_config = ConfigArgsParser.parse(config=config, spec="args.yaml", key="cli")
config.add_overrides(args_config)
```

Tracking which configuration properties are actually used can be enabled with `track_usage()` and
retrieved with `get_usage()`.

To help with debugging, the configuration system provides two methods which return the configuration
as a YAML representation:

- `to_yaml()`: the raw configuration formatted as a YAML string.
- `resolved_to_yaml()`: the configuration with all expressions resolved formatted as a YAML string.

Finally, stats on how many properties are stored in each layer can be retrieved via `stats()`, and a
clone of the config can be created using `clone()`.

## Development

```bash
uv sync
just test      # run the test suite
just lint      # ruff + pyright
just docs      # preview the docs (pdoc)
```

## License

MIT — see [LICENSE](LICENSE).
