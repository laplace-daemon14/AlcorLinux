#!/usr/bin/env bash
set -Eeuo pipefail

TARGET_ROOT="${CALAMARES_TARGET:-/}"
SELECTION_FILE="${ALCOR_SELECTION_FILE:-/tmp/alcor_selection.txt}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOG_FILE="${ALCOR_BACKEND_LOG:-/tmp/alcor-backend.log}"

exec > >(tee -a "$LOG_FILE") 2>&1
echo "[*] [Alcor] Backend started: $(date -Is)"
echo "[*] [Alcor] CALAMARES_TARGET=${CALAMARES_TARGET:-unset}"

if [[ ! -f "$SELECTION_FILE" ]]; then
    latest_selection="$(find /tmp -maxdepth 1 -type f \
        -name 'alcor_selection_*.txt' -printf '%T@ %p\n' 2>/dev/null \
        | sort -nr | awk 'NR == 1 { print $2 }')"
    if [[ -n "$latest_selection" && -f "$latest_selection" ]]; then
        SELECTION_FILE="$latest_selection"
        echo "[*] [Alcor] Resolved selection file: $SELECTION_FILE"
    fi
fi

if [[ -z "${CALAMARES_TARGET:-}" ]]; then
    for candidate in /tmp/calamares-root /tmp/target /target /mnt; do
        if [[ -d "$candidate/etc" && -d "$candidate/boot" && -f "$candidate/etc/fstab" ]]; then
            TARGET_ROOT="$candidate"
            break
        fi
    done
fi

if [[ "$TARGET_ROOT" == "/" ]]; then
    while read -r mountpoint filesystem; do
        if [[ ( "$filesystem" == "ext4" || "$filesystem" == "btrfs" ) && \
              "$mountpoint" != "/" && \
              -d "$mountpoint/etc" && -f "$mountpoint/etc/fstab" ]]; then
            TARGET_ROOT="$mountpoint"
            break
        fi
    done < <(findmnt -rn -o TARGET,FSTYPE 2>/dev/null || true)
fi

echo "[*] [Alcor] Resolved target root: $TARGET_ROOT"

if [[ "$TARGET_ROOT" != "/" && ! -d "$TARGET_ROOT" ]]; then
    echo "[!] Calamares target does not exist: $TARGET_ROOT" >&2
    exit 1
fi

if [[ "$TARGET_ROOT" == "/" ]]; then
    echo "[!] [Alcor] No Calamares target root was provided; refusing to modify Live root." >&2
    exit 1
fi

copy_live_grub_configuration() {
    local live_root="${ALCOR_LIVE_ROOT:-/}"
    local live_default="$live_root/etc/default/grub"
    local target_default="$TARGET_ROOT/etc/default/grub"
    local relative_path
    local live_path
    local target_path

    if [[ -f "$live_default" ]]; then
        install -d "$(dirname "$target_default")"
        if [[ -f "$target_default" && ! -e "$target_default.alcor-backup" ]]; then
            cp -a "$target_default" "$target_default.alcor-backup"
        fi
        cp -a "$live_default" "$target_default"
        echo "[+] [Alcor] Copied Live GRUB defaults."
    fi

    for relative_path in \
        etc/default/grub.d \
        etc/grub.d \
        usr/share/grub/themes \
        boot/grub/themes; do
        live_path="$live_root/$relative_path"
        target_path="$TARGET_ROOT/$relative_path"
        if [[ -d "$live_path" ]]; then
            install -d "$target_path"
            cp -an "$live_path/." "$target_path/"
            echo "[+] [Alcor] Merged Live GRUB files: /$relative_path"
        fi
    done

    if [[ -f "$live_root/boot/grub/grub.cfg" ]]; then
        echo "[*] [Alcor] Keeping the generated Live grub.cfg out of the target; Calamares will generate a target-specific configuration."
    fi
}

if [[ ! -f "$SELECTION_FILE" ]]; then
    echo "[!] Alcor selection file not found: $SELECTION_FILE" >&2
    exit 1
fi

# ==========================================
# ALCOR PROFILE AND PACKAGE SELECTION
# ==========================================

PROFILE="$(sed -n 's/^PROFILE://p' "$SELECTION_FILE" | tail -n 1)"

case "$PROFILE" in
    pentest|daily|carma|expert) ;;
    *)
        echo "[!] [Alcor] Invalid or missing profile: ${PROFILE:-empty}" >&2
        exit 1
        ;;
esac

echo "[*] [Alcor] Selected profile: $PROFILE"

# Alcor profile -> Plymouth theme. Plymouth is already installed by the
# existing Alcor base system; this only selects and stages the profile theme.
case "$PROFILE" in
    pentest) PLYMOUTH_THEME="alcor" ;;
    daily)   PLYMOUTH_THEME="Dalcor" ;;
    carma)   PLYMOUTH_THEME="Calcor" ;;
    expert)  PLYMOUTH_THEME="alcor" ;;
esac

echo "[*] [Alcor] Selected Plymouth theme: $PLYMOUTH_THEME"

PACKAGES_RAW="$(sed -n 's/^PACKAGES://p' "$SELECTION_FILE" | tail -n 1)"
SELECTED_PACKAGES=()
declare -A SEEN_SELECTED_PACKAGES=()
IFS=',' read -r -a REQUESTED_PACKAGES <<< "$PACKAGES_RAW"

for package in "${REQUESTED_PACKAGES[@]}"; do
    [[ -z "$package" ]] && continue

    if [[ ! "$package" =~ ^[a-zA-Z0-9][a-zA-Z0-9@._+-]*$ ]]; then
        echo "[!] [Alcor] Invalid package name: $package" >&2
        exit 1
    fi

    if [[ -n "${SEEN_SELECTED_PACKAGES[$package]:-}" ]]; then
        continue
    fi

    SEEN_SELECTED_PACKAGES["$package"]=1
    SELECTED_PACKAGES+=("$package")
done

# Optional GPU driver installation selected in the frontend.
GPU_INSTALL="$(sed -n 's/^GPU_INSTALL://p' "$SELECTION_FILE" | tail -n 1)"
GPU_INSTALL="${GPU_INSTALL:-no}"
GPU_PLAN_RAW="$(sed -n 's/^GPU_PLAN://p' "$SELECTION_FILE" | tail -n 1)"
GPU_DEVICES_RAW="$(sed -n 's/^GPU_DEVICES://p' "$SELECTION_FILE" | tail -n 1)"

case "${GPU_INSTALL,,}" in
    yes|true|1) GPU_INSTALL="yes" ;;
    no|false|0|"") GPU_INSTALL="no" ;;
    *)
        echo "[!] [Alcor] Invalid GPU_INSTALL selection: $GPU_INSTALL" >&2
        exit 1
        ;;
esac

GPU_PLAN_ITEMS=()
GPU_DEVICE_ITEMS=()
GPU_PACKAGES=()
GPU_NVIDIA_SELECTED=false
if [[ "$GPU_INSTALL" == "yes" ]]; then
    if [[ -z "$GPU_PLAN_RAW" || -z "$GPU_DEVICES_RAW" ]]; then
        echo "[!] [Alcor] GPU driver installation was selected without a completed hardware scan." >&2
        exit 1
    fi
    IFS=',' read -r -a GPU_PLAN_ITEMS <<< "$GPU_PLAN_RAW"
    IFS=',' read -r -a GPU_DEVICE_ITEMS <<< "$GPU_DEVICES_RAW"
    echo "[*] [Alcor] User opted in to GPU driver installation: $GPU_PLAN_RAW"
else
    echo "[*] [Alcor] Optional GPU driver installation was not selected."
fi

# ==========================================
# KERNEL SELECTION
# ==========================================

NEEDS_CACHYOS_REPO=false
if [[ "$PROFILE" == "daily" ]]; then
    # AlcorDaily keeps its existing fixed CachyOS BORE kernel.
    KERNELS="linux-cachyos-bore"
    SELECTED_KERNELS=("linux-cachyos-bore")
    echo "[*] [AlcorDaily] linux-cachyos-bore (BORE scheduler) selected automatically."
else
    KERNELS="$(sed -n 's/^KERNELS://p' "$SELECTION_FILE" | tail -n 1)"

    if [[ -z "$KERNELS" ]]; then
        KERNELS="$(sed -n 's/^KERNEL://p' "$SELECTION_FILE" | tail -n 1)"
    fi

    IFS=',' read -r -a SELECTED_KERNELS <<< "$KERNELS"
    if [[ "${#SELECTED_KERNELS[@]}" -eq 0 || -z "${SELECTED_KERNELS[0]}" ]]; then
        echo "[!] [Alcor] No kernel selection was provided." >&2
        exit 1
    fi

    for kernel in "${SELECTED_KERNELS[@]}"; do
        case "$PROFILE" in
            carma)
                case "$kernel" in
                    linux-cachyos|linux) ;;
                    *)
                        echo "[!] [AlcorCarma] Unsupported kernel selection: $kernel (choose linux-cachyos or linux)." >&2
                        exit 1
                        ;;
                esac
                ;;
            expert)
                case "$kernel" in
                    linux|linux-lts|linux-zen|linux-hardened|linux-cachyos|linux-cachyos-bore) ;;
                    *)
                        echo "[!] [AlcorExpert] Unsupported kernel selection: $kernel" >&2
                        exit 1
                        ;;
                esac
                case "$kernel" in
                    linux-cachyos|linux-cachyos-bore) NEEDS_CACHYOS_REPO=true ;;
                esac
                ;;
            pentest)
                if [[ "$kernel" != "linux" ]]; then
                    echo "[!] [AlcorPentest] Only the standard Linux kernel is supported: $kernel" >&2
                    exit 1
                fi
                ;;
            *)
                echo "[!] [Alcor] Unsupported profile for kernel selection: $PROFILE" >&2
                exit 1
                ;;
        esac
    done
fi

echo "[*] [Alcor] Kernel selection: $KERNELS"
echo "[*] [Alcor] Selected package count: ${#SELECTED_PACKAGES[@]}"

# ==========================================
# DESKTOP SESSION SELECTION
# ==========================================

DESKTOPS_RAW="$(
    sed -n 's/^DESKTOPS://p' "$SELECTION_FILE" | tail -n 1
)"

if [[ -z "$DESKTOPS_RAW" ]]; then
    echo "[!] No desktop mode was selected. Choose a desktop or DESKTOPS:none for TTY-only mode." >&2
    exit 1
fi

IFS=',' read -r -a REQUESTED_DESKTOPS <<< "$DESKTOPS_RAW"

declare -A SELECTED_DESKTOP_SET=()
SELECTED_DESKTOPS=()

for desktop in "${REQUESTED_DESKTOPS[@]}"; do
    case "$desktop" in
        xfce|hyprland|none) ;;
        *)
            echo "[!] Unsupported desktop mode: $desktop" >&2
            exit 1
            ;;
    esac

    if [[ -z "${SELECTED_DESKTOP_SET[$desktop]:-}" ]]; then
        SELECTED_DESKTOP_SET["$desktop"]=1
        SELECTED_DESKTOPS+=("$desktop")
    fi
done

