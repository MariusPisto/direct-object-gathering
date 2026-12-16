# Robot OS: Ubuntu Server 22.04 on the Raspberry Pi

The Pi runs Ubuntu Server 22.04 (64-bit) with no desktop, ROS 2 Humble `ros-base`, and the `poc/oak` camera PoC. Ubuntu 22.04 is required because ROS 2 Humble, the TurtleBot3 packages and our `dog` package all target it.

**Raspberry Pi 4 (or 3B+) only.** Ubuntu 22.04 does not boot on a Raspberry Pi 5.

## 1. Flash the SD card (on the laptop)

1. Install [Raspberry Pi Imager](https://www.raspberrypi.com/software/).
2. Device: your Pi. OS: *Other general-purpose OS → Ubuntu → Ubuntu Server 22.04.x LTS (64-bit)*. Storage: the SD card (32 GB or more).
3. In *Edit settings*, set the hostname (e.g. `dog`), a user and password, and enable SSH. The Wi-Fi network is optional here: it can be added later (step 2).
4. Write the card, put it in the Pi, plug the Pi into the router with an Ethernet cable and power it on. The first boot takes a few minutes. Ethernet works with no setup (DHCP).

## 2. Set up the Pi (over SSH)

Find the Pi's IP address in the router's list of connected devices (look for the hostname), then connect from the laptop with `ssh <user>@<ip>`. Ubuntu Server does not answer to `dog.local` out of the box, so use the IP.

If the Wi-Fi was not set in the Imager, add it now (the robot needs it once unplugged). Write this to `/etc/netplan/60-wifi.yaml` (`sudo nano /etc/netplan/60-wifi.yaml`), with your network name and password:

```yaml
network:
  version: 2
  wifis:
    wlan0:
      dhcp4: true
      optional: true
      access-points:
        "NETWORK_NAME":
          password: "PASSWORD"
```

then apply it: `sudo chmod 600 /etc/netplan/60-wifi.yaml && sudo netplan apply`.

## Before trusting it on the real robot

- **OpenCR firmware**: flash it once, following the ROBOTIS e-Manual ("OpenCR setup", Humble).
- **Camera power**: the OAK-D Pro can draw more than a Pi 4 USB port gives, especially with the IR projector on. If the camera disconnects or the Pi reboots, power the camera with a Y cable or a powered USB hub.
- **Ports**: the OAK PoC uses port 8765, the same port as `foxglove_bridge`, so do not run both on the Pi at the same time.
