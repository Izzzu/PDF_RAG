---
apply: always
---

# Python Code Style Guidelines

## Package Management

- Use **uv** exclusively for all package management. Never use pip, poetry, or conda directly.
- Add dependencies with `uv add <package>`, dev dependencies with `uv add --dev <package>`.
- Always commit `uv.lock` to version control.
- Use `uv run` to execute scripts and tools within the project environment.
- Define project metadata and dependencies in `pyproject.toml`.

```toml
[project]
name = "my-project"
requires-python = ">=3.12"

[tool.pyright]
pythonVersion = "3.12"
typeCheckingMode = "strict"
reportMissingImports = true
reportMissingTypeStubs = false
```

---

## Type System

### General rules

- **Strict types everywhere.** Every function parameter, return value, and variable must be explicitly typed.
- Run **Pyright** in strict mode. All Pyright errors must be resolved before code is considered complete. No `# type: ignore` comments unless absolutely unavoidable, and they must include an explanation.
- Use `from __future__ import annotations` at the top of every file to enable PEP 563 deferred evaluation.
- Prefer `X | Y` union syntax over `Union[X, Y]`. Prefer `X | None` over `Optional[X]`.
- Use `typing.TypeAlias` to name complex types rather than repeating them.

```python
from __future__ import annotations

from typing import TypeAlias

UserId: TypeAlias = int
UserMap: TypeAlias = dict[UserId, str]
```

### Collections and generics

- Always parameterise generic types: `list[int]`, `dict[str, int]`, `tuple[str, ...]`, not bare `list`, `dict`, `tuple`.
- Use `Sequence` for read-only ordered collections, `Mapping` for read-only dicts.
- Use `Iterable` in function signatures when you only need iteration, not random access.

```python
from collections.abc import Iterable, Sequence

def process(items: Sequence[int]) -> list[str]:
    return [str(i) for i in items]
```

### Narrowing and literals

- Use `typing.Literal` for constrained string/int values instead of bare `str` or `int`.
- Use `typing.TypeGuard` for custom narrowing functions.
- Use `typing.Never` / `typing.assert_never` in exhaustive match branches.

```python
from typing import Literal, assert_never

Direction: TypeAlias = Literal["north", "south", "east", "west"]

def describe(direction: Direction) -> str:
    match direction:
        case "north": return "Heading north"
        case "south": return "Heading south"
        case "east":  return "Heading east"
        case "west":  return "Heading west"
        case _ as unreachable:
            assert_never(unreachable)
```

### Data structures

- Prefer `dataclasses.dataclass(frozen=True)` for simple value objects.
- Use `typing.TypedDict` for typed dictionary shapes (e.g. API payloads).
- Use `typing.NamedTuple` for immutable record types when positional access is useful.
- Prefer `@dataclass(frozen=True)` over mutable dataclasses wherever possible — immutability prevents accidental mutation bugs.

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class Point:
    x: float
    y: float
```

---

## Functional Programming

Prefer functional style wherever it improves clarity. Avoid mutation and side effects inside pure logic.

### Prefer expressions over statements

- Prefer list/dict/set comprehensions over `for` loops that build collections.
- Prefer ternary expressions `x if condition else y` over `if/else` blocks for simple assignments.
- Prefer `map()`, `filter()` when the transform is already a named function. Prefer comprehensions when a lambda would be needed.

```python
# Preferred
evens = [x for x in numbers if x % 2 == 0]
doubled = list(map(double, numbers))

# Avoid
evens = []
for x in numbers:
    if x % 2 == 0:
        evens.append(x)
```

### Use `functools` and `itertools`

- Use `functools.reduce` for fold/accumulate patterns.
- Use `itertools.chain`, `itertools.islice`, `itertools.groupby`, `itertools.starmap` to compose lazy pipelines.
- Use `functools.partial` to create specialised versions of functions instead of writing wrappers.
- Use `functools.cache` / `functools.lru_cache` for pure functions with repeated calls on the same inputs.

```python
from functools import reduce, partial
from itertools import chain

total = reduce(lambda acc, x: acc + x, numbers, 0)
add_tax = partial(round, ndigits=2)
flat = list(chain.from_iterable(nested))
```

### Pure functions

- Functions should not mutate their arguments. Return new values instead.
- Avoid global state. Pass dependencies explicitly as parameters.
- Keep functions small and single-purpose. If a function does more than one thing, split it.

### Pipelines

- Compose transformations as a sequence of small, named functions rather than one large block.

```python
from collections.abc import Callable

def pipe[T](*fns: Callable[[T], T]) -> Callable[[T], T]:
    return reduce(lambda f, g: lambda x: g(f(x)), fns)

