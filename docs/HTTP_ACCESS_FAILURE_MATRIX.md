# HTTP access failure matrix

| Result | Classification | Automatic retry |
|---|---|---|
| 2xx | Access granted | No |
| 3xx | Redirect pending | Follow only through guarded navigation |
| 401 | Authentication required | No |
| 403 | Unknown forbidden cause; recovery required | No |
| 404 | Not found | No |
| 408 | Request timeout | Bounded |
| 409 | Conflict | No |
| 429 | Rate limit | Bounded, honor supported Retry-After seconds |
| 5xx | Server error | Bounded |
| DNS, reset, connection timeout, navigation timeout | Transient transport failure | Bounded |
| TLS, certificate, refused connection, browser initialization or termination | Recovery required | No |
| Unknown | Recovery required | No |

An HTTP success still requires a valid screenshot and verified storage for a factual observation. Redirects remain subject to the egress guard. Tests of classification do not establish external access.
