# Design discussions: Maybe and Result

This document records the design options considered for `pyfun.maybe` and
`pyfun.result`, what was decided, and why. It reflects the discussion of
2026-12-11 to 2026-12-12. All typing claims were checked with Pyright in
strict mode on Python 3.14.

## 1. Names of the Result types

**Decision:** `Result[T, F] = Ok[T] | Fail[F]`, with `FailReason` as the base
class for failure payloads.

The prototype used `Ok`, `Error` and `Err`. All three names had problems:

- `Error` looks like a Python exception class name and confuses readers.
- `Err` is too close to `Error`, and Rust uses `Err` for the failure
  *variant*, so Rust users would misread it as the variant.

Options considered for the failure variant:

| Option | Verdict |
|---|---|
| `Fail` | **Chosen.** Short, pairs with `Ok` the way `Nothing` pairs with `Some`. |
| `Success` / `Failure` | Used by Scala's `Try` and the `returns` library, but wordier. |
| `Bad` | Short, but informal. |
| `Left` / `Right` | Haskell's `Either`; says nothing about meaning. |

Options considered for the payload: `Problem`, `Fault` (suggests hardware
faults), `Issue` (suggests bug trackers), `Reason` (odd as a base class name)
and **`FailReason`**, which was chosen because it names the link to `Fail`:
a `Fail` carries a `FailReason`, and `case Fail(reason):` reads naturally.
The small overlap between "reason" and the `cause` field was accepted.

## 2. Method names

The aim was plain-English names rather than Haskell or monad terms, with the
same name meaning the same idea in `Maybe` and `Result`.

| Purpose | Maybe | Result, success side | Result, failure side |
|---|---|---|---|
| Transform the contents | `map` | `map` | `fail_as` |
| Chain a step that can fail | `then` | `then` | `recover` |
| Run a side effect | `tap` | `tap` | `tap_fail` |
| Get a plain value out | `or_none`, `or_default` | `or_default`, `or_raise` | `or_fail_reason` |

### `bind` became `then`

`bind` only makes sense to readers who know Haskell, and sounds like a
networking API. Alternatives were `and_then` (Rust), `flat_map` (Scala, Java
streams) and `chain`. **`then` was chosen** because "parse the port, *then*
check the range" describes the behavior exactly, and JavaScript's
`Promise.then` works the same way.

`then` already existed with a different meaning: a function that takes *no*
argument. Keeping both under similar names (`then` and `and_then`) would be
confusing, so **the no-argument version was dropped**. A step that does not
need the value ignores it: `.then(lambda _: next_step())`.

### `map` was kept

Renaming `map` was considered, because the difference between `map` and
`then` is not obvious from the names. No pair of names fully explains it:
Java uses `thenApply` / `thenCompose` and Rust uses `map` / `and_then`, and
readers still have to learn which is which. `map` was kept because Python's
built-in `map()` already means "apply a function to the contents". The rule
is: **`map` for functions that return a plain value, `then` for functions
that return a `Maybe` or `Result`**. Passing a `Result`-returning function to
`map` produces a nested `Ok[Result[...]]`, which Pyright reports.

### `map_error` became `fail_as`

`map_error` felt like monad jargon, and the payload is no longer called an
error. Options considered:

- `wrap_failreason`: rejected. Only one use case actually wraps the old
  reason; "wrap" suggests the opposite of `unwrap`; and `failreason` is
  redundant because only `Fail` has a reason.
- `convert_reason`, `transform_reason`, `adapt_reason`, `new_reason`:
  accurate, but they do not say that the method only acts on a `Fail` and
  that the result is still a `Fail`.
- `recast_fail`, `refail`, `if_fail`: considered; `if_fail` sounds like a
  side effect.
- **`fail_as`**: chosen. "If this fails, fail as a `ConfigFailed`" says that
  it only matters on failure and that the result stays a failure.

Use cases for `fail_as`: adding context as a failure moves up the stack,
translating a lower layer's reasons into the caller's, collapsing several
reason types into one, adding information only the caller has, and
converting reasons at a boundary (for example to an HTTP status). A
hand-written `match` does the same thing; `fail_as` is preferred when the
change fits in one expression or sits inside a chain.