if (( ${#SELECTED_DESKTOPS[@]} == 0 )); then
    echo "[!] No desktop mode was selected." >&2
    exit 1
fi

has_desktop() {
    [[ -n "${SELECTED_DESKTOP_SET[$1]:-}" ]]
}

if has_desktop none && (( ${#SELECTED_DESKTOPS[@]} != 1 )); then
    echo "[!] No Desktop (TTY) cannot be combined with XFCE or Hyprland." >&2
    exit 1
fi

if has_desktop none; then
    DEFAULT_SESSION="tty"
else
    if has_desktop xfce; then
        DEFAULT_SESSION="xfce"
    else
        DEFAULT_SESSION="hyprland"
    fi
fi

echo "[*] Selected desktop mode(s): ${SELECTED_DESKTOPS[*]}"
echo "[*] Default session: $DEFAULT_SESSION"

DISPLAY_MANAGER="$(sed -n 's/^DISPLAY_MANAGER://p' "$SELECTION_FILE" | tail -n 1)"
if has_desktop none; then
    case "${DISPLAY_MANAGER:-none}" in
        none|lightdm) ;;
        *)
            echo "[!] [Alcor] No Desktop mode cannot use display manager: $DISPLAY_MANAGER" >&2
            exit 1
            ;;
    esac
    DISPLAY_MANAGER="none"
else
    DISPLAY_MANAGER="${DISPLAY_MANAGER:-lightdm}"
    case "$DISPLAY_MANAGER" in
        lightdm) ;;
        *)
            echo "[!] [Alcor] Unsupported display manager selection: ${DISPLAY_MANAGER:-empty}. LightDM is currently supported." >&2
            exit 1
            ;;
    esac
fi

FIREWALL="$(sed -n 's/^FIREWALL://p' "$SELECTION_FILE")"
FIREWALL="${FIREWALL:-none}"
case "$FIREWALL" in
    none|ufw) ;;
    *)
        echo "[!] [Alcor] Unsupported firewall selection: $FIREWALL" >&2
        exit 1
        ;;
esac

COMMUNITY_HOST_PACKAGES=()
COMMUNITY_ALGOL_PACKAGES=()
COMMUNITY_HOST_CLI_TOOLS=()
COMMUNITY_ALGOL_CLI_TOOLS=()

COMMUNITY_HOST_SELECTION="$(sed -n 's/^COMMUNITY_HOST://p' "$SELECTION_FILE")"
COMMUNITY_ALGOL_SELECTION="$(sed -n 's/^COMMUNITY_ALGOL://p' "$SELECTION_FILE")"

parse_community_packages() {
    local target="$1"
    local raw="$2"
    local package
    local -a parsed=()
    local -A seen=()

    if [[ -z "$raw" ]]; then
        return 0
    fi

    IFS=',' read -r -a parsed <<< "$raw"

    for package in "${parsed[@]}"; do
        case "$package" in
            lightpacket|lightbpf|cza) ;;
            *)
                echo "[!] [Alcor] Unsupported Community package: $package" >&2
                return 1
                ;;
        esac

        if [[ -n "${seen[$package]:-}" ]]; then
            continue
        fi

        seen["$package"]=1

        case "$target:$package" in
            host:lightpacket|host:lightbpf)
                COMMUNITY_HOST_PACKAGES+=("$package")
                ;;
            algol:lightpacket|algol:lightbpf)
                COMMUNITY_ALGOL_PACKAGES+=("$package")
                ;;
            host:cza)
                COMMUNITY_HOST_CLI_TOOLS+=("$package")
                ;;
            algol:cza)
                COMMUNITY_ALGOL_CLI_TOOLS+=("$package")
                ;;
        esac
    done
}

parse_community_packages host "$COMMUNITY_HOST_SELECTION"
parse_community_packages algol "$COMMUNITY_ALGOL_SELECTION"

