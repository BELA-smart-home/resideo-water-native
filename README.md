# Resideo Water Native — L5

**Unreleased experimental branch (v0.2.0-beta.1). Stable v0.1.0 remains read-only.**

Monitor a Resideo L5 Wi-Fi water shutoff valve using a normal Resideo Smart
Home account. A separate Resideo Developer account is not needed for this
integration. It uses Resideo's cloud service, not a local LAN protocol.

This is an independent community companion to
[Resideo Native](https://github.com/Kosztyk/resideo_native), not an official
Resideo product or an official release of the upstream project.

## Current status

The v0.1.0 component has been installed successfully on one live Home
Assistant system. Account sign-in, location/device selection, and all eight
entities were verified against one actual L5 valve. Wider compatibility,
long-term polling stability, and all possible valve/alarm states still need
testing. Separate L1 leak detectors are not yet supported.

**This branch adds experimental valve control.** The command format was
identified by static interoperability analysis of the Resideo mobile app;
both close and open commands have now been successfully tested on one physical Resideo L5 valve. Wider compatibility and long-term reliability remain unverified. The control entity is disabled
by default; opening additionally requires an explicit integration option.
No protection settings are changed. Do not rely on this integration as a
primary flood alarm or safety system. Keep the manufacturer's physical
protection and official app configured.

## What appears in Home Assistant

| Entity | Meaning |
| --- | --- |
| Water leak (binary sensor) | Cloud-reported wet/dry state of the selected L5 |
| Connectivity (binary sensor) | Cloud-reported online/offline state |
| Valve state | Cloud-reported position/status |
| Valve control (experimental) | Optional native HA valve entity (disabled by default) |
| Device temperature (API) | Raw API reading |
| Motor cycles (API) | Raw API counter |
| Motor average current (API) | Raw API reading |
| Motor maximum current (API) | Raw API reading |
| Operating time (API) | Raw API reading |

The physical units of the temperature, motor current, and operating time
fields have not been verified. Therefore the integration does not assume
units or convert values. Device readings are treated as unknown/unavailable
if the cloud reports that the device is offline or does not confirm
connectivity. A failed poll also marks the entities unavailable.

Cloud polling interval: **120 seconds**. This is not a real-time alarm.

## Manual installation

1. Download or clone this repository.
2. Copy the entire `custom_components/resideo_water_native` directory into
   `<Home Assistant configuration directory>/custom_components/`.
   Keep the existing `resideo_native` installation, if present, untouched.
3. Restart Home Assistant.
4. Go to **Settings → Devices & services → Add integration** and search for
   **Resideo Water Native (L5, experimental)**.
5. Sign in with your normal Resideo account. If necessary, choose browser
   sign-in. Enter credentials and callback URLs only within Home Assistant,
   never in a public issue or forum post.
6. Select the intended location and L5 valve. If your account has multiple
   homes or valves, make sure you select the correct one.
7. Check the valve, leak and connectivity readings against the official app.

The integration does not save the account password; it stores refreshable
authorization in Home Assistant's config entry for cloud access. Select
only a device that you are authorized to monitor.

File/folder names are case-sensitive: `protocol` and `translations` must
be lowercase. If the integration menu labels are blank immediately after
installation, restart Home Assistant to reload translations.

This unreleased branch is intended solely for supervised testing. It has not
yet been submitted to the Home Assistant Marketplace.

## Implementation and safety scope

The initial location/device lookup uses the existing Resideo Native
authentication flow and read-only location listing. The selected location
is then queried using the L5 type-list endpoint. The component verifies the
device identity at setup and uses the selected stable identifier for
subsequent updates. Monitoring uses GET requests to fixed Resideo hosts, with redirects disabled.
The optional control uses a fixed PUT operation on the selected stable L5
identifier, only when an explicit valve action is requested. Authentication itself
uses the upstream OAuth flow.

No access tokens, account credentials, device IDs, home addresses, live
logs, screenshots or APK files are included in this repository. Do not post
them in bug reports either.

## Experimental control: supervised validation only

- Do not install this branch as an unattended upgrade. Back up HA and keep a
  known-good copy of v0.1.0. No automatic valve actions are installed.
- Enable the disabled **Valve control (experimental)** entity only while you
  are at the device and have confirmed the test will not interrupt an
  essential water supply. Closing is the only supported action initially.
- Confirm the leak alarm and device status in the official app; request
  closing once, observe the physical valve, and compare the HA and official
  app states. If any result is uncertain, stop and inspect the device rather
  than repeating the command. Do not rely on the integration to respond to
  flooding.
- To test reopening, first physically confirm there is no leak anywhere
  protected by the valve and that all paired sensors are dry, then enable
  the integration option **Allow valve opening (experimental)**. Only try
  reopening under direct supervision and disable that option again afterwards.
  Never create an automatic reopening routine.
- Before a command, the component reads the selected L5 afresh and refuses
  ambiguous devices, unconfirmed connectivity, or an unstable valve status.
  Opening additionally requires an explicit dry status. A read from the
  cloud may be delayed or incomplete; it cannot prove that the entire water
  system is safe. The separately paired L1 detectors are not supported.
- The command code does not perform application-level write retries, follow
  redirects, or assume a successful physical movement from a 2xx response.
  It performs limited read-back checks. On an uncertain result, check the
  official app and physical valve. The HTTP transport or cloud may have its
  own delivery behavior; exactly-once execution is not guaranteed.
- Roll back by disabling the control entity and restoring the previous
  read-only component version. This does not reset or modify onboard
  protection. If downgrading, remove the disabled experimental control
  entity from HA's entity registry if it remains listed.

## Reporting problems

Please include your Home Assistant version, integration version, L5 model,
a short redacted error message, and the expected/actual behavior. Do not
include authorization URLs, tokens, full API responses, serial numbers,
account names, addresses, or passwords.

The protocol tests are independent of Home Assistant and use only
synthetic fixtures:

```bash
python -m pip install -r requirements-test.txt
python -m unittest discover -s tests -v
```

Testing on more devices and documenting the units of the raw diagnostic
values are welcome contributions. The initial physical close/open test passed; broader hardware validation remains pending.

## Credits and license

The authentication modules are derived from
[Kosztyk/resideo_native v0.5.3](https://github.com/Kosztyk/resideo_native/tree/v0.5.3)
(commit `3b6e43f1a5199568534e88f74fcf7ed26ee4a5fa`).
The original MIT license and copyright notices are retained. The API client
identifiers used by that upstream public code are not personal account
credentials.

Independent community companion by BELA Smart Home contributors; distributed
under the MIT license. Thanks to the upstream contributors for their work.
