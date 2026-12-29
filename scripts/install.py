#!/usr/bin/python3 -I
"""Подготовка и установка КС1. Без --install системные файлы не меняются."""
import argparse
import hashlib
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ISO_SHA = "290d05aa85000e7c4c01959cb4da9127bc5c398ea83733f494d6749d251ae111"
# Имя в ISO, версия Debian, SHA-256. Порядок важен для dpkg.
PACKAGES = {
    "libegl1-mesa": (
        "third_party/Ubuntu/Ubuntu-18.04_Server-amd64/libegl1-mesa_18.0.5-0ubuntu0~18.04.1_amd64.deb",
        "18.0.5-0ubuntu0~18.04.1",
        "1b70c74a18f8a80a98a8abcdace734a47ca2aa582e4a5aeb41c6876462b0fe4a",
    ),
    "cts": (
        "TS/deb/x86_64/cts-4.1.0-478.ks1_amd64.deb",
        "4.1.0-478",
        "7be88cc80ed39eba36d3b3a7a6f6833898fef59bc531863d0990096ee837ebe3",
    ),
}
SYSCTL = Path("/etc/sysctl.conf")
LINE = b"kernel.core_pattern = /var/crash/core-%e-%s-%u-%g-&p-%t\n"
CORE = Path("/proc/sys/kernel/core_pattern")
RULE = Path("/usr/share/polkit-1/rules.d/cts.rules")
TARGET = "/etc/cts/cts.polkit.rules"


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def run(*args, capture=False, **kwargs):
    return subprocess.run(args, text=True, check=True,
                          capture_output=capture, **kwargs).stdout


def output(*args):
    return run(*args, capture=True).strip()


def check_system():
    os_info = platform.freedesktop_os_release()
    require(os_info.get("ID") == "ubuntu" and os_info.get("VERSION_ID") == "26.04"
            and platform.machine() == "x86_64"
            and output("dpkg", "--print-architecture") == "amd64",
            "Нужна Ubuntu 26.04 для amd64.")


def verify(path, expected):
    require(path.is_file() and not path.is_symlink(), f"Нужен обычный файл {path.name}.")
    with path.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    require(actual == expected, f"Не совпадает SHA-256 файла {path.name}. Остановлено.")
    print(f"SHA-256 совпадает — {path.name}", flush=True)


def prepare(directory, source, iso):
    if not source:
        verify(iso, ISO_SHA)
        require(shutil.which("bsdtar"), "Установите libarchive-tools.")
    files = []
    for name, (member, version, digest) in PACKAGES.items():
        dest = directory / (name + ".deb")
        if source:
            original = source / dest.name
            require(original.is_file() and not original.is_symlink(),
                    f"Не найден обычный файл {dest.name}.")
            shutil.copyfile(original, dest)
        else:
            with dest.open("xb") as stream:
                run("bsdtar", "-xOf", iso, member, stdout=stream)
        verify(dest, digest)
        for field, value in (("Package", name), ("Version", version), ("Architecture", "amd64")):
            require(output("dpkg-deb", "-f", dest, field) == value,
                    f"Неожиданное поле {field} в {dest.name}.")
        files.append(dest)
    return files


def state(name):
    result = subprocess.run(
        ["dpkg-query", "-W", "-f=${db:Status-Abbrev}|${Version}|${Architecture}", name],
        text=True, capture_output=True)
    if result.returncode == 1 and "no packages found matching" in result.stderr:
        return None
    result.check_returncode()
    if result.stdout == "un ||":
        return None
    return result.stdout


def installed():
    current = state("cts")
    if current is None:
        return False
    require(current == f"ii |{PACKAGES['cts'][1]}|amd64",
            "Найдена другая версия или следы cts. См. раздел об удалении.")
    # КС1 и другие исполнения могут иметь одинаковый номер пакета.
    version = output("/usr/share/cts/bin/cts", "version")
    require(any(f"4.1.0-478 ({label})" in version for label in ("KC1", "КС1")),
            "Не удалось подтвердить исполнение КС1. Изменений нет.")
    check_settings()
    return True


def check_settings():
    require(RULE.parent.is_dir() and os.access(RULE.parent, os.X_OK),
            "Нет доступа к каталогу правил polkit. Проверьте пакет polkitd и права.")
    for path in (RULE, SYSCTL):
        try:
            path.lstat()
        except FileNotFoundError:
            continue
        raise RuntimeError(f"Обнаружен {path}. Проверьте настройки вручную.")


def check_paths():
    check_settings()
    paths = [
        Path.home() / ".cts", "/etc/cts", "/usr/share/cts",
        "/usr/share/AppRun", "/var/log/custom", "/var/log/cts.log",
        "/etc/prelink.conf.d/cts.conf", "/etc/systemd/system/cts.service",
        "/etc/systemd/system/multi-user.target.wants/cts.service",
        "/run/ctsd.pid", "/run/lock/cts", "/usr/sbin/pcscd", "/run/pcscd/pcscd.comm",
    ]
    for parent in ("/usr/share/autostart", "/usr/share/gnome/autostart"):
        paths += [f"{parent}/{app}.desktop" for app in ("cts", "ctsg")]
    for app in ("ctsg", "ctsicg", "ctsdiagnosticsg"):
        paths += [f"/{app}-ch", f"/etc/pam.d/{app}-ch", f"/etc/security/console.apps/{app}-ch",
                  f"/usr/share/applications/{app}-ch", f"/usr/share/applications/{app}-ch.desktop",
                  f"/usr/share/applications/{app}-pk.desktop",
                  f"/usr/share/polkit-1/actions/ru.securitycode.pkexec.{app}.policy",
                  f"/usr/share/polkit-1/rules.d/00-{app}-pk.rules"]
    for path in paths:
        require(not os.path.lexists(path),
                f"Уже существует {Path(path).name}. Нужна проверка администратора.")
    for root in (Path("/usr"), Path("/opt/secretnet")):
        require(not any(root.glob("lib*/**/ifd-ccid.bundle/Contents/**/Info.plist")),
                "Обнаружен драйвер CCID. Автоматическая установка остановлена.")


