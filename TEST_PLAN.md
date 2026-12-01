# Test plan

The isolated test suite uses a temporary database and standard-library WSGI requests. Tests 01–20 correspond to mandatory cases T01–T20 in the assignment. Their source includes role, action, expected response, and assertions; the runner output records actual results and pass/fail.

Additional tests cover CSRF, audit append-only behavior, invalid grades, revocation when a user is disabled, multiple roles, record ownership, and exclusion of secrets from audit logs (T21–T27). Run `python3 -m unittest discover -s tests -v`. Capture your own test output and screenshots of users and roles, authorized and denied actions, hashed passwords and audit logs. Screenshots do not replace source or repeatable tests.
