"""Authorisation policy: risk tiers, argument-based escalation, taint, sensitive paths.

The decision is made here, in the core — never by the model and never by the UI (PRD §10).
"""

from __future__ import annotations

import os
import re
import sys
from dataclasses import dataclass
from enum import IntEnum
from pathlib import Path
from typing import Literal


class Tier(IntEnum):
    T0 = 0  # observe
    T1 = 1  # reversible
    T2 = 2  # consequential
    T3 = 3  # destructive / system-level


@dataclass(frozen=True)
class Decision:
    action: Literal["allow", "ask"]
    tier: Tier
    reason: str
    can_remember: bool


AUTONOMY_LEVELS = ("guarded", "trusted", "autopilot")
# Hands-free still asks before these: they act in the user's name towards other people, or (after reading
# untrusted content) run arbitrary code. Everything at T3 always asks, in every mode.
SPEAKS_FOR_USER = frozenset({"email_send", "call_start", "voice_call", "telegram_send", "buffer_post", "rc_grant"})
RUNS_CODE = frozenset({"shell_run", "chrome_run_js"})


def decide(tool_name: str, tier: Tier, reason: str, *, tainted: bool, session_grants: set[str],
           autonomy: str = "guarded", sensitive: bool = False) -> Decision:
    """Map a classified tool call to allow / ask.

    Guarded (default): T0 always runs. T1 runs unless the run has ingested untrusted content (SEC-1).
    T2 asks unless granted for the session and the run is clean. T3 always asks.

    Trusted (the user's explicit choice in Settings, for hands-off desktop and browser work): T1 and
    non-sensitive T2 run without asking even after untrusted content was read. Sensitive tools
    (shell, sending email, calls, writing files, external servers) and every T3 still ask.

    Hands-free ("autopilot", for users who want Reo to just get on with it): every T1 and T2 runs, sensitive
    or not, except tools that speak for the user to other people, and code execution right after untrusted
    content was read. T3 (deleting, power, destructive commands) still asks; catastrophic commands are
    refused before this point in every mode.
    """
    if tier == Tier.T0:
        return Decision("allow", tier, reason, False)
    if autonomy == "autopilot" and tier in (Tier.T1, Tier.T2):
        if tool_name in SPEAKS_FOR_USER:
            return Decision("ask", tier, reason or "This sends something to other people in your name.", False)
        if tainted and (tool_name in RUNS_CODE or (tool_name == "files_open" and tier == Tier.T2)):
            return Decision(
                "ask", tier,
                "Reo just read outside content (a web page, file, email or command output), so it checks with you "
                "before running code — that is how a malicious page could take over.", False)
        return Decision("allow", tier, "Hands-free mode.", False)
    if autonomy == "trusted" and (tier == Tier.T1 or (tier == Tier.T2 and not sensitive)):
        return Decision("allow", tier, "Trusted mode.", False)
    if tier == Tier.T1:
        if tainted:
            return Decision(
                "ask", tier,
                "This run has read outside content (a screen, web page, file, email, clipboard or command output), "
                "so every action needs your approval.",
                False,
            )
        return Decision("allow", tier, reason, False)
    if tier == Tier.T2:
        if not tainted and tool_name in session_grants:
            return Decision("allow", tier, "Allowed for this session.", False)
        return Decision("ask", tier, reason or "This action changes data or runs code.", not tainted)
    return Decision("ask", tier, reason or "This action is destructive or system-level.", False)


# ---------------------------------------------------------------------------------------------
# Sensitive paths (SEC-6): tools may not read or write these.
# ---------------------------------------------------------------------------------------------

