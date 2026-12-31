"""Home-network bind helpers. CardDocket stays off the public internet."""
import ipaddress, os, re, socket, subprocess


SKIP_IFACE = re.compile(r"^(docker|br-|veth|virbr|tun|tap|tailscale|zt)", re.I)


def _addrs():
    found = []
    for cmd in (["ip", "-4", "-o", "addr"], ["/sbin/ifconfig"], ["ifconfig"], ["/usr/sbin/ifconfig"]):
        try:
            out = subprocess.run(cmd, capture_output=True, text=True, timeout=8).stdout
        except (OSError, subprocess.SubprocessError):
            continue
        if not out:
            continue
        if cmd[0] == "ip":
            for line in out.splitlines():
                parts = line.split()
                if len(parts) >= 4 and parts[2] == "inet" and not SKIP_IFACE.match(parts[1]):
                    found.append(parts[3].split("/")[0])
        else:
            iface = None
            for line in out.splitlines():
                if line and not line[0].isspace():
                    iface = line.split(":")[0].split()[0]
                m = re.search(r"inet (\d+\.\d+\.\d+\.\d+)\b", line)
                if m and iface and not SKIP_IFACE.match(iface):
                    found.append(m.group(1))
        if found:
            break
    if not found:
        found += _ioctl_addrs()
    return found


def _ioctl_addrs():
    try:
        import fcntl, struct
    except ImportError:
        return []
    out = []
    for _, name in socket.if_nameindex():
        if SKIP_IFACE.match(name) or name == "lo":
            continue
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            packed = fcntl.ioctl(sock.fileno(), 0x8915, struct.pack("256s", name.encode()[:15]))
            out.append(socket.inet_ntoa(packed[20:24]))
        except OSError:
            pass
        finally:
            sock.close()
    return out


def parse_ip(text):
    try:
        ip = ipaddress.ip_address((text or "").split("%")[0])
    except ValueError:
        return None
    if ip.version == 6 and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return ip


def is_local_client(addr):
    """True for loopback, private LAN, and link-local clients."""
    ip = parse_ip(addr)
    return bool(ip) and (ip.is_loopback or ip.is_private or ip.is_link_local)


def is_lan_bind(host):
    ip = parse_ip(host)
    return bool(ip) and ip.is_private and not ip.is_loopback and not ip.is_unspecified and not ip.is_multicast


def interface_ipv4s():
    return [a for a in _addrs() if a != "127.0.0.1"]


def pick_bind():
    """LAN listen address: CARDDOCKET_HOST, or the first private IPv4 on this computer."""
    wanted = (os.environ.get("CARDDOCKET_HOST") or "").strip()
    if wanted:
        if wanted in ("0.0.0.0", "::", "*"):
            raise SystemExit("CARDDOCKET_HOST must be this computer's LAN address, not every interface.\n"
                             "CardDocket is for your home network, not the public internet.")
        ip = parse_ip(wanted)
        if ip:
            if not is_lan_bind(wanted):
                raise SystemExit("CARDDOCKET_HOST must be a private LAN address such as 192.168.1.10.")
            return wanted
        try:
            resolved = socket.getaddrinfo(wanted, None, socket.AF_INET)[0][4][0]
        except OSError:
            raise SystemExit(f"Could not resolve CARDDOCKET_HOST {wanted}.")
        if not is_lan_bind(resolved):
            raise SystemExit("CARDDOCKET_HOST must resolve to a private LAN address.")
        return resolved
    for addr in interface_ipv4s():
        if is_lan_bind(addr):
            return addr
    raise SystemExit("No private LAN address found. Set CARDDOCKET_HOST to this computer's address, for example 192.168.1.10.")


def hostnames(bind):
    names = {bind, "127.0.0.1", "localhost"}
    short = socket.gethostname().split(".")[0].lower()
    if short:
        names.update({short, short + ".local"})
    for addr in interface_ipv4s():
        if is_lan_bind(addr):
            names.add(addr)
    extra = os.environ.get("CARDDOCKET_HOSTS") or ""
    for part in extra.split(","):
        name = part.strip().lower()
        if name:
            names.add(name)
    return names