### `tap_error` became `tap_fail`

`tap_fail` keeps it in the `tap` family (side effect, same object back) and
matches `fail_as`. `on_fail` was rejected because it sounds like registering
a callback for later, and could be mistaken for recovery.

### `or_else` became `recover`

`or_else` is the failure-side counterpart of `then`: it passes the reason to
a function that returns a new `Result`. But the `or_` prefix is now reserved
for methods that *end* a chain and give back a plain value, and `or_else`
returns a `Result`. **`recover`** states the purpose and is honest that
recovery can fail; Scala's `Try` uses `recoverWith` for the same behavior.

### `unwrap` became `or_default`, `or_fail_reason` and `or_raise`

These follow `Maybe`'s `or_none` / `or_default`:

- `or_default(d)`: the value, or `d`.
- `or_fail_reason()`: the value, or the `FailReason`. The shorter `or_reason`
  was considered; `or_fail_reason` was chosen because it matches the class
  name.
- `or_raise()`: the value, or an exception. This keeps the one useful thing
  `unwrap` did. It pairs with `Maybe.or_none`: each returns what its type
  uses for "no value" (`None`) or "failure" (an exception).

`or_raise` raises the original exception again if the reason came from one,
and otherwise raises `RuntimeError` for now (see open questions).

## 3. `None` in `map`

`Maybe.map` accepts functions that return `U | None` and turns `None` into
`Nothing()`. That works because, in `Maybe`, `None` and `Nothing` mean the
same thing: lots of Python returns `T | None` (`dict.get`, `re.match`,
`os.environ.get`), it prevents `Some(None)`, and no information is lost.

**`Result.map` does not do this.** A `Fail` needs a reason and `None` has
none, so `map` would have to invent a vague one. Worse, `None` is a normal
success value: `save(doc).map(lambda _: log.info("saved"))` would turn a
successful save into a failure. A function that can fail should return a
`Result` and be chained with `then`. Keeping `map` strict also lets
`Ok.map` return `Ok[U]`.

For the same reason, `maybe_func` now turns a `None` result into `Nothing()`,
matching `map` and `maybe_value`. Its signature takes `Callable[P, R | None]`
so the result is typed `Maybe[R]` rather than `Maybe[R | None]`.

## 4. No shared Protocol for Maybe and Result

A Protocol declaring `map`, `then`, `tap` and so on was considered and
rejected:

- Python has no higher-kinded types, so "returns the same container with a
  new value type" (`-> Self[U]`) cannot be written. Returning the Protocol
  itself would lose whether the result is a `Maybe` or a `Result`, and the
  failure type.
- The methods with the same names have different signatures anyway: `then`
  takes `T -> Maybe[U]` or `T -> Result[U, F]`, recovery receives nothing or
  a reason, and `Result.filter` needs a reason factory.

Only methods that do not mention the container (`tap -> Self`, `or_default`,
the value-returning `or_*`) could share a Protocol. That will be added only
when a real generic function needs it. Consistency is kept by naming
convention instead.

## 5. The `>>` operator

### Maybe keeps `>>`

`m >> func` means `m.then(func)`. `it` records attribute accesses and calls
(`m >> it.tracking.eta`), which saves far more than the `.then(...)` it
replaces, because results with nested optional fields are common. Markers
let a chain continue or end without parentheses: `tap()`, `or_none()`,
`or_default()`. `typed(kind)` checks the value's class and makes a chain
typed again after `it`, which Pyright sees as `Any`.

Design points:

- **Name collisions in `it`:** `__getattr__` only runs when normal lookup
  fails, so any name `_Path` defines itself cannot be reached through `it`.
  Its method was renamed from `run` to `_run`; the reserved names are now
  `_run` and `_steps`, which user objects rarely have.
- **`typed` raises `TypeError`** rather than returning `Nothing()`, because a
  wrong class means the path or the data is not what the code expects. It
  uses `isinstance`, so `kind` must be a plain class (`typed(list)`, not
  `typed(list[int])`).

### Result is method-only for now

