"""Copy-command templates with {ip} {host} {tun} {port} placeholders."""
DEFAULT_TEMPLATES = [
    {"name": "Hostname", "cmd": "{host}"},
    {"name": "IP", "cmd": "{ip}"},
    {"name": "VPN", "cmd": "{tun}:{port}"},
    {"name": "Hosts", "cmd": "{ip} {host}"},
]


def templates(cfg) -> list[dict]:
    items = [t for t in (cfg["templates"] or [])
             if isinstance(t, dict) and isinstance(t.get("name"), str) and isinstance(t.get("cmd"), str)
             and t["name"].strip() and t["cmd"].strip()]
    return items or DEFAULT_TEMPLATES


def render(cmd: str, *, ip: str, host: str, tun: str | None, port: int) -> str | None:
    """Fill the placeholders; None if {tun} is needed but there is no VPN."""
    if "{tun}" in cmd and tun is None:
        return None
    return (cmd.replace("{ip}", ip).replace("{host}", host)
            .replace("{tun}", tun or "").replace("{port}", str(port)))
