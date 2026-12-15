# Security Policy

## Scope

`furycube-g1` communicates locally with your USB/Bluetooth mouse via Linux `hidraw` and `uinput`. It does not open network ports or collect telemetry.

## Hardware safety

- The controller enforces a **Left-Click safety guard** so a broken button map cannot leave you without a working Left Click.
- Wireless `SetFeature` writes are spaced 300 ms apart to avoid firmware flash corruption.
- Report `0x08` readbacks verify the 16-bit checksum before updating local profiles.

## Reporting a vulnerability

If you discover a security or hardware-safety issue (for example, an unguarded `udev` rule, privilege escalation in `packaging/install.sh`, or a packet that can soft-brick a device), please open a private security advisory on GitHub or email `dimaserlansyah5@gmail.com`.
