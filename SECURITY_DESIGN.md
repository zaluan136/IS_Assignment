# Security design

## Data flow and trust boundaries

```mermaid
flowchart LR
    User[Browser: untrusted] -->|HTTP requests; use HTTPS in deployment| App[Python WSGI application]
    App --> Policy[Authentication and scoped authorization]
    Policy -->|Parameterized queries| DB[(SQLite: users and academic records)]
    App -->|Append-only triggers| Audit[(Audit log)]
```

## Threat model

| Asset / threat | Impact | Control |
| --- | --- | --- |
| Account compromise | Impersonation and data access | PBKDF2 with random salts, generic login errors; add MFA and throttling |
| Privilege escalation | Unauthorized access | Server-side role checks, default deny, logged role management |
| IDOR | Another student's data exposed | Ownership check on every record request |
| SQL injection | Data disclosure or tampering | Parameterized SQL and validation |
| XSS | Script execution in browser | Output encoding and content security policy |
| Unauthorized grade changes | Academic integrity loss | Assigned-course authorization and audit log |
| Audit log tampering | Concealed abuse | Append-only triggers; separate audit storage recommended |
| Credential or record leakage | Privacy and account compromise | Environment configuration, ignored DB, generic errors |
| Session replay | Unauthorized use after logout | Server-side session revocation and expiry |
| CSRF | Unauthorized changes | Session-bound CSRF tokens on authenticated writes |

## Access-control matrix

| Operation | Student | Lecturer | Registrar | Auditor | Administrator |
| --- | --- | --- | --- | --- | --- |
| Read profile and grades | Own | Assigned course roster | All | Deny | Deny |
| Update student contact email | Own | Deny | Deny | Deny | Allow |
| Create/update student profile | Deny | Deny | Allow | Deny | Deny |
| Read roster | Deny | Assigned course | All | Deny | Deny |
| Create enrollment | Deny | Deny | Allow | Deny | Deny |
| Change grade | Deny | Assigned course | Deny | Deny | Deny |
| Read audit and role config | Deny | Deny | Deny | Allow | Deny |
| Manage users and roles | Deny | Deny | Deny | Deny | Allow |

A user with multiple roles receives the union of grants and each grant retains its own scope. Student ownership uses the server-side `students.user_id`; lecturer scope uses `courses.lecturer_id`. Registrar and lecturer duties are distinct, but this prototype allows assigning both roles to the same user. Enforce organization-specific role conflicts and independent approvals in a real system.

## Remaining risks

| Limitation | Likelihood | Impact | Risk | Recommendation | Implemented |
| --- | --- | --- | --- | --- | --- |
| SQLite lacks DB accounts and triggers can be removed | Medium | High | High | Restricted server DB accounts and independent audit service | No |
| No MFA or rate limits | High | High | High | Add MFA, throttling and monitoring | No |
| Development server and optional Secure cookie | Medium | High | High | Hardened deployment with HTTPS and secure cookies | No |
| No encryption of data and backups at rest | Medium | High | High | Encrypt storage and backups, manage keys separately | No |
| No pre-authentication login CSRF | Low | Medium | Medium | Add pre-auth CSRF token and Origin validation | No |
| Conflicting roles allowed | Medium | High | High | Separation-of-duties policy and dual approval | No |

## Policy adjustment
Students can update their own email. Administrators can update student and lecturer email through the dedicated contact endpoint. Lecturers have read-only access to their own contact information. A registrar may update student names but not email. Administrators may not change their own roles or disable their own account; other administrators can still grant powerful roles, so independent approval and separation of duties remain necessary. Shared demo passwords, no MFA or rate limiting, SQLite file-level privileges, and local development server remain significant risks. No system can guarantee absolute security.
