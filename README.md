# Open Quick Settings on a Sony Bravia from an iPhone

If the Quick Settings button on your Sony TV remote has stopped working, this builds an Apple Shortcut that opens the panel over your home network. It needs no ADB, no extra hardware and no app on the TV.

It works on an XBR-65A8H (2020, Android 10). Other Android-based Bravias have the same network control feature, but may need a different code. See [Other models](#other-models).

## What you need

- A Mac with Python 3, to build and sign the shortcut
- An iPhone that can reach the TV over Wi-Fi

## 1. Set up the TV

1. Press **Home**, then select the gear icon to open Settings.
2. Go to **Network & Internet → Home network setup → IP control**.
3. Set **Authentication** to **Normal and Pre-Shared Key**.
4. Select **Pre-Shared Key** and make up a key. Enter it with the on-screen keyboard, because the remote's number buttons can cause authentication failures.
5. Find the TV's IP address under **Network & Internet**, then reserve that address for the TV in your router so it doesn't change.

## 2. Add your settings

```sh
cp .env.example .env
```

Open `.env` and fill in your own values:

```sh
BRAVIA_HOST=192.168.1.50
BRAVIA_PSK=your-pre-shared-key
```

Git ignores `.env`, so your key stays out of the repo.

## 3. Test it

With the TV on, run:

```sh
python3 bravia.py send
```

Quick Settings should open on the TV.

## 4. Build the shortcut

```sh
python3 bravia.py build
open -a Shortcuts "build/TV Quick Settings.shortcut"
```

Click **Add Shortcut**. It will appear on your iPhone if iCloud sync is on for Shortcuts. If it doesn't, AirDrop the file to your phone.

Run it once on the iPhone and allow the connection if asked. You can then add it to the Home Screen, Control Center or Action Button.

**Don't share the built shortcut.** It contains your TV's key. Share this repo instead, so people can build their own.

## Other models

List every remote code your TV reports:

```sh
python3 bravia.py codes
```

Try likely ones while watching the TV, such as `Options`:

```sh
python3 bravia.py send Options
```

When you find the right one, build the shortcut with it:

```sh
python3 bravia.py build Options
```

## Troubleshooting

- **The TV's IP address changed:** update `.env`, then build and add the shortcut again. You can also edit the URL in the existing shortcut.
- **HTTP 403:** the key in `.env` doesn't match the one on the TV.
- **It times out:** check that the TV is on and the IP address is right. If the TV is on a separate network or VLAN, allow your phone to reach it on port 80.