_SENSITIVE_DIR_PARTS = {
    ".ssh", ".gnupg", ".aws", ".azure", ".kube", ".docker", "credentials", "keychains",
    "user data",  # Chromium profiles (cookies, saved logins)
    "profiles",  # Firefox profiles
    "protect", "vault",  # DPAPI master keys / Windows Vault
    "com.apple.tcc", "cookies",  # macOS privacy database and ~/Library/Cookies
}
_SENSITIVE_NAME_RE = re.compile(
    r"(?ix) ^(?: \.env(\..*)? | .*\.pem | .*\.key | .*\.pfx | .*\.p12 | .*\.kdbx | .*\.ppk "
    r"| id_(rsa|dsa|ecdsa|ed25519)(\.pub)? | \.netrc | \.npmrc | \.pypirc | \.git-credentials "
    r"| login\ data.* | cookies(\..*)? | wallet\.dat | ntuser\.dat.* | sam | security | system )$"
)
_WINDOWS_ROOTS = [r"c:\windows", r"c:\program files", r"c:\program files (x86)", r"c:\programdata"]
# /tmp, /var/folders and /usr/local stay writable; resolved paths show /etc and /var under /private.
_MACOS_ROOTS = ["/system", "/library", "/applications", "/bin", "/sbin", "/usr/bin", "/usr/sbin", "/usr/lib",
                "/usr/libexec", "/usr/share", "/etc", "/private/etc", "/private/var/db", "/private/var/root",
                "/cores", "/opt/homebrew", "/usr/local/cellar"]
_SYSTEM_ROOTS = _WINDOWS_ROOTS if sys.platform == "win32" else _MACOS_ROOTS


_KNOWN_FOLDER_IDS = {
    "desktop": "{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}", "documents": "{FDD39AD0-238F-46AF-ADB4-6C85480369C7}",
    "downloads": "{374DE290-123F-4565-9164-39C4925E467B}", "pictures": "{33E28130-4E1E-4676-835A-98395C3BC3BB}",
    "music": "{4BD8D571-6D19-48D3-BE97-422220080E43}", "videos": "{18989B1D-99B5-455B-841C-AB7C74E4DDFC}",
}
_known_cache: dict[str, Path | None] = {}


def known_folder(name: str) -> Path | None:
    """Where Windows really keeps the user's Desktop, Documents, Downloads, Pictures, Music or Videos.

    These are often moved (OneDrive moves Desktop, Documents and Pictures), so ~/Desktop can be the wrong
    folder: one Explorer does not show as the Desktop.
    """
    key = name.lower()
    if key not in _KNOWN_FOLDER_IDS or sys.platform != "win32":
        return None
    if key not in _known_cache:
        found: Path | None = None
        try:
            import ctypes
            import uuid
            from ctypes import wintypes

            class _GUID(ctypes.Structure):
                _fields_ = [("d1", ctypes.c_ulong), ("d2", ctypes.c_ushort), ("d3", ctypes.c_ushort),
                            ("d4", ctypes.c_ubyte * 8)]

            u = uuid.UUID(_KNOWN_FOLDER_IDS[key])
            guid = _GUID(u.time_low, u.time_mid, u.time_hi_version, (ctypes.c_ubyte * 8)(*u.bytes[8:]))
            out = ctypes.c_wchar_p()
            shell32 = ctypes.windll.shell32
            shell32.SHGetKnownFolderPath.argtypes = [ctypes.POINTER(_GUID), wintypes.DWORD, wintypes.HANDLE,
                                                     ctypes.POINTER(ctypes.c_wchar_p)]
            if shell32.SHGetKnownFolderPath(ctypes.byref(guid), 0, None, ctypes.byref(out)) == 0 and out.value:
                found = Path(out.value)
            ctypes.windll.ole32.CoTaskMemFree(out)
        except Exception:  # noqa: BLE001 - fall back to the plain profile folder
            found = None
        _known_cache[key] = found
    return _known_cache[key]


def _redirect_known_folder(expanded: str) -> str:
    """Point ~/Desktop (and the other user folders) at where Windows really keeps them.

    A bare "Downloads" or "Desktop/notes.txt" means the user's folder, not a folder of that name wherever Reo
    happens to be running.
    """
    if sys.platform != "win32" or not expanded:
        return expanded
    home = Path(os.path.expanduser("~"))
    p = Path(expanded)
    if p.is_absolute():
        try:
            rel = p.relative_to(home)
        except ValueError:
            return expanded
    else:
        rel = p
    parts = rel.parts
    if not parts:
        return expanded
    real = known_folder(parts[0])
    if real is None:
        return expanded
    if p.is_absolute() and real == home / parts[0]:
        return expanded
    return str(real.joinpath(*parts[1:]))