`>>` on `Result` was prototyped and then removed. Findings:

- `>>` only replaces `.then()`. Every marker exists so that a chain can stay
  in `>>` style once started. A method chain never needs parentheses at all,
  because methods are evaluated left to right; parentheses only appear when
  a method follows a `>>`.
- Markers that take a function (`tap`, `tap_fail`, `recover`, `fail_as`)
  give the function an untyped (`Any`) parameter, because the marker is made
  before Pyright knows which `Result` it will be applied to. With the method
  form, `.recover(lambda r: ...)` gets `r` typed as the reason type.
- Markers for `or_default`, `or_fail_reason` and `or_raise` take no function
  and lose no type information.
- Markers named `map` and `filter` would shadow Python's built-ins.
- `Result` values usually come from functions rather than nested fields, so
  `it` paths have little to walk.

**Decision:** keep `Result` method-only, and add `>>` later only if real use
shows the need. If it is added, the minimal version is a bare function for
`then` plus the three `or_*` markers, and `tap` / `or_default` markers should
be shared with `Maybe` rather than defined twice.

## 6. Typing decisions

### Covariance

`Some`, `Nothing`, `Ok` and `Fail` are covariant, so a `Result[int,
ParseError]` is accepted where a `Result[object, FailReason]` is expected.
Several decisions follow from keeping it that way:

- **Hand-written classes, not dataclasses**, for the generic types. On
  Python 3.13+, a frozen generic dataclass gets a generated
  `__replace__(self, *, field: T)`, which puts `T` in a parameter position
  and makes the class invariant.
- **`or_default[D](self, default: D) -> T | D`**, not `default: T`. A `T` in
  a parameter rules out covariance, and a `T` in the return type rules out
  contravariance, so `or_default(self, default: T) -> T` makes the class
  invariant. With its own type variable `D`, the parameter no longer
  mentions `T`. `D` is chosen fresh at each call, so it has no effect on the
  class's variance.
- **Underscore attributes:** Pyright leaves names that start with an
  underscore out of variance inference, so the stored `_value` does not
  affect it. `Final` is still used where it fits.

### Methods on the variant that ignores the function

`Nothing.map`, `Ok.recover`, `Fail.then` and similar methods take
`Callable[[Never], object]` (aliased as `DummyFunc` in `result.py`), which
accepts any one-argument function. `Nothing.map` and `Nothing.then` return a
new `Nothing[U]` rather than `self`, because the type parameter changes and
`Nothing[T]` is not a `Nothing[U]`. `Fail.map` can return `self` because the
failure type does not change.

### Defaults for inferred failure types

`Ok.then` and `Fail.recover` declare their failure type parameter with a
default of `Never` (`[U, F: FailReason = Never]`). Without it, a function
that only ever returns `Ok` gives Pyright nothing to infer `F` from, and the
result contains `Fail[Unknown]`, which spreads in strict mode. With it, the
result contains `Fail[Never]`, which holds no values.

### Smaller points

- `__eq__` takes `other: object`, not `Any`, so Pyright requires an
  `isinstance` check before `other` is used.
- After `isinstance(other, Some)`, the cast is to `Some[object]`, not
  `Some[T]`: the other `Some` may hold a different type, and `object` is the
  narrowest type that is certain.
- In `__rshift__` implementations, `isinstance` against a generic marker
  narrows to `_OrDefault[Unknown]`, so the code uses
  `cast(_OrDefault[object], rhs)`. A bare `Nothing()` with no expected type
  becomes `Nothing[Unknown]`, so it is written `Nothing[Never]()`.
- A function whose type parameter is chosen by the caller cannot return a
  fixed type for it. `result_value` was first declared
  `[T, F: FailReason] -> Result[T, F]` but always returns a plain
  `FailReason`, so it is now `-> Result[T]`.

## 7. Equality and hashing

All four variants define `__eq__`, `__hash__` and `__repr__`. (The `Maybe`
rewrite had briefly lost them by dropping `@dataclass`, which made
`Some(1) == Some(1)` false.)

- Two `Some`s or `Ok`s are equal when their values are equal; two `Fail`s
  when their reasons are equal.