if [[ "$PROFILE" == "daily" ]] && \
   (( ${#COMMUNITY_ALGOL_PACKAGES[@]} > 0 || ${#COMMUNITY_ALGOL_CLI_TOOLS[@]} > 0 )); then
    echo "[!] [AlcorDaily] Algol Community packages cannot be selected in Daily." >&2
    echo "[!] [AlcorDaily] Choose Host as the installation target." >&2
    exit 1
fi

echo "[*] [Alcor] Community Host Python packages: ${COMMUNITY_HOST_PACKAGES[*]:-none}"
echo "[*] [Alcor] Community Algol Python packages: ${COMMUNITY_ALGOL_PACKAGES[*]:-none}"
echo "[*] [Alcor] Community Host CLI tools: ${COMMUNITY_HOST_CLI_TOOLS[*]:-none}"
echo "[*] [Alcor] Community Algol CLI tools: ${COMMUNITY_ALGOL_CLI_TOOLS[*]:-none}"

DISPLAY_MANAGER_PACKAGES=(zsh)

if ! has_desktop none; then
    DISPLAY_MANAGER_PACKAGES+=(
        "$DISPLAY_MANAGER"
        lightdm-gtk-greeter
        xorg-server
    )
fi

# Algol infrastructure is only required by Pentest/Carma/Expert.
if [[ "$PROFILE" != "daily" ]]; then
    DISPLAY_MANAGER_PACKAGES+=(distrobox podman)
fi

# XFCE
if has_desktop xfce; then
    DISPLAY_MANAGER_PACKAGES+=(
        xfce4-session
        xfce4-panel
        xfdesktop
        xfwm4
        xfce4-settings
    )
fi

# Hyprland
if has_desktop hyprland; then
    DISPLAY_MANAGER_PACKAGES+=(
        hyprland
        xdg-desktop-portal
        xdg-desktop-portal-hyprland
        xdg-desktop-portal-gtk
        xorg-xwayland

        waybar
        kitty
        wofi
        hyprpaper
        hyprlock

        dolphin
        fastfetch
        imagemagick

        networkmanager
        pipewire
        pipewire-audio
        pipewire-alsa
        pipewire-pulse
        wireplumber
        pavucontrol

        brightnessctl
        playerctl

        polkit
        polkit-gnome

        qt5-wayland
        qt6-wayland

        xdg-user-dirs
        noto-fonts
        ttf-nerd-fonts-symbols

        grim
        slurp
        wl-clipboard
    )
fi

if (( ${#COMMUNITY_HOST_PACKAGES[@]} > 0 )); then
    DISPLAY_MANAGER_PACKAGES+=(python python-pip)
fi

if (( ${#COMMUNITY_HOST_CLI_TOOLS[@]} > 0 )); then
    DISPLAY_MANAGER_PACKAGES+=(curl)
fi

if [[ "$FIREWALL" == "ufw" ]]; then
    DISPLAY_MANAGER_PACKAGES+=(ufw)
fi

# ==========================================
# CACHYOS CPU TIER DETECTION
# ==========================================

detect_cachyos_tier() {
    local cpu_vendor=""
    local gcc_target=""
    local hwcaps=""

    cpu_vendor="$(awk -F: '/^vendor_id[[:space:]]*:/ {gsub(/^[[:space:]]+/, "", $2); print $2; exit}' /proc/cpuinfo 2>/dev/null || true)"

    # CachyOS documents GCC native detection for AMD Zen 4/5/6.
    if command -v gcc >/dev/null 2>&1; then
        gcc_target="$(LC_ALL=C gcc -march=native -Q --help=target 2>/dev/null | awk '$1 == "-march=" {print $2; exit}' || true)"
    fi

    case "$gcc_target" in
        znver4|znver5|znver6)
            echo "znver4"
            return 0
            ;;
    esac

    if [[ -x /lib/ld-linux-x86-64.so.2 ]]; then
        hwcaps="$(/lib/ld-linux-x86-64.so.2 --help 2>&1 || true)"
    fi

    # Intel hybrid Core CPUs from Alder Lake onward use v3, not v4.
    if [[ "$cpu_vendor" == "GenuineIntel" ]]; then
        case "$gcc_target" in
            alderlake|raptorlake|raptorlake_s|meteorlake|arrowlake|arrowlake_s|lunarlake|pantherlake|wildcatlake)
                if grep -qF 'x86-64-v3 (supported,' <<< "$hwcaps"; then
                    echo "v3"
                else
                    echo "generic"
                fi
                return 0
                ;;
        esac
    fi

    if grep -qF 'x86-64-v4 (supported,' <<< "$hwcaps"; then
        echo "v4"
    elif grep -qF 'x86-64-v3 (supported,' <<< "$hwcaps"; then
        echo "v3"
    else
        echo "generic"
    fi
}

# ==========================================
# CACHYOS REPOSITORY BOOTSTRAP
# ==========================================


# Ensure the standard Arch multilib repository is enabled in the target.
# This is intentionally idempotent and leaves [multilib-testing] untouched.
ensure_multilib_enabled() {
    local pacman_conf="$TARGET_ROOT/etc/pacman.conf"
    local pacman_tmp="$pacman_conf.alcor-multilib-tmp"

    if [[ ! -f "$pacman_conf" ]]; then
        echo "[!] [Alcor] Cannot enable multilib: $pacman_conf is missing." >&2
        return 1
    fi

    if ! awk '
        BEGIN {
            in_multilib = 0
            found_multilib = 0
            include_written = 0
        }

        /^[[:space:]]*#?[[:space:]]*\[multilib\][[:space:]]*$/ {
            if (!found_multilib) {
                print "[multilib]"
                found_multilib = 1
                in_multilib = 1
            } else {
                # Drop duplicate multilib blocks to avoid pacman duplicate-repo errors.
                in_multilib = 2
            }
            next
        }

        in_multilib == 1 {
            if ($0 ~ /^[[:space:]]*\[/) {
                if (!include_written) {
                    print "Include = /etc/pacman.d/mirrorlist"
                    include_written = 1
                }
                in_multilib = 0
                print
                next
            }

            if ($0 ~ /^[[:space:]]*#?[[:space:]]*Include[[:space:]]*=/) {
                if (!include_written) {
                    print "Include = /etc/pacman.d/mirrorlist"
                    include_written = 1
                }
                next
            }

            print
            next
        }

        in_multilib == 2 {
            # Preserve the next section header, including commented examples.
            if ($0 ~ /^[[:space:]]*#?[[:space:]]*\[[^]]+\][[:space:]]*$/) {
                in_multilib = 0
                if ($0 !~ /^[[:space:]]*#?[[:space:]]*\[multilib\][[:space:]]*$/) {
                    print
                }
            }
            next
        }

        { print }

        END {
            if (in_multilib == 1 && !include_written) {
                print "Include = /etc/pacman.d/mirrorlist"
                include_written = 1
            }
            if (!found_multilib) {
                if (NR > 0) print ""
                print "[multilib]"
                print "Include = /etc/pacman.d/mirrorlist"
            }
        }
    ' "$pacman_conf" > "$pacman_tmp"; then
        rm -f "$pacman_tmp"
        echo "[!] [Alcor] Failed to enable multilib in pacman.conf." >&2
        return 1
    fi

    mv "$pacman_tmp" "$pacman_conf"

    if ! grep -qE '^[[:space:]]*\[multilib\][[:space:]]*$' "$pacman_conf" ||
       ! awk '
           /^\[multilib\][[:space:]]*$/ { in_multilib=1; next }
           in_multilib && /^\[/ { exit }
           in_multilib && /^[[:space:]]*Include[[:space:]]*=[[:space:]]*\/etc\/pacman\.d\/mirrorlist[[:space:]]*$/ { found=1 }
           END { exit !found }
       ' "$pacman_conf"; then
        echo "[!] [Alcor] Multilib configuration validation failed." >&2
        return 1
    fi

    echo "[+] [Alcor] Enabled [multilib] in target pacman.conf."
}

# Remove unselected XFCE components without blocking the installation when
# a shared package is still required by another installed application.
remove_unselected_xfce() {
    if has_desktop xfce; then
        echo "[*] [Alcor] XFCE was selected; keeping its packages."
        return 0
    fi

    local group package selected_package explicitly_selected
    local -a xfce_packages=()
    local -A seen_xfce=()

    for group in xfce4 xfce4-goodies; do
        while IFS= read -r package; do
            [[ -z "$package" ]] && continue
            explicitly_selected=false
            for selected_package in "${SELECTED_PACKAGES[@]}"; do
                if [[ "$selected_package" == "$package" ]]; then
                    explicitly_selected=true
                    break
                fi
            done
            [[ "$explicitly_selected" == true ]] && continue
            if [[ -z "${seen_xfce[$package]:-}" ]]; then
                seen_xfce["$package"]=1
                xfce_packages+=("$package")
            fi
        done < <(
            arch-chroot "$TARGET_ROOT" /usr/bin/pacman -Qqg "$group" 2>/dev/null || true
        )
    done

    for package in xfce4-session xfce4-panel xfdesktop xfwm4 xfce4-settings; do
        explicitly_selected=false
        for selected_package in "${SELECTED_PACKAGES[@]}"; do
            if [[ "$selected_package" == "$package" ]]; then
                explicitly_selected=true
                break
            fi
        done
        [[ "$explicitly_selected" == true ]] && continue
        if arch-chroot "$TARGET_ROOT" /usr/bin/pacman -Qq "$package" >/dev/null 2>&1 &&
           [[ -z "${seen_xfce[$package]:-}" ]]; then
            seen_xfce["$package"]=1
            xfce_packages+=("$package")
        fi
    done

    if (( ${#xfce_packages[@]} == 0 )); then
        echo "[+] [Alcor] No installed XFCE desktop-group packages need removal."
        return 0
    fi

    echo "[*] [Alcor] Safely removing unselected XFCE packages where dependencies allow."
    if ! arch-chroot "$TARGET_ROOT" /usr/bin/bash -s -- "${xfce_packages[@]}" <<'ALCOR_XFCE_REMOVE'
set -u
pending=("$@")
pass=0
while (( ${#pending[@]} > 0 )); do
    pass=$((pass + 1))
    next=()
    removed_this_pass=0
    for package in "${pending[@]}"; do
        if ! /usr/bin/pacman -Qq "$package" >/dev/null 2>&1; then
            continue
        fi
        if /usr/bin/pacman -Rns --noconfirm "$package"; then
            printf '[+] [Alcor] Removed unselected package: %s\n' "$package"
            removed_this_pass=$((removed_this_pass + 1))
        else
            next+=("$package")
        fi
    done
    if (( removed_this_pass == 0 )); then
        if (( ${#next[@]} > 0 )); then
            printf '[!] [Alcor] Keeping XFCE-related packages required by installed software:'
            printf ' %s' "${next[@]}"
            printf '\n'
        fi
        break
    fi
    pending=("${next[@]}")
done
ALCOR_XFCE_REMOVE
    then
        echo "[!] [Alcor] XFCE cleanup command could not be run; keeping remaining packages." >&2
        return 0
    fi

    local session_file session_owner
    for session_file in \
        /usr/share/xsessions/xfce.desktop \
        /usr/share/wayland-sessions/xfce-wayland.desktop; do
        if [[ -e "$TARGET_ROOT$session_file" ]]; then
            session_owner="$(
                arch-chroot "$TARGET_ROOT" /usr/bin/pacman -Qqo "$session_file" 2>/dev/null || true
            )"
            echo "[!] [Alcor] Unselected XFCE session file remains: $session_file (${session_owner:-unowned})."
            echo "[!] [Alcor] Shared dependencies were retained; the selected-session configuration will keep unselected sessions unavailable."
        fi
    done

    echo "[+] [Alcor] XFCE cleanup completed without forced dependency removal."
    return 0
}

# Verify the frontend's PCI scan against the live hardware again, then build
# the package list from a small allowlist. The checkbox is unchecked by
# default; no GPU package is installed unless GPU_INSTALL=yes.
verify_and_build_gpu_package_plan() {
    [[ "$GPU_INSTALL" == "yes" ]] || return 0

    local entry address vendor device pci_path current_vendor current_device
    local lspci_line plan
    local has_intel=false
    local has_amd=false
    local has_supported_nvidia=false
    local -A seen_addresses=()
    local -A seen_packages=()

    GPU_PACKAGES=()

    gpu_add_package() {
        local package="$1"
        if [[ -z "${seen_packages[$package]:-}" ]]; then
            seen_packages["$package"]=1
            GPU_PACKAGES+=("$package")
        fi
    }

    for entry in "${GPU_DEVICE_ITEMS[@]}"; do
        if [[ ! "$entry" =~ ^([[:xdigit:]]{4}:[[:xdigit:]]{2}:[[:xdigit:]]{2}\.[0-7])=([[:xdigit:]]{4}):([[:xdigit:]]{4})$ ]]; then
            echo "[!] [Alcor] Invalid PCI device entry from GPU scan: $entry" >&2
            return 1
        fi

        address="${BASH_REMATCH[1],,}"
        vendor="${BASH_REMATCH[2],,}"
        device="${BASH_REMATCH[3],,}"

        if [[ -n "${seen_addresses[$address]:-}" ]]; then
            continue
        fi
        seen_addresses["$address"]=1

        pci_path="/sys/bus/pci/devices/$address"
        if [[ ! -r "$pci_path/vendor" || ! -r "$pci_path/device" ]]; then
            echo "[!] [Alcor] GPU device disappeared after detection: $address" >&2
            return 1
        fi

        current_vendor="$(<"$pci_path/vendor")"
        current_device="$(<"$pci_path/device")"
        current_vendor="${current_vendor#0x}"
        current_device="${current_device#0x}"
        current_vendor="${current_vendor,,}"
        current_device="${current_device,,}"

        if [[ "$current_vendor" != "$vendor" || "$current_device" != "$device" ]]; then
            echo "[!] [Alcor] GPU PCI identity changed after detection: $address" >&2
            return 1
        fi

        case "$vendor" in
            8086) has_intel=true ;;
            1002) has_amd=true ;;
            10de)
                if ! command -v lspci >/dev/null 2>&1; then
                    echo "[!] [Alcor] lspci is required to validate an NVIDIA GPU generation safely." >&2
                    return 1
                fi
                lspci_line="$(lspci -Dnn 2>/dev/null | awk -v address="$address" '$1 == address { print; exit }')"
                if grep -Eiq \
                    'TU[0-9A-F]{3}[A-Z]?|GA[0-9A-F]{3}[A-Z]?|AD[0-9A-F]{3}[A-Z]?|GB[0-9A-F]{3}[A-Z]?|GTX[[:space:]]*16[0-9]{2}|RTX[[:space:]]*(20|30|40|50)[0-9]{2}|Quadro[[:space:]]+RTX|RTX[[:space:]]+A[0-9]{3,4}|RTX[[:space:]]+PRO' <<< "$lspci_line"; then
                    has_supported_nvidia=true
                fi
                ;;
        esac
    done

    for plan in "${GPU_PLAN_ITEMS[@]}"; do
        case "$plan" in
            intel)
                if [[ "$has_intel" != true ]]; then
                    echo "[!] [Alcor] Frontend requested Intel graphics packages, but no matching Intel GPU is present." >&2
                    return 1
                fi
                gpu_add_package mesa
                gpu_add_package vulkan-intel
                gpu_add_package lib32-mesa
                gpu_add_package lib32-vulkan-intel
                ;;
            amd)
                if [[ "$has_amd" != true ]]; then
                    echo "[!] [Alcor] Frontend requested AMD graphics packages, but no matching AMD GPU is present." >&2
                    return 1
                fi
                gpu_add_package mesa
                gpu_add_package vulkan-radeon
                gpu_add_package lib32-mesa
                gpu_add_package lib32-vulkan-radeon
                ;;
            nvidia_open)
                if [[ "$has_supported_nvidia" != true ]]; then
                    echo "[!] [Alcor] NVIDIA Open DKMS was requested, but a Turing-or-newer NVIDIA GPU could not be confirmed." >&2
                    echo "[!] [Alcor] No NVIDIA driver package will be installed." >&2
                    return 1
                fi
                GPU_NVIDIA_SELECTED=true
                gpu_add_package dkms
                gpu_add_package nvidia-open-dkms
                gpu_add_package nvidia-utils
                gpu_add_package lib32-nvidia-utils

                # DKMS needs headers matching every kernel selected for this install.
                for kernel in "${SELECTED_KERNELS[@]}"; do
                    case "$kernel" in
                        linux) gpu_add_package linux-headers ;;
                        linux-lts) gpu_add_package linux-lts-headers ;;
                        linux-zen) gpu_add_package linux-zen-headers ;;
                        linux-hardened) gpu_add_package linux-hardened-headers ;;
                        linux-cachyos) gpu_add_package linux-cachyos-headers ;;
                        linux-cachyos-bore) gpu_add_package linux-cachyos-bore-headers ;;
                        *)
                            echo "[!] [Alcor] No verified kernel-header mapping exists for $kernel; refusing NVIDIA DKMS installation." >&2
                            return 1
                            ;;
                    esac
                done
                ;;
            *)
                echo "[!] [Alcor] Unsupported GPU driver plan: $plan" >&2
                return 1
                ;;
        esac
    done

    if (( ${#GPU_PACKAGES[@]} == 0 )); then
        echo "[!] [Alcor] GPU installation was selected, but no safe package plan was produced." >&2
        return 1
    fi

    echo "[+] [Alcor] Verified GPU package plan: ${GPU_PACKAGES[*]}"
}

install_selected_gpu_drivers() {
    if [[ "$GPU_INSTALL" != "yes" ]]; then
        echo "[*] [Alcor] Skipping optional GPU driver installation (not selected by the user)."
        return 0
    fi

    verify_and_build_gpu_package_plan

    echo "[*] [Alcor] Installing the user-approved GPU package set into the target."
    if ! arch-chroot "$TARGET_ROOT" /usr/bin/pacman -S --needed --noconfirm \
        "${GPU_PACKAGES[@]}"; then
        echo "[!] [Alcor] GPU package installation failed; refusing to continue with a partial driver setup." >&2
        return 1
    fi

    if [[ "$GPU_NVIDIA_SELECTED" == true ]]; then
        echo "[*] [Alcor] Building NVIDIA Open DKMS modules for installed target kernels."
        local module_dir kernel_release found_kernel=false
        for module_dir in "$TARGET_ROOT"/usr/lib/modules/*; do
            [[ -d "$module_dir/build" ]] || continue
            kernel_release="${module_dir##*/}"
            found_kernel=true

            if ! arch-chroot "$TARGET_ROOT" /usr/bin/dkms autoinstall -k "$kernel_release"; then
                echo "[!] [Alcor] NVIDIA DKMS build failed for kernel $kernel_release." >&2
                return 1
            fi

            if ! arch-chroot "$TARGET_ROOT" /usr/bin/modinfo -k "$kernel_release" nvidia >/dev/null 2>&1; then
                echo "[!] [Alcor] NVIDIA module was not produced for kernel $kernel_release." >&2
                return 1
            fi
            echo "[+] [Alcor] NVIDIA module verified for kernel $kernel_release."
        done

        if [[ "$found_kernel" != true ]]; then
            echo "[!] [Alcor] No kernel build directory was found for the requested NVIDIA DKMS driver." >&2
            return 1
        fi
    fi

    echo "[+] [Alcor] User-approved GPU driver packages installed."
}

# Explicitly enable NVIDIA DRM KMS for Hyprland installations. Recent
# nvidia-utils releases enable modeset by default, but writing the kernel
# parameter makes the intended Wayland configuration explicit and persistent.
# This runs after the Live GRUB defaults have been copied to the target and
# before Calamares' grubcfg job generates the final grub.cfg.
configure_nvidia_hyprland_grub_modeset() {
    if [[ "$GPU_NVIDIA_SELECTED" != true ]] || ! has_desktop hyprland; then
        return 0
    fi

    local grub_default="$TARGET_ROOT/etc/default/grub"
    if [[ ! -f "$grub_default" ]]; then
        echo "[!] [Alcor] NVIDIA + Hyprland was selected, but $grub_default is missing." >&2
        return 1
    fi

    if ! python3 - "$grub_default" <<'PYGRUB'
import os
import re
import sys
import tempfile
from pathlib import Path

path = Path(sys.argv[1])
try:
    original = path.read_text(encoding="utf-8")
except OSError as exc:
    print(f"[!] [Alcor] Could not read GRUB defaults: {exc}", file=sys.stderr)
    raise SystemExit(1)

lines = original.splitlines()
indices = [
    i for i, line in enumerate(lines)
    if re.match(r"^\s*GRUB_CMDLINE_LINUX_DEFAULT\s*=", line)
]

if indices:
    # The last assignment is the effective shell value if a file has duplicates.
    index = indices[-1]
    line = lines[index]
    match = re.match(
        r"^(\s*GRUB_CMDLINE_LINUX_DEFAULT\s*=\s*)([\"'])(.*)\2(\s*(?:#.*)?)$",
        line,
    )
    if not match:
        print(
            "[!] [Alcor] GRUB_CMDLINE_LINUX_DEFAULT has an unsupported format; "
            "refusing to rewrite it automatically.",
            file=sys.stderr,
        )
        raise SystemExit(1)

    prefix, quote, value, suffix = match.groups()
    if "nvidia_drm.modeset=1" not in value.split():
        value = f"{value.rstrip()} nvidia_drm.modeset=1".strip()
        lines[index] = f"{prefix}{quote}{value}{quote}{suffix}"
else:
    if lines and lines[-1].strip():
        lines.append("")
    lines.append('GRUB_CMDLINE_LINUX_DEFAULT="nvidia_drm.modeset=1"')

updated = "\n".join(lines) + ("\n" if original.endswith("\n") or lines else "")
try:
    mode = path.stat().st_mode & 0o777
    fd, temporary = tempfile.mkstemp(prefix=path.name + ".alcor-", dir=str(path.parent))
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        stream.write(updated)
    os.chmod(temporary, mode)
    os.replace(temporary, path)
except OSError as exc:
    try:
        os.unlink(temporary)
    except (OSError, UnboundLocalError):
        pass
    print(f"[!] [Alcor] Could not update GRUB defaults: {exc}", file=sys.stderr)
    raise SystemExit(1)
PYGRUB
    then
        echo "[!] [Alcor] Failed to configure NVIDIA DRM modeset for Hyprland." >&2
        return 1
    fi

    if ! grep -Eq '^[[:space:]]*GRUB_CMDLINE_LINUX_DEFAULT=.*nvidia_drm\.modeset=1' "$grub_default"; then
        echo "[!] [Alcor] NVIDIA DRM modeset parameter was not found after updating GRUB defaults." >&2
        return 1
    fi

    echo "[+] [Alcor] NVIDIA DRM modeset enabled in target GRUB defaults for Hyprland."
}

# Copy all three Plymouth themes into the installed system and select the
# profile theme. The Plymouth package is already installed by Alcor's base
# image, so this function does not install or upgrade any packages.
install_profile_plymouth_theme() {
    local live_root="${ALCOR_LIVE_ROOT:-/}"
    local source_root="$live_root/usr/share/plymouth/themes"
    local repo_theme_root="$SCRIPT_DIR/../airootfs/usr/share/plymouth/themes"
    local target_theme_root="$TARGET_ROOT/usr/share/plymouth/themes"
    local theme

    # When running from the source checkout, use airootfs if the Live path is
    # not populated. In a Calamares Live session, /usr/share is used directly.
    if [[ ! -d "$source_root/alcor" || ! -d "$source_root/Calcor" || ! -d "$source_root/Dalcor" ]]; then
        if [[ -d "$repo_theme_root/alcor" && -d "$repo_theme_root/Calcor" && -d "$repo_theme_root/Dalcor" ]]; then
            source_root="$repo_theme_root"
        fi
    fi

    for theme in alcor Calcor Dalcor; do
        if [[ ! -s "$source_root/$theme/$theme.plymouth" || ! -s "$source_root/$theme/$theme.script" ]]; then
            echo "[!] [Alcor] Plymouth theme is missing or incomplete: $source_root/$theme" >&2
            return 1
        fi
        install -d "$target_theme_root/$theme"
        cp -a "$source_root/$theme/." "$target_theme_root/$theme/"
        echo "[+] [Alcor] Plymouth theme copied: $theme"
    done

    if [[ ! -x "$TARGET_ROOT/usr/bin/plymouth-set-default-theme" ]]; then
        echo "[!] [Alcor] Plymouth is expected to be installed, but /usr/bin/plymouth-set-default-theme is missing in the target." >&2
        return 1
    fi

    if [[ ! -s "$target_theme_root/$PLYMOUTH_THEME/$PLYMOUTH_THEME.plymouth" ]]; then
        echo "[!] [Alcor] Selected Plymouth theme descriptor is missing: $PLYMOUTH_THEME" >&2
        return 1
    fi

    arch-chroot "$TARGET_ROOT" /usr/bin/plymouth-set-default-theme "$PLYMOUTH_THEME"
    echo "[+] [Alcor] Default Plymouth theme selected: $PLYMOUTH_THEME"
}

configure_cachyos_repositories() {
    local tier="$1"
    local base_url="https://mirror.cachyos.org/repo/x86_64/cachyos"
    local pacman_conf="$TARGET_ROOT/etc/pacman.conf"
    local repo_fragment=""
    local pacman_tmp=""
    local arch_list=""
    local CACHYOS_KEY_FINGERPRINT="882DCFE48E2051D48E2562ABF3B607488DB35A47"
    local CACHYOS_KEY_FILE=""
    local CACHYOS_KEY_TARGET=""
    local CACHYOS_IMPORTED_FINGERPRINT=""
    local key_url=""
    local key_downloaded=0
    local -a bootstrap_urls=()
    local -a CACHYOS_KEY_URLS=(
        "https://keys.openpgp.org/vks/v1/by-fingerprint/882DCFE48E2051D48E2562ABF3B607488DB35A47"
        "https://keyserver.ubuntu.com/pks/lookup?op=get&search=0x882DCFE48E2051D48E2562ABF3B607488DB35A47"
        "https://keyserver.ubuntu.com/pks/lookup?op=get&search=0xF3B607488DB35A47"
    )

    # Keep x86_64 first: pacman uses the first Architecture value for
    # the standard $arch variable. CachyOS mirrorlists append _v3/_v4
    # to that value, while pacman accepts packages from both architectures.
    case "$tier" in
        generic)
            arch_list="x86_64"
            ;;
        v3)
            arch_list="x86_64 x86_64_v3"
            ;;
        v4|znver4)
            arch_list="x86_64 x86_64_v4"
            ;;
        *)
            echo "[!] [AlcorCachyOS] Unsupported CachyOS CPU tier: $tier" >&2
            return 1
            ;;
    esac

    if [[ ! -f "$pacman_conf" ]]; then
        echo "[!] [AlcorCachyOS] Target pacman.conf is missing: $pacman_conf" >&2
        return 1
    fi

    if [[ ! -e "$pacman_conf.alcor-backup" ]]; then
        cp -a "$pacman_conf" "$pacman_conf.alcor-backup"
    fi

    # --------------------------------------------------
    # Download the signing key over HTTPS, then verify
    # its complete primary fingerprint before importing.
    # Do not depend on a keyserver connection inside chroot.
    # --------------------------------------------------
    echo "[*] [AlcorCachyOS] Downloading CachyOS signing key over HTTPS."

    if ! command -v gpg >/dev/null 2>&1; then
        echo "[!] [AlcorCachyOS] GPG is unavailable in the Live environment." >&2
        return 1
    fi

    if ! command -v curl >/dev/null 2>&1 && ! command -v wget >/dev/null 2>&1; then
        echo "[!] [AlcorCachyOS] Neither curl nor wget is available in the Live environment." >&2
        return 1
    fi

    CACHYOS_KEY_FILE="$(mktemp /tmp/alcor-cachyos-key.XXXXXX.asc)" || return 1
    CACHYOS_KEY_TARGET="/var/tmp/$(basename "$CACHYOS_KEY_FILE")"

    for key_url in "${CACHYOS_KEY_URLS[@]}"; do
        echo "[*] [AlcorCachyOS] Trying verified HTTPS key source: ${key_url%%\?*}"
        : > "$CACHYOS_KEY_FILE"

        if command -v curl >/dev/null 2>&1; then
            if ! curl --fail --silent --show-error --location \
                --retry 2 --retry-all-errors --connect-timeout 15 --max-time 120 \
                "$key_url" -o "$CACHYOS_KEY_FILE"; then
                echo "[!] [AlcorCachyOS] HTTPS download failed; trying the next source." >&2
                continue
            fi
        else
            if ! wget --https-only --timeout=30 --tries=2 \
                -O "$CACHYOS_KEY_FILE" "$key_url"; then
                echo "[!] [AlcorCachyOS] HTTPS download failed; trying the next source." >&2
                continue
            fi
        fi

        if [[ ! -s "$CACHYOS_KEY_FILE" ]]; then
            echo "[!] [AlcorCachyOS] HTTPS source returned an empty key file." >&2
            continue
        fi

        # First fpr record belongs to the primary key (not a subkey).
        CACHYOS_IMPORTED_FINGERPRINT="$(
            gpg --batch --show-keys --with-colons "$CACHYOS_KEY_FILE" 2>/dev/null \
                | awk -F: '$1 == "fpr" { print toupper($10); exit }' || true
        )"

        if [[ "$CACHYOS_IMPORTED_FINGERPRINT" == "$CACHYOS_KEY_FINGERPRINT" ]]; then
            key_downloaded=1
            break
        fi

        echo "[!] [AlcorCachyOS] Key fingerprint mismatch; refusing this source and trying the next." >&2
        echo "[!] [AlcorCachyOS] Received fingerprint: ${CACHYOS_IMPORTED_FINGERPRINT:-unreadable}" >&2
    done

    if (( key_downloaded == 0 )); then
        rm -f "$CACHYOS_KEY_FILE"
        echo "[!] [AlcorCachyOS] Could not obtain the CachyOS key with the expected primary fingerprint." >&2
        echo "[!] [AlcorCachyOS] Expected fingerprint: $CACHYOS_KEY_FINGERPRINT" >&2
        return 1
    fi

    echo "[+] [AlcorCachyOS] CachyOS primary fingerprint verified: $CACHYOS_KEY_FINGERPRINT"

    if ! install -D -m 0644 "$CACHYOS_KEY_FILE" "$TARGET_ROOT$CACHYOS_KEY_TARGET"; then
        rm -f "$CACHYOS_KEY_FILE"
        echo "[!] [AlcorCachyOS] Could not stage the verified key inside the target root." >&2
        return 1
    fi

    echo "[*] [AlcorCachyOS] Importing verified CachyOS key into target pacman keyring."
    if ! arch-chroot "$TARGET_ROOT" /usr/bin/pacman-key --add "$CACHYOS_KEY_TARGET"; then
        rm -f "$CACHYOS_KEY_FILE" "$TARGET_ROOT$CACHYOS_KEY_TARGET"
        echo "[!] [AlcorCachyOS] pacman-key could not import the verified CachyOS key." >&2
        return 1
    fi

    if ! arch-chroot "$TARGET_ROOT" /usr/bin/pacman-key --lsign-key "$CACHYOS_KEY_FINGERPRINT"; then
        rm -f "$CACHYOS_KEY_FILE" "$TARGET_ROOT$CACHYOS_KEY_TARGET"
        echo "[!] [AlcorCachyOS] Could not locally sign the CachyOS key." >&2
        return 1
    fi

    rm -f "$CACHYOS_KEY_FILE" "$TARGET_ROOT$CACHYOS_KEY_TARGET"
    echo "[+] [AlcorCachyOS] CachyOS signing key imported and locally signed."

    # These package versions are the versions in CachyOS's manual setup
    # instructions. Keep stock Arch pacman; do not install CachyOS pacman.
    bootstrap_urls+=(
        "$base_url/cachyos-keyring-20240331-1-any.pkg.tar.zst"
        "$base_url/cachyos-mirrorlist-27-1-any.pkg.tar.zst"
    )

    case "$tier" in
        v3)
            bootstrap_urls+=("$base_url/cachyos-v3-mirrorlist-27-1-any.pkg.tar.zst")
            ;;
        v4|znver4)
            bootstrap_urls+=("$base_url/cachyos-v4-mirrorlist-27-1-any.pkg.tar.zst")
            ;;
    esac

    echo "[*] [AlcorCachyOS] Installing CachyOS keyring and selected mirrorlists (keeping stock Arch pacman)."
    if ! arch-chroot "$TARGET_ROOT" /usr/bin/pacman -U --noconfirm "${bootstrap_urls[@]}"; then
        echo "[!] [AlcorCachyOS] CachyOS keyring/mirrorlist bootstrap package installation failed." >&2
        return 1
    fi

    repo_fragment="$(mktemp /tmp/alcor-cachyos-repos.XXXXXX)"
    pacman_tmp="$pacman_conf.alcor-tmp"

    case "$tier" in
        znver4)
            cat > "$repo_fragment" <<'REPOS'