process = pipe(normalise, deduplicate, sort_by_score)
results = process(raw_data)
```

---

## Python Best Practices

### Code structure

- One module = one clear responsibility. Split large modules early.
- Keep functions under 30 lines. If longer, extract helpers.
- Avoid deeply nested code. Use early returns and guard clauses to flatten logic.
- Use `match` statements (Python 3.10+) for exhaustive branching on structured data.

### Naming

- Functions and variables: `snake_case`. Classes: `PascalCase`. Constants: `UPPER_SNAKE_CASE`.
- Name functions after what they return, not how they work: `active_users()` not `filter_users_by_active_flag()`.
- Boolean variables and functions: prefix with `is_`, `has_`, `can_`, `should_`.
- Avoid abbreviations unless universally understood (`url`, `id`, `cfg` — not `usr`, `tmp_lst`).

### Error handling

- Use specific exception types. Never catch bare `Exception` unless re-raising.
- Prefer returning `X | None` or a typed result over raising exceptions for expected failure cases.
- Define custom exception classes for domain errors, inheriting from a project base exception.
- Never swallow exceptions silently. Always log or re-raise.

```python
class AppError(Exception): ...
class NotFoundError(AppError): ...

def find_user(user_id: int) -> User | None:
    ...
```

### Imports

- Group imports: stdlib → third-party → local, separated by blank lines.
- Never use wildcard imports (`from module import *`).
- Use absolute imports. Relative imports only within packages for closely related modules.

### Readability

- Write code to be read, not just executed. Prefer clarity over cleverness.
- Use descriptive variable names in comprehensions: `[user.name for user in active_users]` not `[u.n for u in us]`.
- Avoid magic numbers. Name constants at module level.
- Add docstrings to all public functions and classes. Use the Google docstring style.

```python
def calculate_discount(price: float, rate: float) -> float:
    """Calculate the discounted price.

    Args:
        price: Original price in base currency.
        rate: Discount rate as a decimal (e.g. 0.2 for 20%).

    Returns:
        Final price after applying the discount.
    """
    return price * (1 - rate)
```

### Modern Python idioms

- Use `pathlib.Path` instead of `os.path` for all file system operations.
- Use `contextlib.suppress` to cleanly ignore specific exceptions.
- Use structural pattern matching (`match`) over long `if/elif` chains.
- Use `slots=True` in dataclasses for memory efficiency on frequently instantiated types.

---

## Testing

### Framework and tooling

- Use **pytest** as the test framework. Run via `uv run pytest`.
- Use **pytest-mock** for mocking (`mocker` fixture).
- Use **pytest-cov** for coverage reporting.
- Aim for high coverage on business logic; do not chase 100% on glue code.

### Parametrized tests

Parametrize whenever a function's behaviour should be verified across multiple inputs/scenarios. This is the default, not the exception.

```python
import pytest

@pytest.mark.parametrize("price, rate, expected", [
    (100.0, 0.1, 90.0),
    (200.0, 0.25, 150.0),
    (0.0, 0.5, 0.0),
    (100.0, 0.0, 100.0),
])
def test_calculate_discount(price: float, rate: float, expected: float) -> None:
    assert calculate_discount(price, rate) == expected
```

- Give parametrize IDs meaningful names with `pytest.param(..., id="zero-price")` when the values alone are not self-explanatory.
- Test edge cases (empty inputs, zero values, boundary values) as separate parametrize entries — not separate test functions.

### Mocks

- Mock at the boundary (I/O, network, external services, time). Do not mock internal pure functions.
- Prefer `mocker.patch.object` over `mocker.patch` (string-based) when possible — it is refactor-safe.
- Assert both that the mock was called and that the result is correct.
- Use `autospec=True` to ensure mocks match the real signature.

```python
def test_send_notification(mocker: MockerFixture) -> None:
    mock_send = mocker.patch.object(EmailClient, "send", autospec=True)

    notify_user(user_id=1, message="Hello")

    mock_send.assert_called_once_with(to="user@example.com", body="Hello")
```

### Test structure and readability

- One test = one behaviour. Do not assert multiple unrelated things in one test.
- Follow **Arrange / Act / Assert** structure. Separate sections with blank lines.
- Name tests as sentences: `test_returns_none_when_user_not_found`, not `test_user_2`.
- Use `pytest.fixture` for shared setup. Keep fixtures small and composable.
- Avoid test logic that itself needs testing. Tests must be obviously correct.

```python
@pytest.fixture
def active_user() -> User:
    return User(id=1, name="Iza", active=True)

def test_returns_display_name_for_active_user(active_user: User) -> None:
    # Act
    result = get_display_name(active_user)

    # Assert
    assert result == "Iza"

def test_returns_none_for_inactive_user() -> None:
    user = User(id=2, name="Bob", active=False)

    result = get_display_name(user)

    assert result is None
```

### What to test

- Test behaviour, not implementation. Tests should not break when you refactor internals.
- Test all branches of conditional logic through parametrize.
- Always test the unhappy path: missing data, invalid inputs, exception cases.
- Do not test framework code or trivial getters/setters.