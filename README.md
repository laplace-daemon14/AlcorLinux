<h1 align="left">
  Alcor GNU/Linux
</h1>

**Release:** `2026.12.02` &nbsp;·&nbsp; **Architecture:** `x86_64`

<p align="center">
  <a href="https://alcorlinux.netlify.app/">Website / Docs</a> ·
  <a href="https://alcorlinux.netlify.app/laplace">Laplace</a> ·
  <a href="https://alcorlinux.netlify.app/support">Support</a> ·
  <a href="https://alcorlinux.netlify.app/community/">Community</a> ·
  <a href="https://alcorlinux.netlify.app/alcorland">AlcorLAND</a> ·
  <a href="https://discord.gg/DXAkaSTXPw">Discord</a>
</p>

<!-- Main screenshot: add the current AlcorLAND desktop screenshot here when selected. -->

---

## About

Alcor GNU/Linux is an Arch-based distribution with CachyOS repository and kernel integration, four installation profiles, and an optional container-based security-tools environment.

The system is organized around three parts:

- **Alcor GNU/Linux (Host):** the main operating system. It handles the desktop, everyday applications, hardware, services, and system packages.
- **Algol:** a container-based environment for security tools. It uses Podman, Distrobox, and the BlackArch repository.
- **AlcorLAND:** Alcor's desktop layer. It provides the Hyprland setup, themes, panels, desktop utilities, and Alcor-specific commands.

## Main features

- Four installation profiles: **Pentest**, **Daily**, **Carma**, and **Expert**.
- XFCE, Hyprland, or a terminal-only installation can be selected in the installer.
- CachyOS repository and kernel integration for the profiles that use it.
- Algol and Alcor Router for separating supported security packages from regular Host packages.
- An AlcorLAND desktop with three themes and a command-line interface.
- A categorized security-tools catalogue containing **434 entries**.
- Custom Plymouth boot themes, first-boot setup, and GPU detection with optional driver installation.
- `alcor-update`, the profile-aware Alcor GNU/Linux update and patch manager, is nearing completion.

## Alcor Installer

Alcor Installer uses a PyQt6 graphical interface with a Calamares-based installation process and a custom backend.

The interface includes these sections:

| Section | Purpose |
| --- | --- |
| **Installer** | Select the installation profile, desktop, and packages. |
| **AlcorLAND** | View the desktop layer and its features. |
| **Community** | Browse projects that can be installed alongside Alcor. |
| **LaplaceTools** | Access tools from the Laplace ecosystem. |
| **Help** | Installation guidance. |

The installer includes package categories, package search, select-all and clear-all controls, a selected-package counter, and profile import, export, and save options. It also detects available GPU hardware and displays driver suggestions. Driver installation is optional and only proceeds when selected by the user.

### Desktop selection

The installer offers three choices:

- **XFCE**
- **Hyprland**
- **No Desktop** — a terminal-only system that starts in TTY mode.

XFCE and Hyprland can also be installed together. When a graphical desktop is selected, LightDM is configured for the selected sessions. The No Desktop option disables the graphical login manager and starts the system in a multi-user text environment.

### Hardware and installation process

GPU detection covers Intel, AMD, and NVIDIA graphics hardware. Detection and driver installation are separate steps: the installer can show suitable options without installing a driver automatically.

The Calamares backend applies the selected profile, desktop, kernel, packages, and optional drivers to the installation target. It also prepares the boot configuration, initramfs, Plymouth theme, and first-boot services.

## Installation profiles

The installer has four profiles. These are separate from the three visual themes available in AlcorLAND.

### AlcorPentest

A security-focused installation using the standard `linux` kernel. Its package groups cover:

- Reconnaissance and information gathering
- Web testing and vulnerability analysis
- Wireless and network analysis
- Password, exploit, and utility tools
- Network traffic and OSINT
- Cloud and container security
- Forensics and reverse engineering
- Social engineering and privacy

The profile includes tools such as Nmap, Recon-ng, Subfinder, Amass, Burp Suite, SQLMap, Gobuster, FFUF, Wireshark, Ghidra, and Radare2.

### AlcorDaily

A general-purpose desktop profile for everyday use. It uses the `linux-cachyos-bore` kernel and offers package groups for:

- Gaming
- Digital workspace and media
- Productivity and development
- Communication and file management
- Terminal and system utilities
- Virtualization and containers
- System monitoring and hardware

Examples from its package selection include Steam, Lutris, Wine, OBS, Firefox, Chromium, Git, Neovim, Python, Node.js, GCC, Rust, Go, QEMU, libvirt, and btop.

### AlcorCarma

A hybrid profile combining the Daily host system with the Algol security environment. It uses the CachyOS-integrated Host, installs the selected kernel, and prepares Algol and Distrobox. During first boot, package routing sends security tools to Algol and regular desktop or development applications to the Host.

Available kernel choices include `linux-cachyos` and `linux`.

