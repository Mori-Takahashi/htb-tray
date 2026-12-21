# Security and privacy

If you find a security issue, use GitHub's private vulnerability reporting option when available.
Otherwise ask the maintainer for a private channel without including details in a public issue.

Never attach a real VPN profile, certificate, private key, configuration, hosts file, raw log or
unredacted screenshot. Replace addresses with RFC 5737 or RFC 3849 documentation addresses.
Rotate any exposed credential immediately. Deleting a file leaves earlier commits intact.

## Before publishing

- Run `python3 ci/privacy.py` from the repository root and `gitleaks git --log-opts=--all --redact .`
  in a complete clone. Check staged changes with `gitleaks git --staged --redact .` before pushing.
- Review historical examples, author metadata, tags, release assets, issue attachments and workflow
  logs separately. Automated scans can miss sensitive content, especially in binaries and images.
- Check the release workflow and protect the main branch and release tags. Checksums supplied by
  the same release detect corruption but do not authenticate the publisher independently.

## Local data

Linux stores recent profile paths, the last IP and settings in the user's configuration directory.
The managed hosts block is visible to other users of the computer. Treat VPN logs as sensitive.
Windows reads adapter metadata locally. Neither implementation includes these values in update
requests. GitHub receives normal request metadata including the client IP and application version.
Linux automatic checks can be disabled. Windows checks are manual.
