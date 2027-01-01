# Ring Notify: calls and messages on a cheap R11 smart ring

I was looking all over the web for a ring that shows me who is calling or messaging, and found nothing. Meanwhile I had a cheap R11 ring with a small screen sitting in a drawer. It does heart rate and steps, but I already wear a RingConn for those, so I never really used it. So I repurposed it.

Now it shows who it is for calls, SMS and WhatsApp. With an iPhone it needs no app. With Android it uses a small one.

![The ring showing CALL and SMS](images/ring-photo.jpg)

*The real ring with this firmware: an incoming call and a text message.*

**Right after `CALL`, `SMS` or `CHAT`, the ring shows who it is:**
- **Saved in your phone's contacts:** the person's **name** scrolls across the screen.
- **Not saved:** their **phone number** scrolls across instead.

I had the idea and the ring, and tested it on my finger. The code is all [Claude Code](https://claude.com/claude-code): it figured out how the firmware works, wrote the new firmware and the Android app, and tested them in an emulator before I put anything on the ring.

Hetch

> [!CAUTION]
> ## Disclaimer: this can brick your ring
> Installing custom firmware can **permanently break your ring**. There is no known way to repair an R11 that does not start after an update.
>
> Everything here is provided as is, without any warranty. **You do this entirely at your own risk. I accept no responsibility** for a bricked ring, lost data, missed calls or messages, or any other damage or loss.
>
> Only do this with a ring you can afford to lose. This project is not connected to the maker of the ring or of QRing.

## Will it work on my ring?

Only if **both** of these match. The app checks them and refuses any other ring.

| | Must be exactly |
|---|---|
| Hardware | `RT11_V1.0` |
| Firmware | `RT11_1.00.26_250514` |

The Bluetooth name starts with `R11` (mine is `R11_AD02`). The name alone is not enough: a very similar ring, `RT11CR`, has different hardware and **will not work**. You can see both values in the app's log after tapping **Connect**, before you install anything.

## Which version?

| | **FULL** | **LIGHT** |
|---|---|---|
| Caller's name, SMS and WhatsApp sender | ✅ | ✅ |
| Press to dismiss, press to see the last missed one (iPhone) | ✅ | ✅ |
| Clock and battery level | ✅ | ✅ |
| Charging light | ✅ | ✅ |
| Heart rate, steps and the ring's other original features | ✅ | ❌ switched off to save battery |
| Green light flashing under the ring | as original | off |
| Tested on a real ring | see below | ✅ worn every day |

**LIGHT** is the one I wear. I use a RingConn for heart rate and steps, so I switched them off here to save the battery. **FULL** leaves everything the ring already does and only adds the messages.

**How far this is tested:** I wear LIGHT with my iPhone, and that's one ring. FULL passes the same tests in an emulator, and I ran an earlier version of it, without the press features, on my ring. This exact FULL build has **not** been on a real ring yet. I don't know the battery life yet for either.

## What you need

- The ring, charged to **at least 50%**.
- An **Android phone** (Android 8 or newer) to install the firmware.
- Internet on that phone the first time.

**iPhone users:** you need an Android phone only for the few minutes of installing. Borrow one. Afterwards the ring works with your iPhone alone.

## Install, step by step

1. **Turn Bluetooth off on your other phones**, so nothing else holds the ring. On the Android phone, close QRing completely.
2. Take the ring **off the charger** and keep it next to the Android phone.
3. On the Android phone, download **`ring-notify-1.0.apk`** from [Releases](../../releases/latest) and open it. Android will ask you to allow installing from this source.
4. Open **Ring Notify**, tap **Connect**, and allow Bluetooth. Wait for "Connected".

   <img src="images/app-main.png" width="280" alt="The main screen of the app">

   *Screenshots taken without a ring. In the app, the install buttons stay grey until the ring is connected.*

5. Tap **Install FULL** or **Install LIGHT**, read the warning, and accept it only if you agree.

   <img src="images/app-warning.png" width="280" alt="The warning before installing">

6. Leave the app open and the ring next to the phone. Do not touch either until it reaches 100%. The ring then restarts by itself.
7. Wait until the line at the top says **Firmware: Ring Notify firmware**. Done.

The app downloads the ring's original firmware from the maker's own server, checks it, adds my changes, and checks the result before sending anything to the ring.

## Set up with an iPhone

1. Turn **Bluetooth off on the Android phone**. The ring connects to one phone at a time.
2. On the iPhone open **Settings → Bluetooth** and tap the ring (`R11…`). Accept the pairing request.
3. If the iPhone asks to **allow notifications**, allow it. If names don't appear, tap the **ⓘ** next to the ring in the Bluetooth list and switch on **Share System Notifications**.
4. Ask someone to send you a WhatsApp message or call you.

That's all. The ring also takes the time from the iPhone.

**FULL and heart rate:** the ring still measures and shows heart rate and steps on its own screen. Using the QRing app on the iPhone together with the notifications has not been tested.

## Set up with an Android phone

1. Keep **Ring Notify** installed: on Android the app sends the names to the ring.
2. Tap **Allow notification access** and switch on **Ring Notify**. If Android says the setting is restricted, open the phone's **Settings → Apps → Ring Notify → ⋮ → Allow restricted settings**, then try again.
3. Tap **Test: call, SMS, WhatsApp** and watch the ring.
4. If names stop after a while, switch off battery optimisation for Ring Notify.

**Different from the iPhone:**
- The press features (dismiss, last missed one) are iPhone only.
- Real incoming calls may not show on some phones. They did not on my OPPO, because its call screen does not tell other apps it is an incoming call. SMS and WhatsApp are not affected.

## Using the ring

![The three labels: CALL, SMS and CHAT](images/ring-labels.png)

![A name scrolling past after CHAT](images/ring-message.gif)

*Drawings of what the screen is sent; the name is made up. On the real ring the small green footprints light up next to the text too, as in the photo at the top.*

The label comes first, then the person's name scrolls past, or their phone number if they are not in your contacts. The ring never shows the text of the message.

With an iPhone:

| You press… | The ring… |
|---|---|
| while a message is showing | clears it |
| while a call is ringing | clears it from the ring, and it won't count as missed. The phone keeps ringing |
| after you missed something | shows the last missed message or call first |
| otherwise | shows the clock, then the next page |

Good to know:
- The screen can only draw simple letters. `M` and `W` look odd, and names in non-Latin letters (Arabic, Chinese…) show the label only.
- The ring remembers only the **latest** missed one, and forgets it if it restarts.
- Nothing is shown while the ring is on the charger.

## Going back to the original

Open Ring Notify on the Android phone, connect, and tap **Put the original firmware back**. This is also an update, so the same risk applies. The app keeps its own copy of the original, so don't uninstall it if you may want to go back.

## Problems

| | |
|---|---|
| The ring isn't found | Turn Bluetooth off on every other phone, put the ring on the charger for a few seconds, take it off and try again |
| "This is not the ring this firmware was made for" | Your ring has other hardware or firmware. Please don't try to get around this check |
| "Charge the ring to at least 50% first" | Charge it, take it off the charger, try again |
| The connection is lost before 100% | The ring should keep its old firmware. Connect and start again |
| iPhone: no names | Check **Share System Notifications** (see above). If it is missing, tap **Forget This Device** and pair again |

## The firmware files

I don't share ready-made firmware files, because they would contain the maker's own code. Instead there are two small patches with only the changes: [`app/assets/full.ips`](app/assets/full.ips) and [`app/assets/light.ips`](app/assets/light.ips). The app applies them for you. If you want the files themselves, apply a patch to the original with any IPS tool:

| File | SHA-256 |
|---|---|
| Original [`RT11_1.00.26_250514.bin`](https://api2.qcwxkjvip.com/download/ota/RT11_V1.0/RT11_1.00.26_250514.bin) | `d0f35cb6439d7dc8b0ad0c5db2d9c8632f5bcf21cbc14bea33d1b3c4c53eaee4` |
| With `full.ips` | `cc4542e63f3771fefc5833611c44fac42f002da185aadf99d75382361b8f60d4` |
| With `light.ips` | `73fdc70f530f681e68c4d7ac7d54c6ab482622ffeff90392a919299f33a557e6` |

## For developers

- `firmware/iphone.c`: the iPhone part (Apple's notification service, pairing, clock, presses). About 3 KB of code added at the end of the original firmware.
- `firmware/show5.s`: the small command the Android app uses to show five characters.
- `firmware/build2.py`: builds the firmware and lists every byte changed in the original. `FULL=1` builds FULL.
- `firmware/test_*.py`: run the ring's own code in an emulator against a simulated iPhone.
- `app/`: the Android app, plain Java, built by `app/build.sh`.

To build: put the original file in `original/`, then

```sh
git clone https://github.com/danbiocchi/colmi-ring-firmware refs/colmi-ring-firmware
git -C refs/colmi-ring-firmware checkout 3b8371151ae0e9cf2647eea0fc97ca357caf5e4f
pip install unicorn capstone ziglang==0.17.1
cd firmware && python build2.py && FULL=1 python build2.py && python test_iphone.py
```

Changing the firmware yourself is how rings get bricked. Test in the emulator first.

## Thanks

- [danbiocchi/colmi-ring-firmware](https://github.com/danbiocchi/colmi-ring-firmware) for the firmware tools and emulator this is built on.
- [atc1441/ATC_RF03_Ring](https://github.com/atc1441/ATC_RF03_Ring) and [tahnok/colmi_r02_client](https://github.com/tahnok/colmi_r02_client) for their work on these rings.
- [Claude Code](https://claude.com/claude-code) for the reverse engineering, the code and the emulator tests.

The code and patches here are under the [MIT licence](LICENSE). The original firmware belongs to its maker.