### AlcorExpert

A configurable profile for users who want to choose the main system components themselves.

| Setting | Options |
| --- | --- |
| **Kernel** | Standard, LTS, Zen, Hardened, CachyOS Default, or CachyOS BORE |
| **Package profile** | None, Pentest, Daily, or Carma |
| **Firewall** | None or UFW |

When UFW is selected, the profile configures incoming traffic as DROP, outgoing traffic as ACCEPT, and forwarded traffic as DROP, then enables the firewall service.

## CachyOS integration

Alcor keeps its Arch-based foundation while using CachyOS repositories and kernels in the profiles that need them.

The installation process checks the CPU's supported instruction level before selecting the appropriate CachyOS repository variant. The available levels include Generic, `x86-64-v3`, and `x86-64-v4` / `znver4` where supported.

Repository setup includes keyring and mirror configuration, signature verification, processor-specific repository selection, and Multilib support. Alcor retains the regular Arch `pacman` package rather than replacing it with the CachyOS pacman fork.

The Daily and Carma profiles use the CachyOS repository setup. Expert enables it when a CachyOS kernel is selected.

## Algol and Alcor Router

Algol is the security-tools environment used by the Pentest, Carma, and applicable Expert installations. It is created with rootful Podman and Distrobox, uses the container name `algol`, and is configured with the BlackArch repository.

Alcor Router connects package management on the Host with package management inside Algol. It identifies supported security packages and can direct them to Algol, while regular desktop and development packages remain on the Host.

The user can also choose the destination explicitly with the `--host` and `--algol` options. The router identifies security packages using package names, BlackArch groups, and Alcor's own tool catalogue.

Commands installed in Algol can be exported to the user's `~/.local/bin` directory. Supported graphical applications can also receive desktop entries so they appear in the application menu.

The Daily profile skips Algol and Router, avoiding the extra container environment when it is not needed. Pentest, Carma, and applicable Expert configurations prepare the security environment.

> **Security note:** Algol is a rootful container integrated with the Host. It keeps the security-tool environment organized separately, but it is not a hardened sandbox or a security boundary for running untrusted code.

## Security tools catalogue

Alcor includes its own categorized catalogue with **434 entries**. Each entry stores the package name, command name, display name, and category.

| Category | Entries |
| --- | ---: |
| SiberBilgi | 148 |
| SiberDatabase | 6 |
| SiberSifre | 39 |
| SiberSniffing | 39 |
| SiberWeb | 63 |
| SiberWireless | 31 |
| SiberZafiyet | 108 |
| **Total** | **434** |

The catalogue is a curated selection of tools, not a copy of every package in the BlackArch repository. Package names and executable names are tracked separately because they do not always match. Catalogue checks are available to verify package availability and expected command locations.

## AlcorLAND

AlcorLAND is Alcor's desktop configuration layer, built around Hyprland. It brings together the desktop configuration, themes, panel, application launcher, terminal, lock screen, wallpaper handling, and system utilities.

### Themes

| Theme | Appearance |
| --- | --- |
| **Pentest** | Red and black |
| **Daily** | Dark blue |
| **Hybrid** | Dark purple |

The themes share the same desktop layout while changing its visual identity.

### Desktop components

| Component | Role |
| --- | --- |
| **Hyprland** | Main Wayland compositor and desktop session |
| **Waybar** | Panel and system information |
| **Wofi** | Application launcher |
| **Kitty** | Terminal |
| **Hyprlock** | Screen lock |
| **Hyprpaper** | Wallpaper management |
| **VibePanel Control Center** | Desktop control center |
| **Fastfetch** | System information in the terminal |

AlcorLAND also includes monitor configuration, diagnostics, and recovery commands.

<!-- Add screenshots when selected:
![AlcorLAND - Pentest](images/alcorland-pentest.png)
![AlcorLAND - Daily](images/alcorland-daily.png)
![AlcorLAND - Hybrid](images/alcorland-hybrid.png)
-->

### AlcorLAND commands

The `alcorland` command provides access to the desktop settings and maintenance tools.

| Command | Function |
| --- | --- |
| `alcorland theme pentest` | Switch to the Pentest theme |
| `alcorland theme daily` | Switch to the Daily theme |
| `alcorland theme hybrid` | Switch to the Hybrid theme |
| `alcorland theme current` | Show the active theme |
| `alcorland theme list` | List available themes |
| `alcorland monitors` | Open the monitor configuration |
| `alcorland status` | Show a quick system status |
| `alcorland doctor` | Run detailed diagnostics |
| `alcorland ui restart` | Restart the desktop interface |

The older `alcorland-theme`, `alcorland-help`, and `alcorland-restart` commands are retained for compatibility.

### Monitor configuration

Personal monitor settings are stored separately at:

```text
~/.config/hypr/monitors.lua
```