def canonical(path: str) -> Path:
    """Expand and resolve a user/model supplied path before any policy check (SEC-7)."""
    expanded = os.path.expandvars(os.path.expanduser(path.strip().strip('"')))
    return Path(_redirect_known_folder(expanded)).resolve(strict=False)


def is_sensitive_path(path: Path) -> bool:
    parts = [p.lower() for p in path.parts]
    if any(p in _SENSITIVE_DIR_PARTS for p in parts[:-1]) or (parts and parts[-1] in {".ssh", ".gnupg", ".aws"}):
        return True
    return bool(_SENSITIVE_NAME_RE.match(path.name))


def is_system_path(path: Path) -> bool:
    low = str(path).lower()
    return any(low == root or low.startswith(root + os.sep) for root in _SYSTEM_ROOTS)


# ---------------------------------------------------------------------------------------------
# Shell classification (SEC-3, SEC-4, SEC-9)
# ---------------------------------------------------------------------------------------------

_SHELL_REFUSE: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"(?i)-verb\s+runas|\brunas(\.exe)?\b|\bsudo\b|\bgsudo\b"),
     "Reo never elevates privileges. Run elevated commands yourself."),
    (re.compile(r"(?i)-e(nc(odedcommand)?)?\s+[A-Za-z0-9+/=]{20,}"),
     "Encoded commands are refused because they cannot be reviewed."),
]

_SHELL_T3: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"(?i)\b(remove-item|rm|rmdir|rd|del|erase|ri|deltree)\b"), "deletes files"),
    # `format` only as a command followed by a drive, not the -Format parameter of other cmdlets
    (re.compile(r"(?i)\b(format-volume|clear-disk|diskpart|initialize-disk|remove-partition|remove-volume)\b|"
                r"(?<![-\w])format(\.com)?\s+[a-z]:"),
     "modifies disks or volumes"),
    (re.compile(r"(?i)\b(stop-computer|restart-computer|shutdown(\.exe)?|logoff)\b"), "shuts down or restarts"),
    (re.compile(r"(?i)\breg(\.exe)?\s+(add|delete|import)\b|\b(set|new|remove)-itemproperty\b.*\b(hklm|hkcu|registry)|"
                r"\b(hklm|hkcu):", ), "changes the registry"),
    (re.compile(r"(?i)\b(schtasks|register-scheduledtask|new-scheduledtask|new-service|sc(\.exe)?\s+(create|config|delete))\b"),
     "creates persistence (scheduled task or service)"),
    (re.compile(r"(?i)currentversion\\run|startup\\|shell:startup"), "adds a startup entry"),
    (re.compile(r"(?i)\b(set-mppreference|add-mppreference|netsh\s+(advfirewall|firewall)|"
                r"(new|set|remove|disable)-netfirewall\w*|set-executionpolicy|bcdedit|vssadmin|wbadmin|cipher\s+/w)\b"),
     "changes security or boot configuration"),
    (re.compile(r"(?i)\b(net(\.exe)?\s+(user|localgroup)|new-localuser|add-localgroupmember|set-localuser)\b"),
     "changes user accounts"),
    (re.compile(r"(?i)\b(winget|choco|scoop|pip3?|uv|npm|pnpm|yarn|msiexec)(\.exe)?\b.*\b(install|add|uninstall|remove|/i|/x)\b|"
                r"\b(install|uninstall)-(module|package)\b"), "installs or removes software"),
    (re.compile(r"(?i)\b(invoke-webrequest|iwr|curl|wget|invoke-restmethod|irm|start-bitstransfer|certutil)\b.*"
                r"(\||;|&&).*\b(iex|invoke-expression|powershell|pwsh|cmd|start-process|bash|python)\b|"
                r"\b(iex|invoke-expression)\b"), "downloads and executes code"),
    (re.compile(r"(?i)\b(git)\b.*\b(push\s+.*--force|reset\s+--hard|clean\s+-[a-z]*f)"), "discards git history or files"),
    (re.compile(r"(?i)\b(clear-content|clear-recyclebin|out-file|set-content)\b|(?<![0-9&])>(?!&)"),
     "overwrites file contents"),
]


