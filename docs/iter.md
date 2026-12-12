# Iter

`Iter[T]` wraps any iterable and gives it chainable, lazy methods. Operations
that may find nothing return a [`Maybe`](maybe.md), and operations that apply
a function that can fail work with both `Maybe` and [`Result`](result.md).

```python
from pyfun import Iter

Iter(range(10)).filter(lambda x: x % 2 == 0).map(lambda x: x * 10).take(3).to_list()
# [0, 20, 40]
```

## Laziness

Methods that return an `Iter` do no work until the result is consumed, for
example by `to_list()`, `first()` or a `for` loop. This means `Iter` works
with infinite iterables:

```python
from itertools import count

Iter(count()).filter(lambda x: x % 2 == 0).take(3).to_list()    # [0, 2, 4]
```

Like any iterator, an `Iter` can only be consumed once.

## Transformations

These return a new `Iter` and are lazy:

| Method | Does |
|---|---|
| `map(func)` | applies func to each item |
| `filter(pred)` | keeps the items for which pred returns True |
| `take(n)` | keeps at most the first n items |
| `filter_map(func)` | applies a func that returns a `Maybe` or `Result`, keeping only the successful values |
| `tap(func)` | calls func with each item for its side effect, as the item flows through |

Like Python's built-in `map`, `Iter.map` keeps `None` results as items. Use
`filter_map` to drop items that have no result:

```python
to_int = maybe_func(int, ValueError)

Iter(["8080", "http", "443"]).filter_map(to_int).to_list()        # [8080, 443]
Iter(["8080", "http", "443"]).filter_map(parse_port).to_list()    # [8080, 443]
```

With a `Result` function, `filter_map` drops the `Fail`s together with their
reasons. Use `all_ok` when the failures matter.

`tap` is handy for debugging a pipeline. Because it is lazy, func runs only
for the items that are actually consumed:

```python
Iter(raws).tap(log.debug).filter_map(to_int).take(2).to_list()
```

## Consuming operations

| Method | Returns |
|---|---|
| `to_list()` | the items as a list |
| `first()` | `Some(first item)`, or `Nothing()` if there are none |
| `find(pred)` | `Some(first matching item)`, or `Nothing()` |
| `reduce(func)` | `Some(combined value)`, or `Nothing()` if there are no items |
| `reduce(func, initial)` | the combined value, which is `initial` if there are no items |
| `all_some(func)` | `Some(list of values)` if func returns a `Some` for every item, otherwise `Nothing()` |
| `all_ok(func)` | `Ok(list of values)` if func returns an `Ok` for every item, otherwise the first `Fail` |

The results that are a `Maybe` chain like any other:

```python
Iter([3, 9, 4]).reduce(max).map(str).or_default("empty")    # "9"
```

## Applying a function that can fail to every item

`all_some` and `all_ok` stop at the first failure and do not process later
items. With no items, they succeed with an empty list.

```python
Iter(["1", "2"]).all_some(to_int)            # Some([1, 2])
Iter(["1", "x"]).all_some(to_int)            # Nothing()

Iter(["8080", "443"]).all_ok(parse_port)     # Ok([8080, 443])
Iter(["8080", "x"]).all_ok(parse_port)       # Fail(ParseError(...))
```

`all_ok` keeps the failure type: with `parse_port` returning
`Result[int, ParseError]`, the result is typed `Result[list[int], ParseError]`.

There are two methods rather than one because the empty case needs to know
which kind of result to return. With no items, func is never called, so a
single method could not tell whether to return `Some([])` or `Ok([])`.