AlcorLAND keeps this file separate from its default templates. Theme changes and AlcorLAND reinstallation preserve an existing personal monitor configuration; a starter file is created when one does not exist.

### Lock screen

The AlcorLAND lock screen includes separate visual variants for Firefox and Spotify. Hyprlock also includes a music display integration using `hyprlock-music.sh` and the `music.webp` asset.

## Alcor Update

`alcor-update` is Alcor GNU/Linux's distribution-level update and patch manager. It is separate from AlcorLAND and does not manage AlcorLAND themes or desktop configuration.

The updater uses the `laplace-daemon14/AlcorUpdates` GitHub repository as its release source. Releases can target one Alcor edition or every edition:

| Release tag | Target |
| --- | --- |
| `pentest-v1.1.0` | Pentest |
| `daily-v1.1.0` | Daily |
| `carma-v1.1.0` | Carma |
| `expert-v1.1.0` | Expert |
| `all-v1.1.0` | All editions |

When it starts, `alcor-update` checks the system for the Algol container and enabled CachyOS repositories. These are used as indicators when suggesting an edition; the user confirms the suggestion or selects the correct edition. The selected edition is saved for later runs. Use `--select-profile` to choose it again.

The updater checks the GitHub Releases API, filters published releases for the saved edition and shared `all` releases, then processes pending updates in publication order. Before applying each update, it downloads and displays that release's `README.md` so the user can review the changes. Installation requires confirmation. The corresponding `update.sh` is downloaded, checked with `bash -n`, and then executed.

Applied releases, their installation details, and update results are recorded under `/var/lib/alcor-update`. The downloaded release notes and scripts are kept there as well. A release is marked as installed only after its update script completes successfully; failed and skipped updates are recorded separately.

```bash
alcor-update
alcor-update --select-profile
alcor-update --help
```

The updater is being finalized as part of the Alcor GNU/Linux release process.

## Boot appearance — Plymouth

Alcor includes profile-specific Plymouth boot themes:

| Installation profile | Plymouth theme |
| --- | --- |
| Pentest | `alcor` |
| Daily | `Dalcor` |
| Carma | `Calcor` |
| Expert | `alcor` |

The `alcor-plymouth` command checks the required Plymouth and mkinitcpio components, verifies theme files, applies the selected theme, and rebuilds the initramfs. Dalcor and Calcor include 110-frame animation assets.

<!-- Add a boot or Plymouth screenshot here when selected. -->

## First boot

After installation, `alcor-firstboot.service` and its timer finish setting up the selected system. The process prepares the desktop, enables the selected graphical session, checks network availability, and initializes Algol when the selected profile requires it.

If the network is not available, the desktop remains usable and the Algol setup is retried later. The first-boot process also checks that the container has been created, installs packages assigned to the Host, and removes temporary installer files and shortcuts when setup is complete.

## Community and LaplaceTools

The installer includes a Community section for related projects:

- **LightPacket** — a Python library for packet creation, parsing, capture, and replay.
- **LightBPF** — a classic Berkeley Packet Filter engine written in Python.
- **CZA** — a command-line application catalogue and installer.

LightPacket and LightBPF support installation to either the Host or Algol where applicable. CZA is presented as a separate project in the Community section.

**LaplaceTools** is a section for tools developed alongside Alcor as part of the Laplace ecosystem.

Community projects are maintained by their respective developers. Their inclusion in the installer does not mean that Alcor audits or maintains every third-party project.

## Base system

The base package selection covers more than the desktop. It includes tools and services for:

- **System and terminal:** `base`, `sudo`, Zsh, Git, curl, wget, and Fastfetch.
- **Disk and recovery:** GParted, GRUB, Parted, Btrfs tools, Cryptsetup, and TestDisk.
- **Networking:** NetworkManager, OpenVPN, OpenConnect, iwd, and iperf3.
- **Bluetooth:** BlueZ, BlueZ utilities, and Blueman.
- **Virtualization and containers:** QEMU, VirtualBox tools, Podman, and Distrobox.
- **Hardware work:** OpenOCD, Flashrom, I²C tools, Minicom, and Sigrok.

The installed package set depends on the selected profile and installer options.

## Download

**Release:** `2026.12.02`  
**Image:** `AlcorLinux-2026.12.02-x86_64.iso`  
**Architecture:** `x86_64`  
**Size:** approximately `2.1 GB`

- [Download ISO](https://archive.org/download/alcor-linux-2026.12.02-x-86-64/AlcorLinux-2026.12.02-x86_64.iso)
- [Archive.org release page](https://archive.org/details/alcor-linux-2026.12.02-x-86-64)

## Installation

1. Download the Alcor GNU/Linux ISO.
2. Write the image to a USB drive.
3. Boot the computer from the USB drive.
4. Open Alcor Installer and select a profile, desktop, and package options.
5. Continue through the Calamares installation process.

Back up important files before installing. The installation process can modify or erase data on the selected disk.