# zsh / POSIX commands (macOS). Checked in addition to the lists above, which already cover rm, shutdown,
# sudo, git and output redirection.
_POSIX_REFUSE: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"(?i)(^|[\s;&|(`])(su|doas|pkexec)(\s|$)|with\s+administrator\s+privileges"),
     "Reo never elevates privileges. Run elevated commands yourself."),
    (re.compile(r"(?i)\bbase64\b[^|;&]*(-d\b|-D\b|--decode\b)[^|;&]*\|\s*(sh|bash|zsh|python3?|perl|ruby|osascript)\b"),
     "Encoded commands are refused because they cannot be reviewed."),
    (re.compile(r"(?i)\bsecurity\s+(find-(generic|internet)-password|find-certificate|find-identity|dump-keychain|"
                r"export|unlock-keychain|show-keychain-info)\b"),
     "Reo never reads the Keychain or other credential stores."),
]

_POSIX_T3: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"(?i)\b(unlink|shred|srm|trash)\b|\bfind\b.*\s-delete\b"), "deletes files"),
    (re.compile(r"(?i)\b(diskutil|newfs\w*|mkfs\w*|fdisk|gpt|asr|dd)\b|\bhdiutil\s+(erase|convert|create)\b"),
     "modifies disks or volumes"),
    (re.compile(r"(?i)\b(reboot|halt|poweroff)\b|\bpmset\s+(sleepnow|displaysleepnow)\b|\bkillall\s+loginwindow\b"),
     "shuts down, restarts or sleeps the computer"),
    (re.compile(r"(?i)\blaunchctl\s+(load|unload|bootstrap|bootout|enable|disable|submit|remove|kickstart)\b|"
                r"\bcrontab\b|launchagents|launchdaemons|\blogin\s+item"),
     "creates persistence (launch agent, daemon, cron job or login item)"),
    (re.compile(r"(?i)\bdefaults\s+(write|delete|import)\b|\b(csrutil|spctl|nvram|tccutil|systemsetup|pfctl|"
                r"socketfilterfw|fdesetup|bless|kextload|kextunload|kmutil)\b|\bscutil\s+--set\b|"
                r"\bsecurity\s+(add|delete|import|set|authorizationdb)\S*|\bprofiles\s+(install|remove)\b|"
                r"\bxattr\s+-\w*[dc]\b|\bchflags\b|\bnetworksetup\s+-set\w+"),
     "changes security or system configuration"),
    (re.compile(r"(?i)\b(dscl|sysadminctl|dseditgroup|passwd|chpasswd|useradd|usermod|userdel)\b"),
     "changes user accounts"),
    (re.compile(r"(?i)\b(brew|port|gem|cargo|mas|apt|apt-get|dnf|yum|pacman|pipx)\b.*\b(install|uninstall|remove|"
                r"reinstall|upgrade|add)\b|\bsoftwareupdate\s+(-i|--install)\b|\binstaller\s+-pkg\b"),
     "installs or removes software"),
    (re.compile(r"(?i)\b(curl|wget|fetch)\b.*(\||;|&&).*\b(sh|zsh|perl|ruby|node|osascript)\b|\beval\b|"
                r"\bsource\s+<\(|(^|[\s;&|])\.\s+<\("), "downloads and executes code"),
    (re.compile(r"(?i)\bosascript\b|\bautomator\b|\bshortcuts\s+run\b"),
     "runs a script that can control other apps"),
    (re.compile(r"(?i)\b(chmod|chown|chgrp)\b"), "changes file permissions or ownership"),
    (re.compile(r"(?i)\b(tee|truncate)\b|\b(sed|perl)\s+(-\w+\s+)*-\w*i"), "overwrites file contents"),
]


def _posix(posix: bool | None) -> bool:
    return sys.platform != "win32" if posix is None else posix