[cachyos-znver4]
Include = /etc/pacman.d/cachyos-v4-mirrorlist

[cachyos-core-znver4]
Include = /etc/pacman.d/cachyos-v4-mirrorlist

[cachyos-extra-znver4]
Include = /etc/pacman.d/cachyos-v4-mirrorlist

[cachyos]
Include = /etc/pacman.d/cachyos-mirrorlist
REPOS
            ;;
        v4)
            cat > "$repo_fragment" <<'REPOS'
[cachyos-v4]
Include = /etc/pacman.d/cachyos-v4-mirrorlist

[cachyos-core-v4]
Include = /etc/pacman.d/cachyos-v4-mirrorlist

[cachyos-extra-v4]
Include = /etc/pacman.d/cachyos-v4-mirrorlist

[cachyos]
Include = /etc/pacman.d/cachyos-mirrorlist
REPOS
            ;;
        v3)
            cat > "$repo_fragment" <<'REPOS'
[cachyos-v3]
Include = /etc/pacman.d/cachyos-v3-mirrorlist

[cachyos-core-v3]
Include = /etc/pacman.d/cachyos-v3-mirrorlist

[cachyos-extra-v3]
Include = /etc/pacman.d/cachyos-v3-mirrorlist

[cachyos]
Include = /etc/pacman.d/cachyos-mirrorlist
REPOS
            ;;
        generic)
            cat > "$repo_fragment" <<'REPOS'
