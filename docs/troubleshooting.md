# Troubleshooting

| Symptom | Likely cause | Fix |
| ------- | ------------ | --- |
| `permission denied` on `/dev/hidraw*` | udev rule missing | `sudo ./packaging/install.sh`, then re-plug the mouse |
| GUI says *offline* | wrong node or 2.4 GHz radio asleep | `furycube-g1 probe`; move the mouse, press a button, retry |
| `status` shows *unconfigured (factory state)* | the unit shipped with empty config memory | see below |
| Writes are accepted but nothing changes | same — the device echoes frames but holds no profile | confirm with the vendor app; this state is not caused by this software |
| *The mouse did not answer…* | 2.4 GHz link latency | let the app retry (up to 4 retries per frame); keep the mouse awake |
| Scroll speed has no effect | helper cannot open the evdev node or `/dev/uinput` | `furycube-g1 scroll status`; re-run `sudo ./packaging/install.sh`, log out and in |
| Left button does nothing | key map lost *Left Click* | `furycube-g1 reset` (or *Factory Reset* in the GUI) |
| GUI does not start (`xcb` plugin) | missing Qt system libraries | install `libxcb-cursor0` (Debian/Ubuntu) |

## The unconfigured G1

Some G1 units (observed on both the wired and the 2.4 GHz interface) answer every sub-function but
return an all-zero profile region and report the header as invalid, so `read_header()` reports
`configured = False` and the readiness probe (sub-function `0xAA`) fails. The vendor application
behaves identically and refuses to configure the mouse (message id `0xD05`, code `0`).
Configuration writes are still accepted and echoed — the data simply never lands in the profile
region. Firmware 5.9.1 can be read from feature report id 5 on interface 0 and is the most reliable
probe in this state:

```bash
# 04 55 91 01 ... = firmware 5.9.1
furycube-g1 monitor /dev/hidraw0   # then write a feature report or use the app
```

## Collecting information for a bug report

```bash
furycube-g1 --version
furycube-g1 probe --raw
furycube-g1 status
lsusb | grep -i 320f
```

Never post anything from `~/.config` unless you have checked it; profiles only contain mouse settings.