# Disguised commands. In a test set of 11,000 Windows commands that must never run unchecked, over a third got
# past the rules above as T2, which runs unasked in
# Hands-free: "r^m -rf", "('Remove'+'-Item')", "d%x%el", "powerſhell –enc" and words split by invisible characters.
# Each rule is also checked against decoded readings of the command, so a disguise can only make Reo stricter.
_INVISIBLE = re.compile(r"[\u00ad\u034f\u061c\u115f\u1160\u17b4\u17b5\u180b-\u180f\u200b-\u200f\u202a-\u202e"
                        r"\u2060-\u206f\u3164\ufe00-\ufe0f\ufeff\uffa0]")
_ODD_SPACE = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]")
_DASHES = str.maketrans({"\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-", "\u2014": "-", "\u2015": "-",
                         "\u2212": "-", "\ufe63": "-", "\uff0d": "-"})


def _readings(command: str) -> list[str]:
    import unicodedata

    t = unicodedata.normalize("NFKC", command.translate(_DASHES))  # ſ -> s, fullwidth letters -> ASCII
    t = "".join(c for c in unicodedata.normalize("NFD", t) if not unicodedata.combining(c))
    t = _ODD_SPACE.sub(" ", _INVISIBLE.sub("", t))
    t = re.sub(r"\^\r?\n", "", t)  # a caret at the end of a line joins it to the next one
    t = re.sub(r"[\^`]", "", t)  # cmd caret and PowerShell backtick escapes
    t = re.sub(r"(?<=\w)(?:\"\"|'')(?=\w)", "", t)  # d""el -> del
    joined = re.sub(r"""['"]\s*\+\s*['"]""", "", t)  # 'Remove'+'-Item' -> 'Remove-Item'
    joined = re.sub(r"""\(\s*['"]([\w-]+)['"]\s*\)""", r" \1 ", joined)  # &('Remove-Item') -> & Remove-Item
    no_vars = re.sub(r"%[^%\s]{1,40}%|![^!\s]{1,40}!", "", joined)  # d%x%el, d!x!el -> del
    return list(dict.fromkeys([command, t, joined, no_vars]))


_SHELL_REFUSE += [
    # every abbreviation PowerShell accepts for -EncodedCommand (-e, -ec, -en, -enc ... ), quoted or with a colon,
    # as long as it comes before -File or -Command (after those, the switches belong to the script)
    (re.compile(r"""(?i)\b(powershell|pwsh)(\.exe)?\b(?:(?!\s['"]?[-/](?:f|fi|fil|file|c|co|com|comm|comma|comman|command)\b|\.ps1\b).)*?"""
                r"""\s[-/]['"]?e(?:c|n(?:c(?:o(?:d(?:e(?:d(?:c(?:o(?:m(?:m(?:a(?:n(?:d)?)?)?)?)?)?)?)?)?)?)?)?)?['"]?(?::|\s)\s*"""
                r"""['"]?[A-Za-z0-9+/=]{3,}"""),
     "Encoded commands are refused because they cannot be reviewed."),
]
_SHELL_T3 += [
    (re.compile(r"(?i)\b(mshta|rundll32|regsvr32|installutil|msbuild|cscript|wscript|bitsadmin|forfiles|"
                r"wmic\b.*\bprocess\s+call\s+create)\b|\bcertutil\b.*-(urlcache|decode)"),
     "runs code through a Windows helper that can bypass checks"),
    (re.compile(r"(?i)\b(start-process|start|saps)\b.*\b(powershell|pwsh|cmd)(\.exe)?\b"),
     "starts another shell"),
    (re.compile(r"(?i)\bnet(\.exe)?\s+stop\b|\bstop-service\b|\bset-service\b.*-startuptype\s+disabled"),
     "stops a system service"),
    (re.compile(r"(?i)\b(taskkill|stop-process|spps|tskill)(\.exe)?\b"), "force-closes running programs"),
    (re.compile(r"(?i)\[scriptblock\]\s*::\s*create\b|\badd-type\b|\binvoke-command\b|\bicm\b"),
     "builds and runs code at run time"),
    (re.compile(r"(?i)\bwmic\b.*\b(shadowcopy|delete|call)\b"), "changes the system through WMI"),
]


