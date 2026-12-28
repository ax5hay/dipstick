# Security

Report a problem privately, through a GitHub security advisory on this repository or through
https://akshaybajpai.com. Please do not open a public issue.

These count as security problems here:

- Any way to make dipstick send a command that is not read-only.
- A saved scan that contains the VIN when `--vin` was not used.
- A crafted reply or scan file that does more than show wrong values.

Anyone within Bluetooth range can usually connect to a low-cost adapter, because its PIN is fixed. dipstick
cannot change that. Unplug the adapter when you are done.