[cachyos]
Include = /etc/pacman.d/cachyos-mirrorlist
REPOS
            ;;
    esac

    # Architecture is mandatory for CachyOS mirrorlists: their URLs contain
    # $arch_v3/$arch_v4. Pacman expands these as $arch plus the suffix, so
    # x86_64 must be first. The second value permits optimized CachyOS packages
    # while retaining compatibility with ordinary Arch x86_64 packages.
    # Also protect the stock Arch pacman from the CachyOS pacman fork.
    if ! awk -v arch_list="$arch_list" '
        BEGIN {
            in_options=0
            found_options=0
            architecture_written=0
            ignore_written=0
        }
        /^\[options\][[:space:]]*$/ {
            print
            in_options=1
            found_options=1
            next
        }
        in_options && /^\[/ {
            if (!architecture_written) {
                print "Architecture = " arch_list
                architecture_written=1
            }
            if (!ignore_written) print "IgnorePkg = pacman"
            in_options=0
        }
        in_options && /^[[:space:]]*Architecture[[:space:]]*=/ {
            if (!architecture_written) {
                print "Architecture = " arch_list
                architecture_written=1
            }
            next
        }
        in_options && /^[[:space:]]*IgnorePkg[[:space:]]*=/ {
            line=$0
            if (line !~ /(^|[[:space:]])pacman([[:space:]]|$)/) line=line " pacman"
            print line
            ignore_written=1
            next
        }
        { print }
        END {
            if (in_options) {
                if (!architecture_written) print "Architecture = " arch_list
                if (!ignore_written) print "IgnorePkg = pacman"
            }
            if (!found_options) exit 42
        }
    ' "$pacman_conf" > "$pacman_tmp"; then
        rm -f "$repo_fragment" "$pacman_tmp"
        echo "[!] [AlcorCachyOS] Could not update pacman.conf [options] section." >&2
        return 1
    fi

    mv "$pacman_tmp" "$pacman_conf"
    pacman_tmp="$pacman_conf.alcor-repos-tmp"

    if ! awk -v fragment="$repo_fragment" '
        function emit_fragment(line) {
            while ((getline line < fragment) > 0) print line
            close(fragment)
            print ""
            inserted=1
        }
        /^\[cachyos[^]]*\][[:space:]]*$/ {
            skip=1
            next
        }
        /^\[/ {
            if (!inserted && $0 ~ /^\[core\][[:space:]]*$/) emit_fragment()
            skip=0
        }
        !skip { print }
        END {
            if (!inserted) emit_fragment()
        }
    ' "$pacman_conf" > "$pacman_tmp"; then
        rm -f "$repo_fragment" "$pacman_tmp"
        echo "[!] [AlcorCachyOS] Could not insert CachyOS repositories into pacman.conf." >&2
        return 1
    fi

    rm -f "$repo_fragment"
    mv "$pacman_tmp" "$pacman_conf"

    echo "[+] [AlcorCachyOS] CachyOS repositories configured for $tier."
    echo "[+] [AlcorCachyOS] Stock Arch pacman protected with IgnorePkg."
}