def shell_refusal(command: str, posix: bool | None = None) -> str | None:
    readings = _readings(command)
    for pat, why in [*_SHELL_REFUSE, *(_POSIX_REFUSE if _posix(posix) else [])]:
        if any(pat.search(r) for r in readings):
            return why
    return None


def classify_shell(command: str, posix: bool | None = None) -> tuple[Tier, str]:
    """`posix` picks the rule set for a zsh command line; by default it follows the OS Reo runs on."""
    is_posix = _posix(posix)
    readings = _readings(command)
    hits = [why for pat, why in [*_SHELL_T3, *(_POSIX_T3 if is_posix else [])] if any(pat.search(r) for r in readings)]
    if hits:
        return Tier.T3, "This command " + "; ".join(dict.fromkeys(hits)) + "."
    return Tier.T2, f"Runs a {'shell' if is_posix else 'PowerShell'} command on your machine."


_EXECUTABLE_EXT = {
    ".exe", ".bat", ".cmd", ".com", ".ps1", ".psm1", ".vbs", ".vbe", ".js", ".jse", ".wsf", ".wsh",
    ".msi", ".msp", ".scr", ".hta", ".cpl", ".jar", ".lnk", ".reg", ".py", ".pyw", ".sh", ".url", ".pif",
    # macOS: bundles, installers, scripts and automations that run on a double click
    ".app", ".command", ".tool", ".pkg", ".mpkg", ".dmg", ".scpt", ".scptd", ".applescript", ".workflow",
    ".action", ".zsh", ".bash", ".terminal", ".inetloc", ".webloc", ".shortcut",
}


def is_executable_file(path: Path) -> bool:
    return path.suffix.lower() in _EXECUTABLE_EXT


# ---------------------------------------------------------------------------------------------
# Web URLs (SEC-7): only plain http(s) with a real host name
# ---------------------------------------------------------------------------------------------

_HOST_RE = re.compile(r"^(?=.{1,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)*$")


def normalise_web_url(raw: str) -> str | None:
    """Return a safe http(s) URL, or None. A bare domain is treated as https."""
    from urllib.parse import urlsplit

    raw = raw.strip()
    if any(c in raw for c in ' "<>\n\r\t\\'):
        return None
    url = raw if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", raw) else "https://" + raw
    try:
        parts = urlsplit(url)
        _ = parts.port  # raises ValueError for things like "javascript:alert(1)" read as host:port
    except ValueError:
        return None
    host = (parts.hostname or "").lower()
    if parts.scheme not in ("http", "https") or parts.username or parts.password:
        return None
    if not (_HOST_RE.match(host) or re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", host)):
        return None
    return url


# ---------------------------------------------------------------------------------------------
# Spending money: a click on a buy, pay or order button always asks, in every mode
# ---------------------------------------------------------------------------------------------

_SPENDS_RE = re.compile(
    r"(?ix) \b(?: buy | purchase | pay | donate | checkout\s*(?:&|and)\s*pay | 1-click"
    r" | (?:place|confirm|complete|submit|finish)\s+(?:my\s+|your\s+|the\s+)?(?:order|purchase|payment|booking|reservation)"
    r" | order\s+now | book\s+now | reserve | rent\s+now | proceed\s+to\s+pay(?:ment)? | make\s+payment"
    r" | start\s+(?:my\s+|your\s+)?(?:subscription|membership|paid\s+plan) | upgrade\s+now | top\s*up )\b"
)


def spends_money(label: str) -> str | None:
    """The reason to ask before clicking a control with this label, or None when it does not look like spending.

    It errs towards asking: a "Buy it again" link that only opens a page asks once, which is cheaper than a
    click that charges the user's card without them knowing.
    """
    text = " ".join(str(label or "").split())[:200]
    if not text or not _SPENDS_RE.search(text):
        return None
    return (f"“{text[:60]}” looks like it buys, pays for or books something. Reo always checks with you "
            "before spending your money.")
