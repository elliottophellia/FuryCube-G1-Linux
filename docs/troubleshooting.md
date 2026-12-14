# Troubleshooting

| Symptom | Likely cause | Fix |
| ------- | ------------ | --- |
| `permission denied` on `/dev/hidraw*` | udev rule missing | `sudo ./packaging/install.sh`, then re-plug the dongle |
| GUI says *Offline* | dongle not enumerated or wrong node | `furycube-g1 probe`; check `lsusb | grep 1d57` |
| *The mouse did not answer query…* | mouse asleep | move the mouse, press a button, retry |
| Writes seem ignored | writes were sent too fast over 2.4 GHz | use the app (it spaces writes by 300 ms) instead of custom scripts |
| Fire button clicks once | helper not running | `furycube-g1 scroll status`; press **Apply** in the GUI or run `furycube-g1 scroll restore` |
| Scroll speed has no effect | helper cannot open the evdev node or `/dev/uinput` | re-run `sudo ./packaging/install.sh`, log out and in |
| Left button does nothing | button map lost *Left Click* | `furycube-g1 reset` (or *More → Factory reset* in the GUI) |
| GUI does not start (`xcb` plugin) | missing Qt system libraries | install `libxcb-cursor0` (Debian/Ubuntu) |

## Collecting information for a bug report

```bash
furycube-g1 --version
furycube-g1 probe --raw
furycube-g1 status
lsusb | grep -i 1d57
```

Never post anything from `~/.config` unless you have checked it; profiles only contain mouse settings.