# Replace a pre-existing PulseAudio server before installing PipeWire's
# PulseAudio-compatible server. Pacman --noconfirm deliberately answers "no"
# to destructive conflict-removal questions, so this transition must be an
# explicit, separately checked transaction.
prepare_pipewire_pulse_transition() {
    local package
    local -a legacy_audio_packages=()

    for package in pulseaudio-bluetooth pulseaudio-alsa pulseaudio; do
        if arch-chroot "$TARGET_ROOT" /usr/bin/pacman -Qq "$package" \
            >/dev/null 2>&1; then
            legacy_audio_packages+=("$package")
        fi
    done

    if (( ${#legacy_audio_packages[@]} == 0 )); then
        echo "[*] [Alcor] No legacy PulseAudio packages need replacement."
        return 0
    fi

    echo "[*] [Alcor] Replacing legacy PulseAudio stack with PipeWire: ${legacy_audio_packages[*]}"
    if ! arch-chroot "$TARGET_ROOT" /usr/bin/pacman -R --noconfirm \
        "${legacy_audio_packages[@]}"; then
        echo "[!] [Alcor] Could not safely remove the legacy PulseAudio packages." >&2
        echo "[!] [Alcor] Pacman reported dependent packages; refusing to force-remove them." >&2
        return 1
    fi

    echo "[+] [Alcor] Legacy PulseAudio packages removed; PipeWire can now be installed cleanly."
}

if [[ "$TARGET_ROOT" != "/" ]]; then
    if ! command -v arch-chroot >/dev/null 2>&1; then
        echo "[!] [Alcor] arch-chroot is required to install the kernel during Calamares." >&2
        exit 1
    fi

    KERNEL_SUPPORT_PACKAGES=()
    if arch-chroot "$TARGET_ROOT" /usr/bin/pacman -Qq | /usr/bin/awk '/-dkms$/ { found=1 } END { exit !found }'; then
        echo "[*] [Alcor] Installed DKMS modules detected; selecting matching kernel headers."
        for kernel in "${SELECTED_KERNELS[@]}"; do
            case "$kernel" in
                linux) KERNEL_SUPPORT_PACKAGES+=(linux-headers) ;;
                linux-lts) KERNEL_SUPPORT_PACKAGES+=(linux-lts-headers) ;;
                linux-zen) KERNEL_SUPPORT_PACKAGES+=(linux-zen-headers) ;;
                linux-hardened) KERNEL_SUPPORT_PACKAGES+=(linux-hardened-headers) ;;
                linux-cachyos) KERNEL_SUPPORT_PACKAGES+=(linux-cachyos-headers) ;;
                linux-cachyos-bore) KERNEL_SUPPORT_PACKAGES+=(linux-cachyos-bore-headers) ;;
                *)
                    echo "[!] [Alcor] No kernel-header mapping is defined for DKMS kernel: $kernel" >&2
                    exit 1
                    ;;
            esac
        done
        if (( ${#KERNEL_SUPPORT_PACKAGES[@]} > 0 )); then
            echo "[+] [Alcor] Matching DKMS headers: ${KERNEL_SUPPORT_PACKAGES[*]}"
        fi
    else
        echo "[*] [Alcor] No installed DKMS module package detected; extra kernel headers are not required."
    fi

    normalize_mkinitcpio_presets() {
        rm -f "$TARGET_ROOT/etc/mkinitcpio.conf.d/archiso.conf"
        if [[ -d "$TARGET_ROOT/etc/mkinitcpio.conf.d" ]]; then
            find "$TARGET_ROOT/etc/mkinitcpio.conf.d" -maxdepth 1 \
                -type f -iname '*archiso*' -delete
        fi
        if [[ -f "$TARGET_ROOT/etc/mkinitcpio.conf" ]]; then
            sed -i '/archiso/d' "$TARGET_ROOT/etc/mkinitcpio.conf"
        fi
        if [[ -d "$TARGET_ROOT/etc/mkinitcpio.d" ]]; then
            find "$TARGET_ROOT/etc/mkinitcpio.d" -maxdepth 1 \
                -type f -name '*.preset' -delete
        else
            install -d "$TARGET_ROOT/etc/mkinitcpio.d"
        fi
    }

    echo "[*] [Alcor] Removing Live ArchISO mkinitcpio presets before kernel install."
    normalize_mkinitcpio_presets
    echo "[*] [Alcor] Initializing the target pacman keyring."
    arch-chroot "$TARGET_ROOT" /usr/bin/bash -c '
        install -d -m 700 /etc/pacman.d/gnupg
        /usr/bin/pacman-key --init
        /usr/bin/pacman-key --populate archlinux
    '

    # Only perform this migration when the selected desktop package set asks
    # for pipewire-pulse (currently the Hyprland stack).
    if [[ " ${DISPLAY_MANAGER_PACKAGES[*]} " == *" pipewire-pulse "* ]]; then
        prepare_pipewire_pulse_transition
    fi

    if [[ "$PROFILE" == "daily" || "$PROFILE" == "carma" || "$NEEDS_CACHYOS_REPO" == true ]]; then
        # ---------------------------------------------------
        # CACHYOS HOST REPOSITORY SETUP
        # Daily and Carma always use CachyOS. Expert uses it only
        # when the user selects a CachyOS kernel package.
        # ---------------------------------------------------
        CACHYOS_TIER="$(detect_cachyos_tier)"
        echo "[*] [AlcorCachyOS] Detected CPU tier: $CACHYOS_TIER"

        configure_cachyos_repositories "$CACHYOS_TIER"
        ensure_multilib_enabled

        echo "[*] [AlcorCachyOS] Refreshing CachyOS and Arch repositories."
        arch-chroot "$TARGET_ROOT" /usr/bin/pacman -Syy --noconfirm

        echo "[*] [AlcorCachyOS] Reinstalling installed native packages from the selected repositories."
        arch-chroot "$TARGET_ROOT" /usr/bin/bash -Eeuo pipefail -c '
            /usr/bin/pacman -Qqn | /usr/bin/grep -vx pacman | /usr/bin/pacman -S --needed --noconfirm -
        '

        echo "[*] [AlcorCachyOS] Performing full system upgrade."
        arch-chroot "$TARGET_ROOT" /usr/bin/pacman -Syu --noconfirm

        if [[ "$PROFILE" == "daily" ]]; then
            if has_desktop none; then
                echo "[*] [AlcorDaily] Installing fixed BORE kernel and selected Host packages for TTY-only mode."
            else
                echo "[*] [AlcorDaily] Installing fixed BORE kernel, desktop and selected Host packages."
            fi
            arch-chroot "$TARGET_ROOT" /usr/bin/pacman -S --needed --noconfirm \
                linux-cachyos-bore \
                linux-cachyos-bore-headers \
                "${KERNEL_SUPPORT_PACKAGES[@]}" \
                "${DISPLAY_MANAGER_PACKAGES[@]}" \
                "${SELECTED_PACKAGES[@]}"

            if ! arch-chroot "$TARGET_ROOT" /usr/bin/pacman -Q linux-cachyos-bore >/dev/null 2>&1; then
                echo "[!] [AlcorDaily] CachyOS BORE kernel package was not installed successfully." >&2
                exit 1
            fi
            echo "[+] [AlcorDaily] CachyOS BORE kernel and Host packages installed."
        else
            # Carma defers package selection to first boot so the Alcor Router
            # can send security tools to Algol and ordinary applications to Host.
            # Expert reaches this branch only when a CachyOS kernel was selected.
            if [[ "$PROFILE" == "carma" ]]; then
                if has_desktop none; then
                    echo "[*] [AlcorCarma] Installing selected Host kernel and container infrastructure for TTY-only mode: $KERNELS"
                else
                    echo "[*] [AlcorCarma] Installing selected Host kernel and desktop/container infrastructure: $KERNELS"
                fi
            else
                echo "[*] [AlcorExpert] Installing selected CachyOS kernel package(s): $KERNELS"
            fi
            arch-chroot "$TARGET_ROOT" /usr/bin/pacman -S --needed --noconfirm \
                "${SELECTED_KERNELS[@]}" \
                "${KERNEL_SUPPORT_PACKAGES[@]}" \
                "${DISPLAY_MANAGER_PACKAGES[@]}"

            for kernel in "${SELECTED_KERNELS[@]}"; do
                if ! arch-chroot "$TARGET_ROOT" /usr/bin/pacman -Q "$kernel" >/dev/null 2>&1; then
                    echo "[!] [Alcor] Selected kernel was not installed successfully: $kernel" >&2
                    exit 1
                fi
            done
            if [[ "$PROFILE" == "carma" ]]; then
                echo "[+] [AlcorCarma] CachyOS Host, selected kernel, and Algol prerequisites installed."
            else
                echo "[+] [AlcorExpert] Selected CachyOS kernel package(s) installed."
            fi
        fi
    else
        # Pentest and Expert with standard Arch kernels keep the Arch repository layout.
        ensure_multilib_enabled

        echo "[*] [Alcor] Installing selected host kernels into target: $KERNELS"
        arch-chroot "$TARGET_ROOT" /usr/bin/pacman -Sy --needed --noconfirm --noscriptlet \
            "${SELECTED_KERNELS[@]}" "${KERNEL_SUPPORT_PACKAGES[@]}"

        if has_desktop none; then
            echo "[*] [Alcor] Installing base CLI packages for TTY-only mode."
        else
            echo "[*] [Alcor] Installing selected display manager into target: $DISPLAY_MANAGER"
        fi
        arch-chroot "$TARGET_ROOT" /usr/bin/pacman -S --needed --noconfirm \
            "${DISPLAY_MANAGER_PACKAGES[@]}"
    fi

    # The Live image may contain XFCE even when only Hyprland was selected.
    # Remove the unselected desktop after package migration/installation.
    remove_unselected_xfce
    if has_desktop none; then
        remove_display_managers_for_tty
    fi

    # GPU detection is performed in the frontend; package installation is
    # performed here only after the user checks "Install recommended driver(s)".
    install_selected_gpu_drivers

    if (( ${#COMMUNITY_HOST_PACKAGES[@]} > 0 )); then
        echo "[*] [Alcor] Installing Community Python libraries on Host..."
        arch-chroot "$TARGET_ROOT" /usr/bin/python -m pip install \
            --disable-pip-version-check \
            --no-cache-dir \
            --only-binary=:all: \
            --break-system-packages \
            --prefix=/usr/local \
            "${COMMUNITY_HOST_PACKAGES[@]}"

        echo "[*] [Alcor] Registering the Host /usr/local Python package directory..."
        HOST_SYSTEM_SITE="$(arch-chroot "$TARGET_ROOT" /usr/bin/python -c \
            'import sysconfig; print(sysconfig.get_path("purelib"))')"
        HOST_LOCAL_SITE="$(arch-chroot "$TARGET_ROOT" /usr/bin/python -c \
            'import sysconfig; print(sysconfig.get_path("purelib", vars={"base": "/usr/local", "platbase": "/usr/local"}))')"

        if [[ -z "$HOST_SYSTEM_SITE" || -z "$HOST_LOCAL_SITE" || \
              "$HOST_SYSTEM_SITE" != /* || "$HOST_LOCAL_SITE" != /usr/local/lib/* || \
              ! -d "$TARGET_ROOT$HOST_LOCAL_SITE" ]]; then
            echo "[!] [Alcor] Could not determine or locate the Host Python package directories." >&2
            exit 1
        fi

        install -d "$TARGET_ROOT$HOST_SYSTEM_SITE"
        printf '%s\n' "$HOST_LOCAL_SITE" \
            > "$TARGET_ROOT$HOST_SYSTEM_SITE/alcor-local-prefix.pth"
        chmod 0644 "$TARGET_ROOT$HOST_SYSTEM_SITE/alcor-local-prefix.pth"

        echo "[*] [Alcor] Verifying Host Community Python distributions..."
        if ! arch-chroot "$TARGET_ROOT" /usr/bin/python -c '
import importlib.metadata as metadata
import sys

failed = False
for distribution in sys.argv[1:]:
    try:
        version = metadata.version(distribution)
    except metadata.PackageNotFoundError:
        print(f"[!] [Alcor] Host Python distribution not visible: {distribution}", file=sys.stderr)
        failed = True
    else:
        print(f"[+] [Alcor] Verified Host {distribution}=={version}")

raise SystemExit(1 if failed else 0)
' "${COMMUNITY_HOST_PACKAGES[@]}"; then
            echo "[!] [Alcor] Host Community library verification failed after registering /usr/local." >&2
            exit 1
        fi

        echo "[+] [Alcor] Host Community libraries installed and visible to Python."
    fi

    if (( ${#COMMUNITY_HOST_CLI_TOOLS[@]} > 0 )); then
        for community_tool in "${COMMUNITY_HOST_CLI_TOOLS[@]}"; do
            case "$community_tool" in
                cza)
                    echo "[*] [Alcor] Preparing CZA installer for the installed Host target."
                    cza_live_installer="$(mktemp /tmp/alcor-cza-installer.XXXXXX)"
                    if ! curl --fail --silent --show-error --location \
                        --connect-timeout 10 --max-time 120 \
                        "https://gitlab.com/ranonimolan/cza/-/raw/main/install.sh" \
                        -o "$cza_live_installer"; then
                        rm -f "$cza_live_installer"
                        echo "[!] [Alcor] Could not download the CZA upstream installer." >&2
                        exit 1
                    fi
                    if ! bash -n "$cza_live_installer"; then
                        rm -f "$cza_live_installer"
                        echo "[!] [Alcor] Downloaded CZA installer failed shell syntax validation." >&2
                        exit 1
                    fi
                    echo "[!] [Alcor] Executing the reviewed-by-user CZA installer in Host with --global."
                    # Feed the reviewed installer over stdin. Do not stage it under
                    # TARGET_ROOT/tmp because arch-chroot may expose another /tmp.
                    if ! arch-chroot "$TARGET_ROOT" /usr/bin/bash -s -- --global < "$cza_live_installer"; then
                        rm -f "$cza_live_installer"
                        echo "[!] [Alcor] CZA installation failed in the Host target." >&2
                        exit 1
                    fi
                    rm -f "$cza_live_installer"
                    if ! arch-chroot "$TARGET_ROOT" /usr/bin/bash -c 'command -v cza >/dev/null'; then
                        echo "[!] [Alcor] CZA installer completed but the cza command was not found in Host." >&2
                        exit 1
                    fi
                    echo "[+] [Alcor] CZA installed system-wide in Host."
                    ;;
                *)
                    echo "[!] [Alcor] Unsupported Host Community CLI tool: $community_tool" >&2
                    exit 1
                    ;;
            esac
        done
    fi

    if [[ "$FIREWALL" == "ufw" ]]; then
        UFW_CONFIG="$TARGET_ROOT/etc/ufw/ufw.conf"
        UFW_DEFAULTS="$TARGET_ROOT/etc/default/ufw"
        UFW_SERVICE="$TARGET_ROOT/usr/lib/systemd/system/ufw.service"
        if [[ ! -f "$UFW_CONFIG" || ! -f "$UFW_DEFAULTS" || ! -f "$UFW_SERVICE" ]]; then
            echo "[!] [Alcor] UFW package did not install its expected config and service files." >&2
            exit 1
        fi
        for policy in DEFAULT_INPUT_POLICY DEFAULT_OUTPUT_POLICY DEFAULT_FORWARD_POLICY; do
            if ! grep -qE "^[[:space:]]*$policy=" "$UFW_DEFAULTS"; then
                echo "[!] [Alcor] UFW policy setting is missing: $policy" >&2
                exit 1
            fi
        done
        if ! grep -qE '^[[:space:]]*ENABLED=' "$UFW_CONFIG"; then
            echo "[!] [Alcor] UFW ENABLED setting is missing." >&2
            exit 1
        fi
        sed -i -E \
            -e 's/^[[:space:]]*DEFAULT_INPUT_POLICY=.*/DEFAULT_INPUT_POLICY="DROP"/' \
            -e 's/^[[:space:]]*DEFAULT_OUTPUT_POLICY=.*/DEFAULT_OUTPUT_POLICY="ACCEPT"/' \
            -e 's/^[[:space:]]*DEFAULT_FORWARD_POLICY=.*/DEFAULT_FORWARD_POLICY="DROP"/' \
            "$UFW_DEFAULTS"
        sed -i -E 's/^[[:space:]]*ENABLED=.*/ENABLED=yes/' "$UFW_CONFIG"
        if ! systemctl --root="$TARGET_ROOT" enable ufw.service; then
            echo "[!] [Alcor] Failed to enable ufw.service in the target." >&2
            exit 1
        fi
        echo "[+] [Alcor] UFW enabled: incoming denied, outgoing allowed."
    fi

    if has_desktop none; then
        for manager in lightdm sddm gdm; do
            if [[ -f "$TARGET_ROOT/usr/lib/systemd/system/$manager.service" || \
                  -f "$TARGET_ROOT/etc/systemd/system/$manager.service" ]]; then
                if ! systemctl --root="$TARGET_ROOT" disable "$manager.service"; then
                    echo "[!] [Alcor] Failed to disable display manager in TTY-only mode: $manager.service" >&2
                    exit 1
                fi
            fi
            rm -f "$TARGET_ROOT/etc/systemd/system/graphical.target.wants/$manager.service"
        done
        rm -f "$TARGET_ROOT/etc/systemd/system/display-manager.service"

        if ! systemctl --root="$TARGET_ROOT" set-default multi-user.target; then
            echo "[!] [Alcor] Failed to set multi-user.target for TTY-only mode." >&2
            exit 1
        fi

        if [[ ! -f "$TARGET_ROOT/usr/lib/systemd/system/getty@.service" && \
              ! -f "$TARGET_ROOT/lib/systemd/system/getty@.service" ]]; then
            echo "[!] [Alcor] The system getty template is missing; cannot guarantee a TTY login." >&2
            exit 1
        fi
        if ! systemctl --root="$TARGET_ROOT" enable getty@tty1.service; then
            echo "[!] [Alcor] Failed to enable getty@tty1.service for TTY-only mode." >&2
            exit 1
        fi

        if [[ "$(basename "$(readlink "$TARGET_ROOT/etc/systemd/system/default.target")")" != "multi-user.target" ]]; then
            echo "[!] [Alcor] Installed system default target is not multi-user.target." >&2
            exit 1
        fi
        if [[ ! -L "$TARGET_ROOT/etc/systemd/system/getty.target.wants/getty@tty1.service" && \
              ! -L "$TARGET_ROOT/etc/systemd/system/multi-user.target.wants/getty@tty1.service" ]]; then
            echo "[!] [Alcor] getty@tty1.service is not enabled in the installed system." >&2
            exit 1
        fi
        echo "[+] [Alcor] TTY-only boot configured: multi-user.target with getty@tty1.service; no display manager enabled."
    else
    if [[ ! -f "$TARGET_ROOT/usr/lib/systemd/system/$DISPLAY_MANAGER.service" ]]; then
        echo "[!] [Alcor] Display manager service was not installed: $DISPLAY_MANAGER.service" >&2
        exit 1
    fi

    for other_manager in lightdm sddm gdm; do
        if [[ "$other_manager" != "$DISPLAY_MANAGER" ]] && {
            [[ -f "$TARGET_ROOT/usr/lib/systemd/system/$other_manager.service" ]] ||
            [[ -f "$TARGET_ROOT/etc/systemd/system/$other_manager.service" ]]
        }; then
            if ! systemctl --root="$TARGET_ROOT" disable "$other_manager.service"; then
                echo "[!] [Alcor] Failed to disable conflicting display manager: $other_manager.service" >&2
                exit 1
            fi
        fi
    done

    if ! systemctl --root="$TARGET_ROOT" enable "$DISPLAY_MANAGER.service"; then
        echo "[!] [Alcor] Failed to enable $DISPLAY_MANAGER.service in the target." >&2
        exit 1
    fi

    if [[ "$DISPLAY_MANAGER" == "lightdm" ]]; then
        if [[ ! -x "$TARGET_ROOT/etc/lightdm/Xsession" ]]; then
            echo "[!] [Alcor] LightDM Xsession wrapper is missing or not executable: $TARGET_ROOT/etc/lightdm/Xsession" >&2
            exit 1
        fi

        if [[ ! -f "$TARGET_ROOT/usr/share/xgreeters/lightdm-gtk-greeter.desktop" ]]; then
            echo "[!] [Alcor] LightDM GTK greeter desktop file is missing." >&2
            exit 1
        fi

        if has_desktop xfce; then
            if [[ ! -f "$TARGET_ROOT/usr/share/xsessions/xfce.desktop" ]]; then
                echo "[!] [Alcor] Selected XFCE session file is missing." >&2
                exit 1
            fi
        fi

        if has_desktop hyprland; then
            if [[ ! -f "$TARGET_ROOT/usr/share/wayland-sessions/hyprland.desktop" ]]; then
                echo "[!] [Alcor] Selected Hyprland session file is missing." >&2
                exit 1
            fi
        fi

        LIGHTDM_CONFIG="$TARGET_ROOT/etc/lightdm/lightdm.conf"
        install -d "$TARGET_ROOT/etc/lightdm"
        if [[ -f "$LIGHTDM_CONFIG" ]]; then
            cp -an "$LIGHTDM_CONFIG" "$LIGHTDM_CONFIG.alcor-backup"
        else
            : > "$LIGHTDM_CONFIG"
        fi

        awk '
            /^\[LightDM\][[:space:]]*$/ || /^\[Seat:\*\][[:space:]]*$/ {
                skip=1
                next
            }
            /^\[/ { skip=0 }
            !skip { print }
        ' "$LIGHTDM_CONFIG" > "$LIGHTDM_CONFIG.alcor-tmp"

        {
            printf '\n[LightDM]\n'
            # Only expose session types that were selected in the installer.
            # LightDM otherwise discovers XFCE from a base image even when the
            # user selected only Hyprland.
            SESSION_DIRS="/usr/share/lightdm/sessions"
            if has_desktop xfce; then
                SESSION_DIRS+=":/usr/share/xsessions"
            fi
            if has_desktop hyprland; then
                SESSION_DIRS+=":/usr/share/wayland-sessions"
            fi
            printf 'sessions-directory=%s\n' "$SESSION_DIRS"
            printf '\n[Seat:*]\n'
            printf 'session-wrapper=/etc/lightdm/Xsession\n'
            printf 'greeter-session=lightdm-gtk-greeter\n'
            printf 'user-session=%s\n' "$DEFAULT_SESSION"
        } >> "$LIGHTDM_CONFIG.alcor-tmp"

        mv "$LIGHTDM_CONFIG.alcor-tmp" "$LIGHTDM_CONFIG"
        echo "[+] [Alcor] LightDM configured with default session: $DEFAULT_SESSION"
    fi

    if ! systemctl --root="$TARGET_ROOT" set-default graphical.target; then
        echo "[!] [Alcor] Failed to set graphical.target as the default target." >&2
        exit 1
    fi
    install -d "$TARGET_ROOT/etc/systemd/system/graphical.target.wants"
    ln -sfn "/usr/lib/systemd/system/$DISPLAY_MANAGER.service" \
        "$TARGET_ROOT/etc/systemd/system/graphical.target.wants/$DISPLAY_MANAGER.service"
    ln -sfn "/usr/lib/systemd/system/$DISPLAY_MANAGER.service" \
        "$TARGET_ROOT/etc/systemd/system/display-manager.service"
    ln -sfn /usr/lib/systemd/system/graphical.target \
        "$TARGET_ROOT/etc/systemd/system/default.target"

    if [[ "$(basename "$(readlink "$TARGET_ROOT/etc/systemd/system/default.target")")" != "graphical.target" ]]; then
        echo "[!] [Alcor] Installed system default target is not graphical.target." >&2
        exit 1
    fi
    if [[ ! -L "$TARGET_ROOT/etc/systemd/system/graphical.target.wants/$DISPLAY_MANAGER.service" || \
          ! -L "$TARGET_ROOT/etc/systemd/system/display-manager.service" ]]; then
        echo "[!] [Alcor] Display manager is not linked to the installed graphical boot target." >&2
        exit 1
    fi
    echo "[+] [Alcor] $DISPLAY_MANAGER is linked to graphical.target and display-manager.service."
    fi

    copy_live_grub_configuration
    # copy_live_grub_configuration may replace the target defaults, so apply
    # NVIDIA/Hyprland's explicit DRM modeset parameter only after that copy.
    configure_nvidia_hyprland_grub_modeset

    # Copy all profile themes and set the selected default before mkinitcpio.
    install_profile_plymouth_theme

    for kernel in "${SELECTED_KERNELS[@]}"; do
        cat > "$TARGET_ROOT/etc/mkinitcpio.d/$kernel.preset" <<PRESET
ALL_config="/etc/mkinitcpio.conf"
ALL_kver="/boot/vmlinuz-$kernel"

PRESETS=('default' 'fallback')

default_image="/boot/initramfs-$kernel.img"
fallback_image="/boot/initramfs-$kernel-fallback.img"
PRESET
    done

    if [[ -f "$TARGET_ROOT/etc/mkinitcpio.conf" ]]; then
        
    # ==========================================
    # PLYMOUTH INITRAMFS CONFIGURATION
    # ==========================================

    MKINITCPIO_CONF="$TARGET_ROOT/etc/mkinitcpio.conf"
    PLYMOUTH_HOOK="$TARGET_ROOT/usr/lib/initcpio/install/plymouth"

    if [[ -f "$MKINITCPIO_CONF" ]]; then

        if [[ ! -f "$PLYMOUTH_HOOK" ]]; then
            echo "[!] [Alcor] Plymouth mkinitcpio hook is missing."
            echo "[!] [Alcor] Disabling Plymouth splash configuration."

            sed -i -E 's/(^|[[:space:]])plymouth([[:space:])]|$)/\1\2/g' \
                "$MKINITCPIO_CONF"

            if [[ -f "$TARGET_ROOT/etc/default/grub" ]]; then
                sed -i -E '/^GRUB_CMDLINE_LINUX_DEFAULT=/ {
                    s/[[:space:]]quiet([[:space:]]|\")/ \1/g
                    s/[[:space:]]splash([[:space:]]|\")/ \1/g
                }' "$TARGET_ROOT/etc/default/grub"
            fi

        else
            if [[ ! -e "$MKINITCPIO_CONF.alcor-backup" ]]; then
                cp -a "$MKINITCPIO_CONF" "$MKINITCPIO_CONF.alcor-backup"
            fi

            TMP_CONF="$(mktemp "${MKINITCPIO_CONF}.alcor.XXXXXX")"

            if ! awk '
                {
                    lines[NR] = $0
                    active = $0

                    # Ignore comments when parsing HOOKS.
                    sub(/[[:space:]]*#.*/, "", active)

                    if (!in_hooks &&
                        active ~ /^[[:space:]]*HOOKS[[:space:]]*=/) {
                        in_hooks = 1
                    }

                    if (in_hooks) {
                        if (active ~ /(^|[[:space:](])plymouth([[:space:])]|$)/) {
                            has_plymouth = 1
                        }

                        if (!systemd_line &&
                            active ~ /(^|[[:space:](])systemd([[:space:])]|$)/) {
                            systemd_line = NR
                        }

                        if (!udev_line &&
                            active ~ /(^|[[:space:](])udev([[:space:])]|$)/) {
                            udev_line = NR
                        }

                        if (active ~ /\)/) {
                            in_hooks = 0
                        }
                    }
                }

                END {
                    # Do not insert duplicate Plymouth hooks.
                    if (has_plymouth) {
                        for (i = 1; i <= NR; i++) {
                            print lines[i]
                        }
                        exit 0
                    }

                    # systemd must precede Plymouth.
                    # For the standard udev setup, insert after udev.
                    anchor = systemd_line ? systemd_line : udev_line

                    if (!anchor) {
                        print "[Alcor] Could not find systemd or udev in HOOKS." > "/dev/stderr"
                        exit 1
                    }

                    for (i = 1; i <= NR; i++) {
                        line = lines[i]

                        if (i == anchor) {
                            if (systemd_line) {
                                sub(/systemd/, "systemd plymouth", line)
                            } else {
                                sub(/udev/, "udev plymouth", line)
                            }
                        }

                        print line
                    }
                }
            ' "$MKINITCPIO_CONF" > "$TMP_CONF"; then
                rm -f "$TMP_CONF"
                echo "[!] [Alcor] Failed to configure Plymouth in mkinitcpio HOOKS." >&2
                exit 1
            fi

            chmod --reference="$MKINITCPIO_CONF" "$TMP_CONF"
            mv -f "$TMP_CONF" "$MKINITCPIO_CONF"

            echo "[+] [Alcor] Plymouth hook configured in mkinitcpio."
        fi
    fi


    echo "[*] [Alcor] Building the installed kernel initramfs."
    arch-chroot "$TARGET_ROOT" /usr/bin/mkinitcpio -P

    for kernel in "${SELECTED_KERNELS[@]}"; do
        for image in "/boot/initramfs-$kernel.img" \
                     "/boot/initramfs-$kernel-fallback.img"; do
            if [[ ! -s "$TARGET_ROOT$image" ]]; then
                echo "[!] [Alcor] Missing generated initramfs image: $image" >&2
                exit 1
            fi
        done
    done
    echo "[*] [Alcor] Normalized mkinitcpio presets for installed kernels: $KERNELS"
fi
fi

install -d \
    "$TARGET_ROOT/etc/alcor" \
    "$TARGET_ROOT/usr/local/sbin" \
    "$TARGET_ROOT/usr/local/bin"

install -m 0644 "$SELECTION_FILE" "$TARGET_ROOT/etc/alcor/selection.txt"

if [[ "$PROFILE" == "daily" || "$PROFILE" == "carma" ]]; then
    printf '%s\n' "$CACHYOS_TIER" > "$TARGET_ROOT/etc/alcor/cachyos-tier"
fi

if [[ "$PROFILE" == "daily" ]]; then
    echo "[*] [AlcorDaily] Skipping Algol initialization and package-router installation."
    rm -f \
        "$TARGET_ROOT/usr/local/sbin/alcor-algol-init" \
        "$TARGET_ROOT/usr/local/bin/algol-init" \
        "$TARGET_ROOT/usr/local/bin/pacman"
else
    install -m 0755 "$SCRIPT_DIR/algol-init" \
        "$TARGET_ROOT/usr/local/sbin/alcor-algol-init"
    install -m 0755 "$SCRIPT_DIR/algol-init" \
        "$TARGET_ROOT/usr/local/bin/algol-init"
    install -m 0755 "$SCRIPT_DIR/pacman" \
        "$TARGET_ROOT/usr/local/bin/pacman"
fi

install -d "$TARGET_ROOT/etc/default"
if [[ -f "$TARGET_ROOT/etc/default/grub" ]]; then
    sed -i '/^[[:space:]]*GRUB_DISABLE_OS_PROBER=/d' \
        "$TARGET_ROOT/etc/default/grub"
fi
printf '%s\n' 'GRUB_DISABLE_OS_PROBER=true' \
    >> "$TARGET_ROOT/etc/default/grub"

install -d "$TARGET_ROOT/opt/alcor-installer"
for installer_file in alcor_frontend.py red_alcor.png blue_alcor.png purple_alcor.png expert_alcor.png; do
    if [[ ! -f "$SCRIPT_DIR/installer/$installer_file" ]]; then
        echo "[!] [Alcor] Installer file is missing: $installer_file" >&2
        exit 1
    fi
    install -m 0644 "$SCRIPT_DIR/installer/$installer_file" \
        "$TARGET_ROOT/opt/alcor-installer/$installer_file"
done
install -m 0755 "$SCRIPT_DIR/installer/alcor-installer" \
    "$TARGET_ROOT/usr/local/bin/alcor-installer"
install -m 0755 "$SCRIPT_DIR/installer/alcor-install" \
    "$TARGET_ROOT/usr/local/bin/alcor-install"
install -d "$TARGET_ROOT/etc/skel/Desktop"
install -m 0644 "$SCRIPT_DIR/installer/alcor-install.desktop" \
    "$TARGET_ROOT/etc/skel/Desktop/alcor-install.desktop"

printf '%s\n' "$KERNELS" > "$TARGET_ROOT/etc/alcor/kernels"

install -m 0755 "$SCRIPT_DIR/alcor-firstboot" \
    "$TARGET_ROOT/usr/local/sbin/alcor-firstboot"
install -m 0644 "$SCRIPT_DIR/alcor-firstboot.service" \
    "$TARGET_ROOT/etc/systemd/system/alcor-firstboot.service"
install -m 0644 "$SCRIPT_DIR/alcor-firstboot.timer" \
    "$TARGET_ROOT/etc/systemd/system/alcor-firstboot.timer"

# Install the Alcor Plymouth profile-switching command into the real system.
# Prefer the installer directory; also accept the usual airootfs staging paths.
ALCOR_PLYMOUTH_SOURCE="$SCRIPT_DIR/alcor-plymouth"
if [[ ! -f "$ALCOR_PLYMOUTH_SOURCE" ]]; then
    for candidate in \
        "${ALCOR_LIVE_ROOT:-/}/usr/local/bin/alcor-plymouth" \
        "$SCRIPT_DIR/../airootfs/usr/local/bin/alcor-plymouth"; do
        if [[ -f "$candidate" ]]; then
            ALCOR_PLYMOUTH_SOURCE="$candidate"
            break
        fi
    done
fi

if [[ ! -f "$ALCOR_PLYMOUTH_SOURCE" ]]; then
    echo "[!] [Alcor] alcor-plymouth source was not found beside the backend or in airootfs." >&2
    exit 1
fi
install -m 0755 "$ALCOR_PLYMOUTH_SOURCE" \
    "$TARGET_ROOT/usr/local/bin/alcor-plymouth"
echo "[+] [Alcor] Installed /usr/local/bin/alcor-plymouth from $ALCOR_PLYMOUTH_SOURCE"

rm -f "$TARGET_ROOT/etc/systemd/system/multi-user.target.wants/alcor-firstboot.service"
install -d "$TARGET_ROOT/etc/systemd/system/timers.target.wants"
ln -sfn /etc/systemd/system/alcor-firstboot.timer \
    "$TARGET_ROOT/etc/systemd/system/timers.target.wants/alcor-firstboot.timer"

while IFS=: read -r username _ uid gid _ home _; do
    if [[ "$uid" -ge 1000 && "$uid" -lt 60000 && "$username" != "nobody" && -d "$home" ]]; then
        TARGET_HOME="$TARGET_ROOT$home"
        install -d -o "$uid" -g "$gid" "$TARGET_HOME"
        if [[ ! -x "$TARGET_ROOT/usr/bin/zsh" ]]; then
            echo "[!] [Alcor] zsh was not installed; cannot set the default shell for $username." >&2
            exit 1
        fi
        if ! arch-chroot "$TARGET_ROOT" /usr/bin/usermod --shell /usr/bin/zsh "$username"; then
            echo "[!] [Alcor] Failed to set zsh as the login shell for $username." >&2
            exit 1
        fi

        LIVE_HOME=""
        if [[ -n "${SUDO_USER:-}" && "$SUDO_USER" != "root" ]]; then
            LIVE_HOME="$(getent passwd "$SUDO_USER" | cut -d: -f6 || true)"
        fi
        if [[ -z "$LIVE_HOME" || ! -d "$LIVE_HOME" ]]; then
            LIVE_HOME="/home/alcor"
        fi

        for config_file in .zshrc .zprofile .zshenv .bashrc .bash_profile .profile; do
            if [[ -f "$LIVE_HOME/$config_file" && ! -e "$TARGET_HOME/$config_file" ]]; then
                install -o "$uid" -g "$gid" -m 0644 \
                    "$LIVE_HOME/$config_file" "$TARGET_HOME/$config_file"
            fi
        done

        ZSHENV_FILE="$TARGET_HOME/.zshenv"
        if [[ ! -e "$ZSHENV_FILE" ]]; then
            install -o "$uid" -g "$gid" -m 0644 /dev/null "$ZSHENV_FILE"
        fi
        if ! grep -qF '# Alcor: add exported commands to PATH' "$ZSHENV_FILE"; then
            cat >> "$ZSHENV_FILE" <<'ZSHENV'

# Alcor: add exported commands to PATH
case ":$PATH:" in
    *":$HOME/.local/bin:"*) ;;
    *) export PATH="$HOME/.local/bin:$PATH" ;;
esac
ZSHENV
            chown "$uid:$gid" "$ZSHENV_FILE"
        fi

        if has_desktop xfce && [[ -d "$LIVE_HOME/.config/xfce4/terminal" ]]; then
            install -d -o "$uid" -g "$gid" "$TARGET_HOME/.config/xfce4"
            cp -an "$LIVE_HOME/.config/xfce4/terminal" \
                "$TARGET_HOME/.config/xfce4/"
            chown -R "$uid:$gid" "$TARGET_HOME/.config/xfce4/terminal"
        fi

        install -d -o "$uid" -g "$gid" "$TARGET_ROOT$home/Desktop"
        install -o "$uid" -g "$gid" -m 0644 \
            "$SCRIPT_DIR/installer/alcor-install.desktop" \
            "$TARGET_ROOT$home/Desktop/alcor-install.desktop"
    fi
done < "$TARGET_ROOT/etc/passwd"

echo "[+] [Alcor] Backend installed into $TARGET_ROOT"
