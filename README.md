# Atmoce Cloud for Home Assistant

HACS custom integration for [Atmoce-Cloud](https://www.atmocecloud.com). Polls the Atmoce-Cloud REST API and exposes every site and device (gateway, microinverter, battery storage) as sensors.

## Setup

1. Install via HACS as a custom repository, or copy `custom_components/atmocecloud` into your Home Assistant `config/custom_components` directory.
2. Restart Home Assistant.
3. Settings → Devices & Services → Add Integration → **Atmoce Cloud**.
4. Enter the `app_key` and `app_secret` issued by Atmoce-Cloud for your caller system (see the Atmoce-Cloud API Reference, section 3.1.2).

## Options

After setup, open the integration's **Configure** options to change the poll rate (default 60 seconds, minimum 30 seconds).
