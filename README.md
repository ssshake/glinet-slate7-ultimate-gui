# GL-iNet Slate 7 - Ultimate Custom GUI (project name: DaGGaNet)

A custom touch screen UI for the 76x284 LCD screen on the GL.iNet Slate 7 travel router. It suppliments the stock `gl_screen` with screensavers, a scrolling marquee, customizable buttons, manual fan control, screen brightness control, live router stats, a connected clients list, and a ping test!

A page in the router's web admin configures all of it.

Best of all both UIs can co-exist thanks to using the physical toggle switch to seamlessly cycle between them. The router's side switch picks the screen. Left shows this UI, right shows the stock GL.iNet screen. The transition between the stock screen and this new screen is seamless and looks properly integrated.

![Home screen](docs/screenshots/home.png)

## Contents

- [Screen savers](#screen-savers)
- [Marquee](#marquee-free-digital-signage)
- [Screens](#screens)
- [Side switch](#side-switch)
- [Web UI](#web-ui)
- [Requirements](#requirements)
- [Install](#install)
- [Uninstall](#uninstall)
- [Script buttons](#script-buttons)
- [Files on the router](#files-on-the-router)
- [Developing on a desktop](#developing-on-a-desktop)
- [Layout](#layout)

## Screen savers

|                                                                                                                                                |                                                                                                             |
| ---------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| ![Marquee](docs/screenshots/saver-marquee.gif) **Marquee**: scrolling text in colored, optionally blinking segments, written on the LuCI page. | ![Matrix](docs/screenshots/saver-matrix.gif) **Matrix**: falling green code.                                |
| ![Starfield](docs/screenshots/saver-starfield.gif) **Starfield**: the Windows 95 classic.                                                      | ![Plasma](docs/screenshots/saver-plasma.gif) **Plasma**: shifting color waves.                              |
| ![Mystify](docs/screenshots/saver-mystify.gif) **Mystify**: bouncing polygons with trails.                                                     | ![Party](docs/screenshots/saver-party.gif) **Party**: a rainbow light bar.                                  |
| ![Comet](docs/screenshots/saver-comet.gif) **Comet**: an LED strip with a running head and a cyan tail.                                        | ![Life](docs/screenshots/saver-life.gif) **Life**: Conway's Game of Life in bright blue.                     |
| ![Fish](docs/screenshots/saver-fish.gif) **Fish**: an aquarium with roaming fish, swaying weed, bubbles and clams.                             | ![Castaway](docs/screenshots/saver-castaway.gif) **Castaway**: a tribute to Johnny Castaway. He fishes, naps, waves at passing ships and sleeps under the stars as the day turns to night. |

The idle screen saver starts after a set number of quiet minutes. It can show one screen saver or rotate through a list.

## Marquee: free digital signage!

![Marquee](docs/screenshots/saver-marquee.gif)

I spend a lot of time behind a booth or table at events and expos, demoing my products, and this travel router is sitting on the table with me anyway. So I turned its screen into a scrolling marquee: free signage for my name, a website, a product or whatever I want people walking past to see.

You write the message on the LuCI page, in **Services → DaGGaNet**:

- Build the text from segments, each with its own color (16 to choose from) and an optional blink. Drag segments to reorder them.
- A live preview shows how the message will look before it goes on the screen.
- A grid of symbols (☺ ♫ ▲ ► ● ♦ and more) can be copied into any segment, and each one has its own hand-drawn bitmap on the LCD.
- **Play** puts it on the screen right away, and **Stop** takes it off. The message can be up to 1000 characters.

![Marquee editor in LuCI](docs/screenshots/marquee.jpg)

Add **Text marquee** to the idle screen saver, and the sign comes back on its own whenever nobody has touched the screen for a few minutes. A tap gets you back to the router UI, and you can also start it from the screen saver menu on the router.

## Screens

### Home

![Home screen](docs/screenshots/home.png)

The top row shows WAN throughput, CPU load, memory, CPU temperature and the number of connected clients. The clock sits in the middle. The backdrop is the wallpaper you set for the stock screen in the GL.iNet admin panel.

The top-left button runs a script of your choice, under a label you pick. Tapping the ▲/▼ upload and download rates opens the network check, and tapping the clock opens the brightness screen.

### Brightness

![Brightness](docs/screenshots/brightness.png)

To get here, tap the clock in the middle of the home screen. Drag or tap the bar, then tap OK to return home. The new level takes effect as you drag and is saved when you lift your finger.

This is the same screen brightness setting as the GL.iNet admin panel, so the stock screen and the web UI follow whatever you pick here. The custom screen and screen savers follow a change made in the admin panel too.

### Fan

![Fan control](docs/screenshots/fan.png)

Pick a fixed fan speed from 0% to 100%, or revert control back to the stock `gl_fan` with the STOCK button, which is green while the stock control is in charge. The CPU temperature and fan RPM sit between STOCK and BACK. Your choices in this screen survive reboots. 

The issue with the stock firmware's fan control is it only kicks the fan in at 70C which means the fan usually never runs and the device runs hotter than it needs to. I found that running the fan at 20% is basically silent and reduced the temperature of the CPU by up to 20C! Switching between manual and default control is dead simple. I prefer to leave mine at 20% all of the time. Even 40% is not that loud and cools it even further. 

### Connected clients

![Connected clients](docs/screenshots/clients.png)

Online devices with their hostname and IP, eight to a page. With more than eight, ▲ and ▼ above BACK flip between pages. The list comes from GL.iNet's own client tracking, with ARP and the DHCP leases as a fallback. I find this really useful to quickly looking up IPs when I'm on the road at event centers doing demos. 

### Network check

![Ping test](docs/screenshots/debug.png)

Pings 8.8.8.8 four times and shows replies, loss, min/avg/max round trip and the last reply. PING AGAIN reruns it.

### Script button confirmation

![Confirm prompt](docs/screenshots/confirm.png)

A script button can ask before it runs. On a toggle, the question names the state it is about to switch to.

### Screen saver menu

![Screen savers, page 1](docs/screenshots/savers.png)
![Screen savers, page 2](docs/screenshots/savers2.png)

Tap a name to play it now. SCREEN SAVER ON/OFF turns the idle screen saver on or off. TIMEOUT sets how many quiet minutes pass before it starts: each tap steps through 1 to 10 minutes. Longer times can be set on the LuCI page, and the button shows them too. The next tap goes back to 1. A touch ends any screen saver.

## Side switch

The physical toggle switch on the Slate 7 isn't really that useful for much out of the box, so I thought it was a perfect mechanism to be able to switch between the stock UI and this UI!

The [setup script](#install) remaps the router's physical side switch for you. It installs a switch hook named `Custom_LCD_UI` and selects it as the switch function, so there is nothing to set by hand. Switch left (on) shows this UI and right (off) shows the stock GL.iNet screen.

You can also set or change this in the GL.iNet admin panel under **System → Toggle Button Settings**. Pick **Custom_LCD_UI** under Toggle Button Function and press **Apply**. The option appears once the setup script has run. If the switch was ever given another function, choosing it here brings the screen swap back.

![GL.iNet Toggle Button Settings with Custom_LCD_UI selected](docs/screenshots/toggle-switch-settings.jpg)

The setup script also replaced the default UI launcher on boot with a new one that detects which position the switch is in. This means you get to choose whether to show the stock UI or this new UI on start up by simply setting the switch. If you happen to give the switch a different function, run `/etc/init.d/gl_screen enable` so the stock screen still comes up after a reboot.

## Web UI

Installing adds **Services → DaGGaNet** to LuCI. From there you can:

- Write the marquee text as segments, each with its own color and blink. A live preview shows the result, and a grid of symbols (♫ ☺ ▲ and more) can be copied into the text.
- Play or stop any screen saver on the LCD.
- Turn on the idle screen saver, set its timeout and choose what it shows.
- Set or release the fan override.
- Set up the script button: label, script, one-shot or toggle, and whether to ask first.

![Marquee, screen savers, idle screen saver and fan settings](docs/screenshots/web-admin1.jpg)

![Screen savers, fan and script button settings](docs/screenshots/web-admin2.jpg)

## Requirements

- A GL.iNet Slate 7 on GL.iNet firmware 4.x. The installer checks for `/etc/gl-switch.d` and `/etc/init.d/gl_screen`.
- `python3` on the router: `opkg update && opkg install python3`.

## Install

Copy this repo to `/root/dagganet` on the router and run the setup script:

```sh
scp -O -r glinet-lcd root@192.168.8.1:/root/dagganet
ssh root@192.168.8.1 sh /root/dagganet/setup.sh
```

The setup script:

- Installs the LuCI page.
- Binds the side switch to this UI.
- Stops `gl_screen` from starting at boot.
- Installs the `dagganet-idle`, `dagganet-fan` and `dagganet-brightness` boot services. The last one keeps the custom screen and screen savers at the brightness set in the GL.iNet admin panel, which the stock screen otherwise only applies while it is showing.

Afterwards, log out of LuCI and back in, and flip the side switch once so the screen matches it.

The pieces can also be installed on their own:

| Script | Installs |
| --- | --- |
| `luci/install.sh` | The LuCI page and the boot services |
| `lcd/setup-ui.sh` | The side switch hook and the boot services |
| `install-services.sh` | Only the screen saver, fan and brightness boot services |

## Uninstall

Changed your mind? One command puts the router back the way GL.iNet ships it:

```sh
ssh -t root@192.168.8.1 sh /root/dagganet/uninstall.sh
```

The script lists what it is about to remove, asks you to type `yes`, then explains each step as it goes. It:

- Stops the custom screen, screen savers and marquee.
- Removes the screen saver, fan and brightness boot services, and hands the fan back to the stock fan control.
- Unhooks the side switch and turns the stock GL.iNet screen back on, including at boot.
- Removes the DaGGaNet page from LuCI.
- Deletes all DaGGaNet settings.

The program files stay in `/root/dagganet` so you can reinstall later. Delete them with `rm -rf /root/dagganet` once you're sure. Afterwards the side switch has no job, so pick a new one under **System → Toggle Button Settings** if you like.

## Script buttons

Put a shell script in `custom-scripts/` and pick it for the button on the LuCI page. The screen runs it with `/bin/sh`, so it does not need to be executable.

- A **one-shot** runs with no arguments. Exit 0 shows OK, and exit 1 shows FAILED.
- A **toggle** runs with `on` or `off`. Exit 0 flips the label between On and Off.
- **Ask before running** shows the YES/NO prompt first.

`custom-scripts/example.sh` is a template. `custom-scripts/shutdown.sh` powers off the router.

`custom-scripts/shutdown-pi.sh` shuts down a Raspberry Pi over SSH. It expects the Pi at `10.0.4.2` with user `pi`; change `PI_HOST` and `PI_USER` at the top of the script. The Pi must accept the router's SSH key and allow `sudo` without a password.

## Files on the router

| Path | Holds |
| --- | --- |
| `/etc/dagganet-buttons.conf` | Script button settings |
| `/etc/dagganet-button-state` | Last on/off state of each toggle |
| `/etc/dagganet-marquee.txt` | Marquee text |
| `/etc/dagganet-idle.conf` | Idle screen saver settings |
| `/etc/dagganet-fan-pwm` | Fan override duty, 0 to 255 |
| `/etc/dagganet-fan.mode` | `override` or `stock` |

## Developing on a desktop

The UI and the screen savers run on Windows, macOS or Linux with Python 3 and tkinter. Router-only commands are logged instead of run, and stats and clients are faked.

![desktop preview](docs/screenshots/desktop-preview.jpg)

The preview has nothing to install from pip. tkinter is part of Python, but some systems leave it out:

- **Windows and macOS:** the installers from [python.org](https://www.python.org/downloads/) include it.
- **Homebrew Python on macOS:** `brew install python-tk`
- **Debian and Ubuntu:** `sudo apt install python3-tk`
- **Fedora:** `sudo dnf install python3-tkinter`

To check, run `python -m tkinter`. A small window should open.

```sh
python tools/preview.py
python tools/preview.py --page debug --scale 4
python tools/preview.py --wallpaper tools/wallpaper.jpg --buttons my-buttons.conf
python tools/preview.py --saver fish
python tools/preview.py --saver marquee --marquee my-text.txt
```

`tools/preview.sh` is a shortcut that opens the preview with the project wallpaper and a test "Custom Action" script button from `tools/preview-buttons.conf`. Extra arguments go through to `preview.py`:

```sh
sh tools/preview.sh
sh tools/preview.sh --page clients
```

The preview lists extra test clients, so the client list has several pages to flip through.

Click to touch. Press S to save a screenshot to `tools/screenshots/`, H to go home, and Esc to quit.

The preview reads JPEG wallpapers with `djpeg` or `ffmpeg` when one is on the PATH, the same way the router does. PNG wallpapers need neither.

### Screenshots

The screenshots in this README come from `tools/readme_shots.py`, which needs [Pillow](https://pypi.org/project/pillow/):

```sh
pip install -r tools/requirements.txt
python tools/readme_shots.py
python tools/readme_shots.py --wallpaper some-other.jpg --zoom 4
```

The script:

- Crops the wallpaper to the screen's shape.
- Adds a fake "Custom Action" script button.
- Records an animated GIF of each screen saver at its real speed. The marquee GIF is one full scroll, and the rest are 4 to 6 seconds.
- Pins the clock, stats, clients, fan and ping result, so reruns give the same images.
- Writes every page and screen saver to `docs/screenshots/`.

## Layout

| Path | Contents |
| --- | --- |
| `lcd/ui.py` | The touch UI |
| `lcd/demos/` | Screen savers, plus `fbutil.py` for framebuffer drawing |
| `lcd/text_marquee.py`, `lcd/text_marquee.sh` | Marquee renderer and player |
| `lcd/idle_daemon.sh` | Idle screen saver |
| `lcd/screen_hold.sh` | Hands the panel between the UI and screen savers |
| `lcd/handoff.py` | Please-wait screen while the stock screen shuts down |
| `lcd/gl-switch.d/` | Side switch hook |
| `fan/` | Fan override and its boot service |
| `luci/` | The LuCI page |
| `custom-scripts/` | Scripts for the script button, including a Raspberry Pi shutdown over SSH |
| `tools/` | Desktop preview and screenshot tools |