def check_plan(plan):
    changes = []
    for line in plan.splitlines():
        if line.startswith(("Inst ", "Conf ", "Remv ", "Purg ")):
            action, package, details = line.split(maxsplit=2)
            name = package.removesuffix(":amd64")
            require(action in ("Inst", "Conf") and name in PACKAGES
                    and details.startswith("(" + PACKAGES[name][1] + " "),
                    "Неожиданная операция APT. Проверьте зависимости и версии.")
            if action == "Inst":
                changes.append(name)
    require(sorted(changes) == sorted(PACKAGES), "Ожидались ровно два новых пакета.")


def preflight(files):
    require(state("libegl1-mesa") is None, "Уже есть запись libegl1-mesa. Проверьте dpkg.")
    require(Path("/run/systemd/system").is_dir(), "Требуется запущенная система с systemd.")
    for command in ("xsltproc", "pkexec", "killall", "pgrep", "modprobe", "systemctl",
                    "file", "which", "sudo"):
        require(shutil.which(command), f"Нет команды {command}. Повторите подготовку системы.")
    require(Path("/lib/lsb/init-functions").is_file(), "Нужен пакет sysvinit-utils.")
    for name in ("pcscd", "libccid"):
        require(state(name) is None, f"Найдена запись {name}. Нужна проверка администратора.")
    require(subprocess.run(["pgrep", "-x", "ctsd"], stdout=subprocess.DEVNULL).returncode == 1,
            "Проверьте, не работает ли уже ctsd.")
    require(Path("/dev/ppp").is_char_device() and Path("/dev/net/tun").is_char_device(),
            "Проверьте поддержку PPP и TUN в ядре.")
    run("modprobe", "-n", "ppp_synctty")
    require(shutil.disk_usage("/usr").free >= 650 * 1024**2, "Мало места в /usr.")
    require(not output("dpkg", "--audit"), "Есть незавершённые операции. См. dpkg --audit.")
    check_paths()
    for path in files:
        for record in output("dpkg-deb", "--contents", path).splitlines():
            if record.startswith("d"):
                continue
            entry = record.split(None, 5)[5].split(" -> ")[0]
            require(entry.startswith("./") and ".." not in Path(entry).parts
                    and not os.path.lexists("/" + entry[2:]),
                    f"Путь занят или недопустим — {entry}.")
    plan = run("apt-get", "-s", "--no-remove", "--no-upgrade", "--no-install-recommends",
               "install", *files, stdout=subprocess.PIPE)
    print(plan, flush=True)
    check_plan(plan)


def restore(before):
    # Обе записи отсутствовали непосредственно перед dpkg.
    try:
        if RULE.is_symlink() and os.readlink(RULE) == TARGET:
            run("sudo", "unlink", RULE)
    finally:
        if not SYSCTL.is_symlink() and SYSCTL.is_file() and SYSCTL.read_bytes() == LINE:
            run("sudo", "unlink", SYSCTL)
    check_settings()
    require(CORE.read_bytes() == before, "Изменились текущие настройки дампов.")
    print("Проверены исходные настройки PC/SC и дампов.")


def install(files):
    print("Будут установлены libegl1-mesa и cts. Служба будет запущена.", flush=True)
    check_paths()
    before = CORE.read_bytes()
    try:
        run("sudo", "dpkg", "-i", *files)
    finally:
        restore(before)
    require(not output("dpkg", "--audit"), "Проверьте dpkg --audit.")
    run("sudo", "systemctl", "daemon-reload")
    run("systemctl", "is-enabled", "cts.service")
    run("sudo", "systemctl", "start", "cts.service")
    time.sleep(3)
    run("bash", Path(__file__).resolve().with_name("check.sh"))
    print("Сохраните работу и перезагрузите систему по инструкции производителя.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group()
    inputs.add_argument("--iso", type=Path, default=Path.home() / "continent-ap-kit/client.iso",
                        help="путь к проверяемому образу")
    inputs.add_argument("--packages", type=Path, help="каталог с libegl1-mesa.deb и cts.deb")
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--verify-only", action="store_true", help="проверить только файлы")
    actions.add_argument("--install", action="store_true", help="установить после проверок")
    args = parser.parse_args()
    require(os.geteuid() != 0, "Запустите от обычного пользователя, без sudo.")
    os.environ.update(LC_ALL="C.UTF-8", PATH="/usr/sbin:/usr/bin:/sbin:/bin")
    check_system()
    if not args.verify_only and installed():
        print("Эта версия КС1 уже установлена. Изменений нет. Для проверки запустите check.sh.")
        return
    with tempfile.TemporaryDirectory(prefix="cts-", dir="/var/tmp") as tmp:
        files = prepare(Path(tmp), args.packages, args.iso)
        if args.verify_only:
            return
        preflight(files)
        if args.install:
            install(files)
        else:
            print("Проверка пройдена. Для установки добавьте --install.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.CalledProcessError, KeyboardInterrupt) as exc:
        print(f"Остановлено. {exc or 'Операция прервана.'}", file=sys.stderr)
        print("Если dpkg уже запускался, проверьте PC/SC и настройки дампов до перезагрузки.",
              file=sys.stderr)
        sys.exit(1)
