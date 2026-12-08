# Security Policy

## Supported Versions

| Version | Supported |
| :--- | :--- |
| `2.0.x` | Yes |
| `< 2.0` | No |

## Security Architecture Summary

- **Loopback-Only Binding:** The HTTP dashboard server binds to `127.0.0.1` by default and is never intended to be exposed directly to untrusted networks.
- **CSRF & Origin Enforcement:** All state-changing `POST /api/*` endpoints require `X-Requested-With: WEMonitor`, a per-launch cryptographic `X-WE-Token` compared in constant time, and loopback `Origin` hostname validation (`127.0.0.1` or `localhost`).
- **Credential Storage at Rest:** Session tokens and router credentials are stored locally via Windows DPAPI (`CryptProtectData` bound to the active Windows user) or `0600` owner-only permissions on POSIX systems.
- **DOM XSS Mitigation:** Externalized JS/CSS assets (`dashboard.js`, `dashboard.css`) with strict HTML entity escaping (`esc()`) across all ISP and router data fields.

## Reporting a Vulnerability

If you discover a security vulnerability (such as a localhost CSRF bypass, DOM XSS vector, credential exposure, or path traversal issue), **please do not report it in a public GitHub issue**.

Instead:
1. Use GitHub's **Private Vulnerability Reporting** (**Security** tab -> **Report a vulnerability**) on `https://github.com/asstt765/we-quota-monitor`, **or**
2. Open a minimal issue asking maintainers for a private contact channel without posting exploit details or sensitive payloads.

We aim to acknowledge vulnerability reports within **48 hours** and publish a verified fix promptly.
