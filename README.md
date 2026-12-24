# Resideo Water Native — L5

**Experimental, read-only Home Assistant custom integration (v0.1.0).**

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

**Monitoring only:** there is no valve entity, switch, close/open command,
device configuration write, or protection-setting change. Do not rely on
this integration as a primary flood alarm or safety system. Keep the
manufacturer's physical protection and official app configured.

## What appears in Home Assistant

| Entity | Meaning |
| --- | --- |
| Water leak (binary sensor) | Cloud-reported wet/dry state of the selected L5 |
| Connectivity (binary sensor) | Cloud-reported online/offline state |
| Valve state | Cloud-reported position/status |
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
   **Resideo Water Native (L5, read-only)**.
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

This experimental release is intended for manual installation. It has not
yet been submitted to the Home Assistant Marketplace.

## Implementation and safety scope

The initial location/device lookup uses the existing Resideo Native
authentication flow and read-only location listing. The selected location
is then queried using the L5 type-list endpoint. The component verifies the
device identity at setup and uses the selected stable identifier for
subsequent updates. Every device-data request is a GET to a fixed Resideo
host; redirects are disabled for those requests. Authentication itself
uses the upstream OAuth flow.

No access tokens, account credentials, device IDs, home addresses, live
logs, screenshots or APK files are included in this repository. Do not post
them in bug reports either.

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
values are welcome contributions. Valve control is deliberately outside
this release's scope.

## Credits and license

The authentication modules are derived from
[Kosztyk/resideo_native v0.5.3](https://github.com/Kosztyk/resideo_native/tree/v0.5.3)
(commit `3b6e43f1a5199568534e88f74fcf7ed26ee4a5fa`).
The original MIT license and copyright notices are retained. The API client
identifiers used by that upstream public code are not personal account
credentials.

Independent community companion by BELA Smart Home contributors; distributed
under the MIT license. Thanks to the upstream contributors for their work.