- **All `Nothing`s are equal**, whatever their type parameter. Type
  parameters do not exist at runtime, and Python already treats
  `[] == []` and `None == None` this way regardless of declared types.
  Comparing a `Maybe[str]` with a `Maybe[int]` is a type checker's concern,
  not `__eq__`'s. Equal objects must have equal hashes, so every `Nothing`
  hashes the same.

## 8. FailReason

`FailReason` is a `@dataclass(frozen=True, kw_only=True)` with `message`,
`code`, `cause` and `exception`, plus `from_exception()` and a `stacktrace`
property.

A hand-written class was tried first, to avoid what was thought to be an
invariance problem. But variance only applies to type parameters, and
`FailReason` is not generic; subtyping comes from inheritance. The
hand-written version also broke two things:

- Dataclass subclasses generate their own `__init__`, so the base fields were
  never set.
- A hand-written `__eq__` compared only the base fields, so reasons of
  different classes, or with different subclass fields, compared equal.

The dataclass fixes both: its `__eq__` requires the same class and compares
every field. Keyword-only base fields let subclasses add positional fields.
**Subclasses must also be frozen dataclasses.** The custom `__repr__` was
removed so that the base class and subclasses print the same way.

## 9. Iter

`Iter` was aligned with the `Maybe` and `Result` design:

- **`traverse` became `all_some` and `all_ok`.** `traverse` is Haskell jargon,
  the same problem as `bind`. A single method that accepted both `Maybe` and
  `Result` functions was considered and rejected: with no items, func is
  never called, so the method cannot tell whether to return `Some([])` or
  `Ok([])`, and returning the wrong one breaks callers that match on it.
  `then_all` / `then_all_ok` was also considered; the matching pair
  `all_some(func) -> Maybe[list[U]]` and
  `all_ok(func) -> Result[list[U], F]` was chosen as plain English. Both stop
  at the first failure. `all_ok` gives its failure type a `Never` default,
  like `then`.
- **`filter_map` accepts both kinds of function.** It returns an `Iter`
  either way, so it has no empty-case problem. With a `Result` function it
  drops the `Fail`s and their reasons.
- **`tap` was added**, completing the shared naming table. It is lazy: func
  runs as each item is consumed.
- **`map` stays strict**, like Python's built-in `map` and `Result.map`: a
  `None` result is kept as an item, and `filter_map` is the way to drop
  items.
- **No `>>` on `Iter`**, because method chaining already reads well.

## 10. Known limitations

- **Nested match patterns are not seen as exhaustive.** Pyright does not
  treat `case Fail(ParseError())` plus `case Fail(OutOfRange())` as covering
  `Fail[ParseError | OutOfRange]`. Match in two steps: `Ok` / `Fail(reason)`,
  then on `reason`. The docs show this form.
- **`result_value` can let an exception type into the `Ok` type.** Called
  with a value typed `int | ValueError`, it is typed
  `Ok[ValueError | int] | Fail[FailReason]`. This is imprecise rather than
  wrong, and hard to fix in Python's type system.
- **`or_raise` makes the traceback longer each time** the same `Fail` is
  raised, because each `raise` adds frames to the stored exception.

## 11. Documentation tooling

Docs use MkDocs with the Material theme and `mkdocstrings`, in a separate
`docs` dependency group, with Ruff for signature formatting. Material for
MkDocs reaches end of life on 2027-05-05; its successor, Zensical, is
designed to read an existing `mkdocs.yml`.

## 12. Open questions

- Replace `or_raise`'s `RuntimeError` with a dedicated exception that keeps
  the `FailReason` object, such as `FailedResult(reason)`. Deferred until the
  API has been used more.
- Whether to add `>>` to `Result` (see section 5).
- Whether to fix the traceback growth in `or_raise` by saving the original
  traceback in `from_exception`.
- Whether to add `Iter.partition(func)`, which would collect every `Ok`
  value and every failure reason (`tuple[list[U], list[F]]`) so that a
  validation can report all failures at once. `partition` usually means
  splitting by a predicate, so `split_results` is an alternative name.
