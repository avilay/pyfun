# Use Cases

## Optional Fields

### Problem Statement

I have the information of user profiles in a dictionary. The dictionary may contain the `"email"` key or it may not. If it does, I want to extract it and normalize it to lowercase.

```python
profiles = [
    {
        "email": "   COOKIE@Monster.com   ",
        "name": "Cookie Monster",
        "last_activity_at": "2026-10-01T22:54:14.627670",
    },
    {
      "name": "Happy Orange", 
      "last_activity_at": "2026-12-08T14:54:30.648066"
    },
]
```

#### No PyFun Solution

```python
# Solution 1
if "email" in profile:
  email = profile["email"].strip().lower()
else:
  email = ""

# Solution 2  
email = profile.get("email", "")
if email:
  email = email.strip().lower()
```

#### PyFun Solution

```python
# Solution 1
email = maybe(profile.get("email")) >> it.strip().lower() >> or_default("")

# Solution 2
email = maybe(profile.get("email")).map(str.strip).map(str.lower).or_default("")
```

### Problem Statement

I have the same profile dictionaries from above. I also have a function that will calculate if a user should be included in the daily-active-user and monthly-active-user count given the number of days since their last login. I want to calculate the DAU/MAU metric for a given profile.

```python
def calc_activity_metric(days_since_last_login: int) -> tuple[int, int]:
  ...
```

#### No PyFun Solution

```python
# Solution 1
dau, mau = -1, -1
if "last_activity_at" in profile:
  activity_at = profile["last_activity_at"]
  dt = datetime.fromisoformat(activity_at).date()
  delta_days = (date.today() - dt).days
  dau, mau = calc_activity_metric(delta_days)
  
# Solution 2
dau, mau = -1, -1
activity_at = profile.get("last_activity_at")
if activity_at is not None:
  dt = datetime.fromisoformat(activity_at).date()
  delta_days = (date.today() - dt).days
  dau, mau = calc_activity_metric(delta_days)
```

#### PyFun Solution

```python
dau, mau = maybe(profile.get("last_activity_at")) \
						.map(datetime.fromisoformat) \
						.map(date) \
						.map(lambda dt: (date.today() - dt).days) \
						.map(calc_activity_metric)
						.or_default((-1, -1))
```

### Problem Statement

I have an order tracking system. If the order has been shipped, it will have the shipment information. If the shipment has been actually shipped it will have the tracking information. The tracking information may or may not have the ETA. The ETA, if it is present is usually in ISO format, but it might have other strings like `"soon"`. Given an order, I want to be able to find its delivery date.

```python
@dataclass
class Tracking:
  carrier: str
  number: str
  eta: str | None
  
@dataclass
class Shipment:
  warehouse: str
  tracking: Tracking | None  # packed, but no tracking number yet
  
@dataclass
class Order:
  id: int
  shipment: Shipment | None  # placed, but not shipped yet
```

#### No PyFun Solution

```python
eta: datetime | None = None
if oder.shipment is not None:
  if order.shipment.tracking is not None:
    if order.shipment.tracking.eta is not None:
      try:
        eta = date.fromisoformat(order.shipment.tracking.eta)
      except ValueError:
        pass
```

#### PyFun Solution

```python
# if the given function throws a ValueError, it will return as Nothing
# otherwise the parsed date will be returned
# type of try_parse_date is Callable[[str], Maybe[date]]
try_parse_date = maybe(date.fromisoformat, ValueError)

# Solution 1
eta = maybe(order.shipment) >> it.tracking.eta >> try_parse_date >> or_none()

# Solution 2
eta = maybe(order.shipment).map(lambda s: s.tracking).map(lambda t: t.eta).bind(try_parse_date).or_none()
```

If the objects are declared in a `pyfun` friendly way -

```python
@dataclass
class Tracking:
  carrier: str
  number: str
  eta: Maybe[str]
  
@dataclass
class Shipment:
  warehouse: str
  tracking: Maybe[Tracking]
  
@dataclass
class Order:
  id: int
  shipment: Maybe[Shipment]
```

then I can do -

```python
eta = order.shipment >> it.tracking.eta >> try_parse_date >> or_none()

# - OR -

eta = order.shipment.bind(lambda s: s.tracking).bind(lambda t: t.eta).bind(try_prase_date).or_none()
```

If I want to print the string `eta` before attempting to parse it, I can do -

```python
eta = order.shipment >> it.tracking.eta >> tap(print) >> try_parse_date >> or_none()
```

## Error Handling

### Rough Notes

Why do we need `fail_as()` method?

1. **Adding context as an error moves up the call stack**

A low-level reason says *what* broke, and the caller adds *what it was trying to do*. The original reason is kept as `cause`:

```python
def load_config(path: Path) -> Result[str]:
  return read_text(path).fail_as(lambda r: FailReason(message=f"cannot load config {path}", cause=Some(r)))
```

The final message reads "cannot load config /etc/app.toml", and the original `FileNotFoundError` is still reachable through `cause`.

2. **Translating between layers**

The database layer fails with database reasons, but the service layer shouldn't expose this to its callers:

```python
def get_user(uid: int) -> Result[User, UserNotFound]:
  return db.fetch_user(uid).fail_as(lambda r: UserNotFound(uid, message=f"no user {uid}", cause=Some(r)))
```

Callers match on `UserNotFound` and never need to know about `RowMissing` or whatever the db layer uses.

3. **Collapsing several reason types into one**

After a chain of steps the type might be `Fail[ParseError] | Fail[OutOfRange]`. If callers only need to know the "the port setting was bad", we can collapse those into a single type:

```python
def load_port(raw: str) -> Result[int, BadPortSetting]:
  return parse_port(raw) >> check_range >> fail_as(lambda r: BadPortSetting(raw, message=r.message, cause=Some(r)))
```

The signature then stays simple and doesn't grow with each step.

4. **Adding information only the caller has**

`parse_port` doesn't know which file or line it was called for, but the loop that calls it does:

```python
for lineno, line in enumerate(lines, 1):
  port = parse_port(line).fail_as(lambda r: ParseError(r.raw, message=f"line {lineno}: {r.message}"))
```

5. **Converting at the boundary**

At the edge of the program, we turn domain reasons into whatever the outside world expects, such as ah HTTP status, an exit code, or a user friendly message.

```python
response = handle(request).fail_as(to_http_problem)   # UserNotFound => 404, etc.
```







