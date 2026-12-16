# Security

Dial-in runs locally and talks to printers on your network, so security issues can have physical consequences. Please report them privately.

## Reporting

Use GitHub's **Report a vulnerability** button on the repository's **Security** tab (private vulnerability reporting). Please don't open a public issue for a security problem.

Include what you found, how to reproduce it, and what an attacker could do with it.

## In scope

- Anything that lets another device, or a web page in your browser, reach the local Dial-in server.
- Any way to make Dial-in write to a printer while it's printing or paused, skip a backup, or send G-code.
- Leaks of print-server API keys: to the app window, logs, other servers or anywhere else.
- Writes to slicer files other than the user's own presets.

## Out of scope

- The update path: a download that isn't from GitHub, isn't listed in the release's `SHA256SUMS.txt`, or doesn't match it must never run.
- Someone with access to your user account reading `printers.json` in the data folder. API keys are stored there unencrypted, like your browser profile.
- Security of Moonraker, OctoPrint or the slicers themselves.
